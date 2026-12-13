import { handlePlatform } from "./platform-control";
import { handleOperations } from "./operations";

export interface Env {
  DB: D1Database;
  ASSETS: Fetcher;
  BOOTSTRAP_KEY: string;
  ALLOWED_ORIGINS?: string;
}

type Session = { userId: string; facilityId: string; tenantId: string; roleCode: string };
const json = (data: unknown, status = 200, headers: HeadersInit = {}) =>
  new Response(JSON.stringify(data), { status, headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store", ...headers } });
const now = () => new Date().toISOString();
const id = () => crypto.randomUUID();
const bytes = (n: number) => crypto.getRandomValues(new Uint8Array(n));
const b64 = (v: Uint8Array) => btoa(String.fromCharCode(...v));
const hex = (v: ArrayBuffer) => [...new Uint8Array(v)].map(x => x.toString(16).padStart(2, "0")).join("");
async function digest(value: string) { return hex(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(value))); }
async function passwordHash(password: string) {
  const salt = bytes(16), iterations = 310000;
  const key = await crypto.subtle.importKey("raw", new TextEncoder().encode(password), "PBKDF2", false, ["deriveBits"]);
  const result = await crypto.subtle.deriveBits({ name: "PBKDF2", hash: "SHA-256", salt, iterations }, key, 256);
  return `pbkdf2$${iterations}$${b64(salt)}$${b64(new Uint8Array(result))}`;
}
async function verifyPassword(password: string, stored: string) {
  const [kind, rounds, saltText, expected] = stored.split("$");
  if (kind !== "pbkdf2" || !rounds || !saltText || !expected) return false;
  const salt = Uint8Array.from(atob(saltText), c => c.charCodeAt(0));
  const key = await crypto.subtle.importKey("raw", new TextEncoder().encode(password), "PBKDF2", false, ["deriveBits"]);
  const actual = b64(new Uint8Array(await crypto.subtle.deriveBits({ name: "PBKDF2", hash: "SHA-256", salt, iterations: Number(rounds) }, key, 256)));
  return actual === expected;
}
function cors(request: Request, env: Env): Headers {
  const h = new Headers({ "Vary": "Origin", "Access-Control-Allow-Methods": "GET,POST,OPTIONS", "Access-Control-Allow-Headers": "Content-Type,Authorization,X-Facility-ID,X-Bootstrap-Key", "Access-Control-Max-Age": "86400" });
  const origin = request.headers.get("Origin");
  const allowed = (env.ALLOWED_ORIGINS || "").split(",").map(x => x.trim()).filter(Boolean);
  if (origin && allowed.includes(origin)) h.set("Access-Control-Allow-Origin", origin);
  return h;
}
function withCors(response: Response, headers: Headers) {
  const merged = new Headers(response.headers); headers.forEach((v, k) => merged.set(k, v));
  return new Response(response.body, { status: response.status, statusText: response.statusText, headers: merged });
}
async function body(request: Request) {
  try { return await request.json() as Record<string, unknown>; } catch { throw new Error("A valid JSON request body is required."); }
}
function text(value: unknown, max = 200) { return typeof value === "string" ? value.trim().slice(0, max) : ""; }
async function authenticate(request: Request, env: Env): Promise<Session | null> {
  const header = request.headers.get("Authorization") || "";
  const token = header.startsWith("Bearer ") ? header.slice(7).trim() : "";
  if (!token) return null;
  const row = await env.DB.prepare(`SELECT s.user_id AS userId, m.facility_id AS facilityId, m.tenant_id AS tenantId, r.code AS roleCode
    FROM sessions s JOIN users u ON u.id=s.user_id JOIN memberships m ON m.user_id=u.id
    JOIN roles r ON r.id=m.role_id JOIN facilities f ON f.id=m.facility_id AND f.tenant_id=m.tenant_id
    JOIN tenants t ON t.id=m.tenant_id
    WHERE s.token_hash=? AND s.revoked_at IS NULL AND s.expires_at>? AND m.facility_id=? AND u.status='ACTIVE' AND m.status='ACTIVE' AND f.status='ACTIVE' AND t.status='ACTIVE'
    LIMIT 1`).bind(await digest(token), now(), request.headers.get("X-Facility-ID") || "").first<Session>();
  return row || null;
}
async function requirePermission(env: Env, session: Session, permission: string) {
  const row = await env.DB.prepare(`SELECT 1 AS allowed FROM memberships m
    JOIN role_permissions rp ON rp.role_id=m.role_id
    WHERE m.user_id=? AND m.tenant_id=? AND m.facility_id=? AND m.status='ACTIVE' AND rp.permission_code=?
    LIMIT 1`).bind(session.userId,session.tenantId,session.facilityId,permission).first<{allowed:number}>();
  return !!row;
}
async function audit(env: Env, session: Session, action: string, type: string, resourceId: string | null, request: Request) {
  await env.DB.prepare(`INSERT INTO audit_events (id,tenant_id,facility_id,actor_user_id,action,resource_type,resource_id,request_id,user_agent,occurred_at) VALUES (?,?,?,?,?,?,?,?,?,?)`)
    .bind(id(), session.tenantId, session.facilityId, session.userId, action, type, resourceId, request.headers.get("cf-ray") || null, request.headers.get("user-agent") || null, now()).run();
}
const PERMISSIONS = [
  ["PATIENT.READ","patients","Read patient records"],["PATIENT.CREATE","patients","Register patients"],["PATIENT.UPDATE","patients","Update patient records"],
  ["APPOINTMENT.READ","appointments","Read appointments"],["APPOINTMENT.CREATE","appointments","Create appointments"],["APPOINTMENT.UPDATE","appointments","Update appointment status"],
  ["CLINICAL.READ","clinical","Read clinical records"],["CLINICAL.CREATE","clinical","Create clinical encounters"],["CLINICAL.SIGN","clinical","Sign clinical encounters"],
  ["INPATIENT.READ","inpatient","View admissions and beds"],["INPATIENT.CREATE","inpatient","Admit patients"],
  ["LAB.READ","laboratory","View laboratory orders and results"],["LAB.CREATE","laboratory","Create laboratory orders and collect specimens"],["LAB.RESULT","laboratory","Enter laboratory results"],["LAB.VERIFY","laboratory","Verify laboratory results"],
  ["INVENTORY.READ","inventory","View inventory and stock"],["INVENTORY.MANAGE","inventory","Manage inventory items"],
  ["BILLING.READ","billing","View invoices and payments"],["BILLING.CREATE","billing","Create invoices and record payments"],
  ["HR.READ","human_resources","View staff profiles"],["HR.MANAGE","human_resources","Manage staff profiles"],
  ["FACILITY.MANAGE","facility","Manage facility settings"],["USER.MANAGE","identity","Manage facility users"],["AUDIT.VIEW","audit","View audit events"]
];
async function bootstrap(request: Request, env: Env) {
  if (!env.BOOTSTRAP_KEY || request.headers.get("X-Bootstrap-Key") !== env.BOOTSTRAP_KEY) return json({ detail: "Bootstrap is not authorised." }, 403);
  const b = await body(request);
  const tenantName = text(b.tenant_name, 160), facilityName = text(b.facility_name, 160), email = text(b.email, 254).toLowerCase();
  const fullName = text(b.full_name, 160), password = text(b.password, 200);
  if (!tenantName || !facilityName || !fullName || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email) || password.length < 12)
    return json({ detail: "Provide tenant_name, facility_name, full_name, valid email and a password of at least 12 characters." }, 400);
  const exists = await env.DB.prepare("SELECT id FROM users WHERE email=?").bind(email).first();
  if (exists) return json({ detail: "This email already has an account. Use sign-in instead." }, 409);
  const tenantId=id(), facilityId=id(), userId=id(), roleId=id(), membershipId=id(), timestamp=now();
  try {
    await env.DB.batch([
      env.DB.prepare("INSERT INTO tenants (id,name,slug,country_code,currency_code,timezone,status,created_at,updated_at) VALUES (?,?,?,'UG','UGX','Africa/Kampala','ACTIVE',?,?)").bind(tenantId,tenantName,`${tenantName.toLowerCase().replace(/[^a-z0-9]+/g,"-").replace(/^-|-$/g,"")}-${tenantId.slice(0,6)}`,timestamp,timestamp),
      env.DB.prepare("INSERT INTO facilities (id,tenant_id,name,facility_code,facility_type,status,created_at,updated_at) VALUES (?,?,?,'MAIN','HOSPITAL','ACTIVE',?,?)").bind(facilityId,tenantId,facilityName,timestamp,timestamp),
      env.DB.prepare("INSERT INTO users (id,email,full_name,password_hash,status,created_at,updated_at) VALUES (?,?,?,?,'ACTIVE',?,?)").bind(userId,email,fullName,await passwordHash(password),timestamp,timestamp),
      env.DB.prepare("INSERT INTO roles (id,tenant_id,code,name,description,is_system,created_at) VALUES (?,?, 'TENANT_OWNER','Tenant owner','Initial facility owner',1,?)").bind(roleId,tenantId,timestamp),
      ...PERMISSIONS.map(([code,module,description])=>env.DB.prepare("INSERT OR IGNORE INTO permissions (code,module,description) VALUES (?,?,?)").bind(code,module,description)),
      ...PERMISSIONS.map(([code])=>env.DB.prepare("INSERT OR IGNORE INTO role_permissions (role_id,permission_code) VALUES (?,?)").bind(roleId,code)),
      env.DB.prepare("INSERT INTO memberships (id,tenant_id,facility_id,user_id,role_id,status,created_at) VALUES (?,?,?,?,?,'ACTIVE',?)").bind(membershipId,tenantId,facilityId,userId,roleId,timestamp)
    ]);
    return json({ success:true, tenant_id:tenantId, facility_id:facilityId, user_id:userId, message:"Initial tenant, facility and owner account created. Remove the BOOTSTRAP_KEY secret now." },201);
  } catch (e) { console.error("Initial tenant bootstrap failed",e); return json({ detail:"Bootstrap failed. Check the D1 migration and database binding." },500); }
}
async function login(request: Request, env: Env) {
  const b=await body(request), email=text(b.email,254).toLowerCase(), password=text(b.password,200), facilityId=text(b.facility_id,80);
  const user=await env.DB.prepare("SELECT id,email,full_name,password_hash,status,failed_login_count,locked_until FROM users WHERE email=?").bind(email).first<any>();
  if (!user || user.status!=="ACTIVE" || (user.locked_until && user.locked_until>now()) || !(await verifyPassword(password,user.password_hash))) {
    if (user) { const lockUntil = Number(user.failed_login_count || 0) + 1 >= 8 ? new Date(Date.now()+15*60*1000).toISOString() : user.locked_until; await env.DB.prepare("UPDATE users SET failed_login_count=failed_login_count+1,locked_until=?,updated_at=? WHERE id=?").bind(lockUntil,now(),user.id).run(); }
    return json({ detail:"Invalid credentials or account unavailable." },401);
  }
  const memberships=await env.DB.prepare(`SELECT m.facility_id AS id,m.tenant_id AS tenant_id,f.name AS name,t.name AS tenant_name,r.code AS role
    FROM memberships m JOIN facilities f ON f.id=m.facility_id JOIN tenants t ON t.id=m.tenant_id JOIN roles r ON r.id=m.role_id
    WHERE m.user_id=? AND m.status='ACTIVE' AND f.status='ACTIVE' AND t.status='ACTIVE'`).bind(user.id).all<any>();
  const selected=memberships.results.find((x:any)=>x.id===facilityId) || (!facilityId ? memberships.results[0] : null);
  if (!selected) return json({ detail:"No active membership exists for the selected facility." },403);
  const raw=b64(bytes(32)), sessionId=id(), timestamp=now(), expires=new Date(Date.now()+8*60*60*1000).toISOString();
  await env.DB.batch([
    env.DB.prepare("INSERT INTO sessions (id,user_id,token_hash,csrf_token_hash,expires_at,created_at,last_seen_at) VALUES (?,?,?,?,?,?,?)").bind(sessionId,user.id,await digest(raw),await digest("bearer-session"),expires,timestamp,timestamp),
    env.DB.prepare("UPDATE users SET failed_login_count=0,locked_until=NULL,last_login_at=?,updated_at=? WHERE id=?").bind(timestamp,timestamp,user.id)
  ]);
  return json({ access:raw, refresh:null, user:{id:user.id,email:user.email,full_name:user.full_name}, facility:{id:selected.id,name:selected.name,tenant_id:selected.tenant_id,tenant_name:selected.tenant_name}, facilities:memberships.results, expires_at:expires });
}
async function route(request: Request, env: Env): Promise<Response> {
  const platformResponse = await handlePlatform(request, env);
  if (platformResponse) return platformResponse;
  const url=new URL(request.url), path=url.pathname, method=request.method.toUpperCase();
  if (method==="OPTIONS") return new Response(null,{status:204});
  if (path==="/api/v1/health/" && method==="GET") {
    try {
      const row=await env.DB.prepare("SELECT 1 AS ok").first<{ok:number}>();
      const core=await env.DB.prepare("SELECT COUNT(*) AS count FROM sqlite_master WHERE type='table' AND name IN ('tenants','users','patients','sessions','memberships','roles','platform_users','platform_sessions')").first<{count:number}>();
      const operational=await env.DB.prepare("SELECT COUNT(*) AS count FROM sqlite_master WHERE type='table' AND name IN ('beds','lab_specimens','staff_members')").first<{count:number}>();
      const prescription=await env.DB.prepare("SELECT COUNT(*) AS count FROM pragma_table_info('inventory_items') WHERE name='requires_prescription'").first<{count:number}>();
      const ready=row?.ok===1 && Number(core?.count||0)===8;
      const operationsReady=Number(operational?.count||0)===3 && Number(prescription?.count||0)===1;
      return json({status:ready?"ok":"degraded",service:"musawu-cloudflare-api",database:ready?"connected":"core_schema_missing",operations_schema:operationsReady?"ready":"migration_required",core_tables_available:Number(core?.count||0),operational_tables_available:Number(operational?.count||0),timestamp:now()},ready?200:503);
    } catch { return json({status:"unavailable",service:"musawu-cloudflare-api",database:"unavailable"},503); }
  }
  if (path==="/api/v1/setup/bootstrap/" && method==="POST") return bootstrap(request,env);
  if (path==="/api/v1/auth/token/" && method==="POST") return login(request,env);
  if (path==="/api/v1/auth/token/refresh/" && method==="POST") return json({detail:"Session refresh is not enabled. Sign in again."},401);
  if (path==="/api/v1/auth/logout/" && method==="POST") {
    const token=(request.headers.get("Authorization")||"").replace(/^Bearer\s+/,"");
    if(token) await env.DB.prepare("UPDATE sessions SET revoked_at=? WHERE token_hash=? AND revoked_at IS NULL").bind(now(),await digest(token)).run();
    return json({success:true});
  }
  const session=await authenticate(request,env);
  if(!session) return json({detail:"Authentication required."},401);
  const requestedFacility=request.headers.get("X-Facility-ID");
  if(requestedFacility && requestedFacility!==session.facilityId) return json({detail:"Facility access denied."},403);
  const operationsResponse = await handleOperations(request, env, session);
  if (operationsResponse) return operationsResponse;
  if(path==="/api/v1/facilities/" && method==="GET") {
    const rows=await env.DB.prepare(`SELECT f.id,f.name,f.facility_type,t.id AS tenant_id,t.name AS tenant_name,m.role_id
      FROM memberships m JOIN facilities f ON f.id=m.facility_id JOIN tenants t ON t.id=m.tenant_id
      WHERE m.user_id=? AND m.status='ACTIVE' AND f.status='ACTIVE' AND t.status='ACTIVE'`).bind(session.userId).all();
    return json(rows.results);
  }
  if(path==="/api/v1/patients/" && method==="GET") {
    if (!(await requirePermission(env,session,"PATIENT.READ"))) return json({detail:"You do not have permission to view patient records."},403);
    const rows=await env.DB.prepare(`SELECT id,patient_number,given_name,middle_name,family_name,date_of_birth,sex_at_birth,sex_at_birth AS sex_at_registration,phone,email,blood_group,status,created_at
      FROM patients WHERE tenant_id=? AND facility_id=? ORDER BY created_at DESC LIMIT 500`).bind(session.tenantId,session.facilityId).all();
    return json(rows.results);
  }
  if(path==="/api/v1/patients/" && method==="POST") {
    if (!(await requirePermission(env,session,"PATIENT.CREATE"))) return json({detail:"You do not have permission to register patients."},403);
    const b=await body(request), given=text(b.given_name,100), family=text(b.family_name,100);
    if(!given||!family) return json({detail:"given_name and family_name are required."},400);
    const patientId=id(), timestamp=now(), patientNumber=text(b.patient_number,40)||text(b.medical_record_number,40)||("P-"+Date.now().toString(36).toUpperCase());
    try {
      await env.DB.prepare(`INSERT INTO patients (id,tenant_id,facility_id,patient_number,given_name,middle_name,family_name,date_of_birth,sex_at_birth,phone,email,blood_group,status,created_at,updated_at,created_by)
        VALUES (?,?,?,?,?,?,?,?,?,?,?,?, 'ACTIVE',?,?,?)`).bind(patientId,session.tenantId,session.facilityId,patientNumber,given,text(b.middle_name,100)||null,family,text(b.date_of_birth,10)||null,(text(b.sex_at_birth,30)||text(b.sex_at_registration,30))||null,text(b.phone,40)||null,text(b.email,254)||null,text(b.blood_group,10)||null,timestamp,timestamp,session.userId).run();
      await audit(env,session,"PATIENT.CREATE","patient",patientId,request);
      return json({id:patientId,patient_number:patientNumber,given_name:given,middle_name:text(b.middle_name,100)||null,family_name:family,date_of_birth:text(b.date_of_birth,10)||null,sex_at_birth:(text(b.sex_at_birth,30)||text(b.sex_at_registration,30))||null,sex_at_registration:(text(b.sex_at_birth,30)||text(b.sex_at_registration,30))||null,phone:text(b.phone,40)||null,status:"ACTIVE",created_at:timestamp},201);
    } catch(e) { console.error("Patient registration failed",e); return json({detail:"Patient could not be saved. Check required fields and patient number uniqueness."},400); }
  }
  if(path==="/api/v1/appointments/" || path==="/api/v1/clinical/encounters/" || path.startsWith("/api/v1/inpatient/") || path.startsWith("/api/v1/laboratory/") || path.startsWith("/api/v1/inventory/") || path.startsWith("/api/v1/billing/") || path.startsWith("/api/v1/hr/"))
    return json({detail:"This module's Cloudflare API workflow has not yet been implemented. No local or sample data was returned."},501);
  return json({detail:"API route not found."},404);
}
export default {
  async fetch(request: Request, env: Env): Promise<Response> {
    const headers=cors(request,env);
    const origin=request.headers.get("Origin");
    const allowed=(env.ALLOWED_ORIGINS||"").split(",").map(x=>x.trim()).filter(Boolean);
    if(origin && origin !== new URL(request.url).origin && !allowed.includes(origin)) return withCors(json({detail:"Origin is not allowed."},403),headers);
    if (!new URL(request.url).pathname.startsWith("/api/")) return env.ASSETS.fetch(request);
    try { return withCors(await route(request,env),headers); }
    catch(e) { return withCors(json({detail:"Unexpected API error.",error:String(e)},500),headers); }
  }
};
