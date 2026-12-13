import type { D1Database } from "@cloudflare/workers-types";

export type FacilitySession = { userId: string; facilityId: string; tenantId: string; roleCode: string };
type Env = { DB: D1Database };
const json = (value: unknown, status = 200) => new Response(JSON.stringify(value), {
  status, headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store" }
});
const now = () => new Date().toISOString();
const uid = () => crypto.randomUUID();
const str = (v: unknown, max = 250) => typeof v === "string" ? v.trim().slice(0, max) : "";
const number = (v: unknown, fallback = 0) => Number.isFinite(Number(v)) ? Number(v) : fallback;
async function read(req: Request): Promise<Record<string, unknown>> {
  try { return await req.json() as Record<string, unknown>; }
  catch { throw new Error("A valid JSON request body is required."); }
}
async function permitted(env: Env, s: FacilitySession, code: string): Promise<boolean> {
  const row = await env.DB.prepare("SELECT 1 AS ok FROM memberships m JOIN role_permissions rp ON rp.role_id=m.role_id WHERE m.user_id=? AND m.tenant_id=? AND m.facility_id=? AND m.status='ACTIVE' AND rp.permission_code=? LIMIT 1")
    .bind(s.userId, s.tenantId, s.facilityId, code).first<{ok:number}>();
  return !!row;
}
async function audit(env: Env, s: FacilitySession, action: string, type: string, resource: string, req: Request) {
  await env.DB.prepare("INSERT INTO audit_events(id,tenant_id,facility_id,actor_user_id,action,resource_type,resource_id,request_id,user_agent,occurred_at) VALUES(?,?,?,?,?,?,?,?,?,?)")
    .bind(uid(), s.tenantId, s.facilityId, s.userId, action, type, resource, req.headers.get("cf-ray"), req.headers.get("user-agent"), now()).run();
}
async function guard(env: Env, s: FacilitySession, code: string) {
  return await permitted(env, s, code) ? null : json({detail:"You do not have permission to perform this operation."},403);
}
const scoped = (s: FacilitySession) => [s.tenantId, s.facilityId];

export async function handleOperations(req: Request, env: Env, s: FacilitySession): Promise<Response | null> {
  const path = new URL(req.url).pathname, method = req.method.toUpperCase();
  const can = async (code: string) => await guard(env, s, code);

  if (path === "/api/v1/appointments/" && method === "GET") {
    const denied = await can("APPOINTMENT.READ"); if (denied) return denied;
    const rows = await env.DB.prepare("SELECT a.id,a.patient_id AS patient,a.scheduled_start AS starts_at,a.scheduled_end AS ends_at,a.appointment_type,a.status,a.reason AS reason_for_visit,p.given_name || ' ' || p.family_name AS patient_name,u.full_name AS clinician FROM appointments a JOIN patients p ON p.id=a.patient_id AND p.tenant_id=a.tenant_id LEFT JOIN users u ON u.id=a.provider_user_id WHERE a.tenant_id=? AND a.facility_id=? ORDER BY a.scheduled_start DESC LIMIT 500")
      .bind(...scoped(s)).all();
    return json(rows.results);
  }
  if (path === "/api/v1/appointments/" && method === "POST") {
    const denied = await can("APPOINTMENT.CREATE"); if (denied) return denied;
    const b = await read(req), patient = str(b.patient,80), starts = str(b.starts_at,40);
    if (!patient || !starts || !Number.isFinite(Date.parse(starts))) return json({detail:"A valid patient and appointment start time are required."},400);
    const exists = await env.DB.prepare("SELECT id FROM patients WHERE id=? AND tenant_id=? AND facility_id=? AND status='ACTIVE'").bind(patient,...scoped(s)).first();
    if (!exists) return json({detail:"The selected patient is not available in this facility."},404);
    const id=uid(), t=now();
    await env.DB.prepare("INSERT INTO appointments(id,tenant_id,facility_id,patient_id,appointment_type,scheduled_start,status,reason,created_by,created_at,updated_at) VALUES(?,?,?,?,?,?,'BOOKED',?,?,?,?)")
      .bind(id,s.tenantId,s.facilityId,patient,str(b.appointment_type,100)||"CONSULTATION",starts,str(b.reason_for_visit,1000)||null,s.userId,t,t).run();
    await audit(env,s,"APPOINTMENT.CREATED","appointment",id,req);
    return json({id,patient,starts_at:starts,appointment_type:str(b.appointment_type,100),status:"BOOKED"},201);
  }
  const appointmentStatus = path.match(/^\/api\/v1\/appointments\/([^/]+)\/status\/$/);
  if (appointmentStatus && method === "POST") {
    const denied = await can("APPOINTMENT.UPDATE"); if (denied) return denied;
    const b=await read(req), status=str(b.status,30).toUpperCase();
    if (!["BOOKED","CONFIRMED","CHECKED_IN","IN_PROGRESS","COMPLETED","CANCELLED","NO_SHOW"].includes(status)) return json({detail:"Invalid appointment status."},400);
    const result=await env.DB.prepare("UPDATE appointments SET status=?,updated_at=? WHERE id=? AND tenant_id=? AND facility_id=?").bind(status,now(),appointmentStatus[1],...scoped(s)).run();
    if (!result.meta.changes) return json({detail:"Appointment not found."},404);
    await audit(env,s,"APPOINTMENT.STATUS_CHANGED","appointment",appointmentStatus[1],req);
    return json({success:true,status});
  }

  if (path === "/api/v1/clinical/encounters/" && method === "GET") {
    const denied=await can("CLINICAL.READ"); if(denied)return denied;
    const rows=await env.DB.prepare("SELECT e.id,e.patient_id AS patient,e.encounter_number,e.encounter_type,e.status,e.chief_complaint,e.assessment,e.plan,e.started_at,e.created_at,p.given_name || ' ' || p.family_name AS patient_name,u.full_name AS clinician FROM encounters e JOIN patients p ON p.id=e.patient_id AND p.tenant_id=e.tenant_id LEFT JOIN users u ON u.id=e.created_by WHERE e.tenant_id=? AND e.facility_id=? ORDER BY e.created_at DESC LIMIT 500")
      .bind(...scoped(s)).all();
    return json(rows.results);
  }
  if (path === "/api/v1/clinical/encounters/" && method === "POST") {
    const denied=await can("CLINICAL.CREATE"); if(denied)return denied;
    const b=await read(req), patient=str(b.patient,80), complaint=str(b.chief_complaint,2000);
    if(!patient||!complaint)return json({detail:"Patient and chief complaint are required."},400);
    const valid=await env.DB.prepare("SELECT id FROM patients WHERE id=? AND tenant_id=? AND facility_id=? AND status='ACTIVE'").bind(patient,...scoped(s)).first();
    if(!valid)return json({detail:"The selected patient is not available in this facility."},404);
    const id=uid(),t=now(),number="ENC-"+Date.now().toString(36).toUpperCase();
    await env.DB.prepare("INSERT INTO encounters(id,tenant_id,facility_id,patient_id,encounter_number,encounter_type,status,chief_complaint,history_present_illness,examination,assessment,plan,started_at,created_by,created_at,updated_at) VALUES(?,?,?,?,?,'OUTPATIENT','OPEN',?,?,?,?,?,?, ?,?,?)")
      .bind(id,s.tenantId,s.facilityId,patient,number,complaint,str(b.history_present_illness,5000)||null,str(b.examination,5000)||null,str(b.assessment,5000)||null,str(b.plan,5000)||null,t,s.userId,t,t).run();
    await audit(env,s,"CLINICAL.ENCOUNTER_CREATED","encounter",id,req);
    return json({id,patient,encounter_number:number,status:"OPEN",chief_complaint:complaint,created_at:t},201);
  }
  const signEncounter=path.match(/^\/api\/v1\/clinical\/encounters\/([^/]+)\/sign\/$/);
  if(signEncounter&&method==="POST"){
    const denied=await can("CLINICAL.SIGN");if(denied)return denied;
    const result=await env.DB.prepare("UPDATE encounters SET status='SIGNED',signed_by=?,signed_at=?,ended_at=?,updated_at=? WHERE id=? AND tenant_id=? AND facility_id=? AND status='OPEN'")
      .bind(s.userId,now(),now(),now(),signEncounter[1],...scoped(s)).run();
    if(!result.meta.changes)return json({detail:"Encounter not found or it has already been signed."},409);
    await audit(env,s,"CLINICAL.ENCOUNTER_SIGNED","encounter",signEncounter[1],req);
    return json({success:true,status:"SIGNED"});
  }

  if(path==="/api/v1/inpatient/beds/"&&method==="POST"){
    const denied=await can("INPATIENT.CREATE");if(denied)return denied;
    const b=await read(req),ward=str(b.ward_name,100),bed=str(b.bed_number,50);
    if(!ward||!bed)return json({detail:"Ward name and bed number are required."},400);
    const id=uid(),t=now();
    try{await env.DB.prepare("INSERT INTO beds(id,tenant_id,facility_id,ward_name,bed_number,status,created_at,updated_at) VALUES(?,?,?,?,?,'AVAILABLE',?,?)").bind(id,s.tenantId,s.facilityId,ward,bed,t,t).run();}
    catch{return json({detail:"Bed could not be saved. Check whether the ward and bed number already exist."},409);}
    await audit(env,s,"INPATIENT.BED_CREATED","bed",id,req);
    return json({id,ward_name:ward,bed_number:bed,status:"AVAILABLE"},201);
  }
  if(path==="/api/v1/inpatient/beds/"&&method==="GET"){
    const denied=await can("INPATIENT.READ");if(denied)return denied;
    const rows=await env.DB.prepare("SELECT id,ward_name,bed_number,status FROM beds WHERE tenant_id=? AND facility_id=? ORDER BY ward_name,bed_number").bind(...scoped(s)).all();
    return json(rows.results);
  }
  if(path==="/api/v1/inpatient/admissions/"&&method==="GET"){
    const denied=await can("INPATIENT.READ");if(denied)return denied;
    const rows=await env.DB.prepare("SELECT a.id,a.patient_id AS patient,p.given_name || ' ' || p.family_name AS patient_name,a.ward_name,a.bed_name AS bed_number,a.admission_number,a.admitted_at,a.admission_reason,a.status FROM admissions a JOIN patients p ON p.id=a.patient_id AND p.tenant_id=a.tenant_id WHERE a.tenant_id=? AND a.facility_id=? ORDER BY a.admitted_at DESC LIMIT 500").bind(...scoped(s)).all();
    return json(rows.results);
  }
  if(path==="/api/v1/inpatient/admissions/"&&method==="POST"){
    const denied=await can("INPATIENT.CREATE");if(denied)return denied;
    const b=await read(req),patient=str(b.patient,80),bedId=str(b.bed,80),admissionNumber=str(b.admission_number,60),reason=str(b.admission_reason,2000);
    if(!patient||!bedId||!admissionNumber||!reason)return json({detail:"Patient, available bed, admission number and reason are required."},400);
    const bed=await env.DB.prepare("SELECT id,ward_name,bed_number FROM beds WHERE id=? AND tenant_id=? AND facility_id=? AND status='AVAILABLE'").bind(bedId,...scoped(s)).first<{id:string;ward_name:string;bed_number:string}>();
    if(!bed)return json({detail:"The selected bed is unavailable."},409);
    const valid=await env.DB.prepare("SELECT id FROM patients WHERE id=? AND tenant_id=? AND facility_id=?").bind(patient,...scoped(s)).first();
    if(!valid)return json({detail:"The selected patient is not available in this facility."},404);
    const id=uid(),t=now();
    try{
      await env.DB.batch([
        env.DB.prepare("INSERT INTO admissions(id,tenant_id,facility_id,patient_id,admission_number,ward_name,bed_name,admitted_at,admission_reason,status,admitted_by) VALUES(?,?,?,?,?,?,?,?,?,'ADMITTED',?)").bind(id,s.tenantId,s.facilityId,patient,admissionNumber,bed.ward_name,bed.bed_number,t,reason,s.userId),
        env.DB.prepare("UPDATE beds SET status='OCCUPIED',updated_at=? WHERE id=? AND status='AVAILABLE'").bind(t,bedId)
      ]);
    }catch{return json({detail:"Admission could not be saved. Check the admission number and bed availability."},409);}
    await audit(env,s,"INPATIENT.ADMISSION_CREATED","admission",id,req);
    return json({id,patient,admission_number:admissionNumber,ward_name:bed.ward_name,bed_number:bed.bed_number,admitted_at:t,status:"ADMITTED"},201);
  }

  if(path==="/api/v1/laboratory/tests/"&&method==="POST"){
    const denied=await can("LAB.CREATE");if(denied)return denied;
    const b=await read(req),code=str(b.code,40).toUpperCase(),name=str(b.name,160);
    if(!code||!name)return json({detail:"Test code and name are required."},400);
    const id=uid();
    try{await env.DB.prepare("INSERT INTO lab_test_catalog(id,tenant_id,facility_id,code,name,specimen_type,unit,reference_range,price_minor,active) VALUES(?,?,?,?,?,?,?,?,?,1)")
      .bind(id,s.tenantId,s.facilityId,code,name,str(b.specimen_type,80)||null,str(b.unit,40)||null,str(b.reference_range,120)||null,Math.round(number(b.price)*100)).run();}
    catch{return json({detail:"Laboratory test could not be saved. The test code may already exist."},409);}
    await audit(env,s,"LAB.TEST_CREATED","lab_test",id,req);
    return json({id,code,name,specimen_type:str(b.specimen_type,80),unit:str(b.unit,40),reference_range:str(b.reference_range,120)},201);
  }
  if(path==="/api/v1/laboratory/tests/"&&method==="GET"){
    const denied=await can("LAB.READ");if(denied)return denied;
    const rows=await env.DB.prepare("SELECT id,code,name,specimen_type,unit,reference_range,price_minor FROM lab_test_catalog WHERE tenant_id=? AND facility_id=? AND active=1 ORDER BY name").bind(...scoped(s)).all();
    return json(rows.results);
  }
  if(path==="/api/v1/laboratory/orders/"&&method==="GET"){
    const denied=await can("LAB.READ");if(denied)return denied;
    const orders=await env.DB.prepare("SELECT o.id,o.patient_id AS patient,p.given_name || ' ' || p.family_name AS patient_name,o.order_number,o.priority,o.status,o.ordered_at FROM lab_orders o JOIN patients p ON p.id=o.patient_id AND p.tenant_id=o.tenant_id WHERE o.tenant_id=? AND o.facility_id=? ORDER BY o.ordered_at DESC LIMIT 500").bind(...scoped(s)).all<any>();
    const results=await Promise.all(orders.results.map(async(o:any)=>{
      const lines=await env.DB.prepare("SELECT l.id,t.name AS test_name,l.status,l.specimen_id FROM lab_order_lines l JOIN lab_test_catalog t ON t.id=l.test_id WHERE l.order_id=? AND l.tenant_id=?").bind(o.id,s.tenantId).all();
      return {...o,tests:lines.results};
    }));
    return json(results);
  }
  if(path==="/api/v1/laboratory/orders/"&&method==="POST"){
    const denied=await can("LAB.CREATE");if(denied)return denied;
    const b=await read(req),patient=str(b.patient,80),testIds=Array.isArray(b.test_definition_ids)?b.test_definition_ids.map(x=>str(x,80)).filter(Boolean):[];
    if(!patient||!testIds.length)return json({detail:"Patient and at least one laboratory test are required."},400);
    const validPatient=await env.DB.prepare("SELECT id FROM patients WHERE id=? AND tenant_id=? AND facility_id=?").bind(patient,...scoped(s)).first();
    if(!validPatient)return json({detail:"The selected patient is not available in this facility."},404);
    const placeholders=testIds.map(()=>"?").join(",");
    const tests=await env.DB.prepare("SELECT id FROM lab_test_catalog WHERE tenant_id=? AND facility_id=? AND active=1 AND id IN ("+placeholders+")").bind(s.tenantId,s.facilityId,...testIds).all<{id:string}>();
    if(tests.results.length!==new Set(testIds).size)return json({detail:"One or more selected tests are not available."},400);
    const id=uid(),t=now(),orderNo="LAB-"+Date.now().toString(36).toUpperCase();
    await env.DB.batch([
      env.DB.prepare("INSERT INTO lab_orders(id,tenant_id,facility_id,patient_id,order_number,priority,status,ordered_by,ordered_at) VALUES(?,?,?,?,?,?,'ORDERED',?,?)").bind(id,s.tenantId,s.facilityId,patient,orderNo,str(b.priority,20).toUpperCase()||"ROUTINE",s.userId,t),
      ...tests.results.map(test=>env.DB.prepare("INSERT INTO lab_order_lines(id,tenant_id,order_id,test_id,status) VALUES(?,?,?,?,'PENDING')").bind(uid(),s.tenantId,id,test.id))
    ]);
    await audit(env,s,"LAB.ORDER_CREATED","lab_order",id,req);
    return json({id,patient,order_number:orderNo,priority:str(b.priority,20).toUpperCase()||"ROUTINE",status:"ORDERED",ordered_at:t},201);
  }
  if(path==="/api/v1/laboratory/specimens/"&&method==="GET"){
    const denied=await can("LAB.READ");if(denied)return denied;
    const rows=await env.DB.prepare("SELECT id,lab_order_id AS 'order',accession_number,specimen_type,status,collected_at FROM lab_specimens WHERE tenant_id=? AND facility_id=? ORDER BY collected_at DESC").bind(...scoped(s)).all();
    return json(rows.results);
  }
  if(path==="/api/v1/laboratory/specimens/"&&method==="POST"){
    const denied=await can("LAB.CREATE");if(denied)return denied;
    const b=await read(req),order=str(b.order,80),accession=str(b.accession_number,80),type=str(b.specimen_type,80).toUpperCase();
    if(!order||!accession||!type)return json({detail:"Order, accession number and specimen type are required."},400);
    const exists=await env.DB.prepare("SELECT id FROM lab_orders WHERE id=? AND tenant_id=? AND facility_id=?").bind(order,...scoped(s)).first();
    if(!exists)return json({detail:"Laboratory order not found."},404);
    const id=uid(),t=now();
    try{
      await env.DB.prepare("INSERT INTO lab_specimens(id,tenant_id,facility_id,lab_order_id,accession_number,specimen_type,status,collected_by,collected_at) VALUES(?,?,?,?,?,?,'COLLECTED',?,?)").bind(id,s.tenantId,s.facilityId,order,accession,type,s.userId,t).run();
      await env.DB.prepare("UPDATE lab_order_lines SET specimen_id=?,status='SPECIMEN_COLLECTED' WHERE order_id=? AND tenant_id=?").bind(id,order,s.tenantId).run();
      await env.DB.prepare("UPDATE lab_orders SET status='SPECIMEN_COLLECTED' WHERE id=? AND tenant_id=?").bind(order,s.tenantId).run();
    }catch{return json({detail:"Specimen could not be recorded. The accession number may already exist."},409);}
    await audit(env,s,"LAB.SPECIMEN_COLLECTED","lab_specimen",id,req);
    return json({id,order,accession_number:accession,specimen_type:type,status:"COLLECTED",collected_at:t},201);
  }
  if(path==="/api/v1/laboratory/results/"&&method==="GET"){
    const denied=await can("LAB.READ");if(denied)return denied;
    const rows=await env.DB.prepare("SELECT r.id,r.order_line_id AS order_test,r.result_value,r.unit,r.reference_range,r.flag,r.comment,r.status,r.entered_at,r.verified_at,l.order_id AS order_id FROM lab_results r JOIN lab_order_lines l ON l.id=r.order_line_id WHERE r.tenant_id=? AND r.facility_id=? ORDER BY r.entered_at DESC").bind(...scoped(s)).all();
    return json(rows.results);
  }
  if(path==="/api/v1/laboratory/results/"&&method==="POST"){
    const denied=await can("LAB.RESULT");if(denied)return denied;
    const b=await read(req),line=str(b.order_test,80),value=str(b.result_value,500),unit=str(b.unit,60),range=str(b.reference_range,120);
    if(!line||!value)return json({detail:"A laboratory order test and result value are required."},400);
    const orderLine=await env.DB.prepare("SELECT l.id FROM lab_order_lines l JOIN lab_orders o ON o.id=l.order_id WHERE l.id=? AND l.tenant_id=? AND o.tenant_id=? AND o.facility_id=?").bind(line,s.tenantId,s.tenantId,s.facilityId).first();
    if(!orderLine)return json({detail:"Laboratory test line not found."},404);
    const id=uid(),t=now();
    await env.DB.prepare("INSERT INTO lab_results(id,tenant_id,facility_id,order_line_id,result_value,unit,reference_range,entered_by,entered_at,status) VALUES(?,?,?,?,?,?,?,?,?,'DRAFT')").bind(id,s.tenantId,s.facilityId,line,value,unit||null,range||null,s.userId,t).run();
    await audit(env,s,"LAB.RESULT_ENTERED","lab_result",id,req);
    return json({id,order_test:line,result_value:value,unit,reference_range:range,status:"DRAFT",entered_at:t},201);
  }
  const verifyResult=path.match(/^\/api\/v1\/laboratory\/results\/([^/]+)\/verify\/$/);
  if(verifyResult&&method==="POST"){
    const denied=await can("LAB.VERIFY");if(denied)return denied;
    const result=await env.DB.prepare("UPDATE lab_results SET status='VERIFIED',verified_by=?,verified_at=? WHERE id=? AND tenant_id=? AND facility_id=? AND status='DRAFT'").bind(s.userId,now(),verifyResult[1],...scoped(s)).run();
    if(!result.meta.changes)return json({detail:"Result not found or already verified."},409);
    await audit(env,s,"LAB.RESULT_VERIFIED","lab_result",verifyResult[1],req);
    return json({success:true,status:"VERIFIED"});
  }

  if(path==="/api/v1/inventory/items/"&&method==="GET"){
    const denied=await can("INVENTORY.READ");if(denied)return denied;
    const rows=await env.DB.prepare("SELECT id,sku,name,item_type,category,unit_of_measure,reorder_level,unit_cost_minor,selling_price_minor,requires_prescription FROM inventory_items WHERE tenant_id=? AND facility_id=? AND active=1 ORDER BY name").bind(...scoped(s)).all();
    return json(rows.results);
  }
  if(path==="/api/v1/inventory/items/"&&method==="POST"){
    const denied=await can("INVENTORY.MANAGE");if(denied)return denied;
    const b=await read(req),name=str(b.name,160),sku=str(b.sku,80)||("SKU-"+Date.now()),unit=str(b.unit_of_measure,40)||str(b.base_unit,40)||"EACH";
    if(!name)return json({detail:"An inventory item name is required."},400);
    const id=uid();
    try{await env.DB.prepare("INSERT INTO inventory_items(id,tenant_id,facility_id,sku,name,item_type,category,unit_of_measure,reorder_level,track_lot,track_expiry,unit_cost_minor,selling_price_minor,active,requires_prescription) VALUES(?,?,?,?,?,?,?,?,?,1,1,?,?,1,?)")
      .bind(id,s.tenantId,s.facilityId,sku,name,str(b.item_type,40)||str(b.category,40)||"SUPPLY",str(b.category,80)||null,unit,number(b.reorder_level),Math.round(number(b.unit_cost)*100),Math.round(number(b.selling_price)*100),(b.requires_prescription===true||b.requires_prescription==='true')?1:0).run();}
    catch{return json({detail:"Inventory item could not be saved. Check that its SKU is unique."},409);}
    await audit(env,s,"INVENTORY.ITEM_CREATED","inventory_item",id,req);
    return json({id,sku,name,category:str(b.category,80),reorder_level:number(b.reorder_level),active:true},201);
  }
  if(path==="/api/v1/inventory/stock/receive/"&&method==="POST"){
    const denied=await can("INVENTORY.MANAGE");if(denied)return denied;
    const b=await read(req),item=str(b.item_id,80),batch=str(b.batch_number,80)||("BATCH-"+Date.now()),qty=number(b.quantity),cost=Math.round(number(b.unit_cost)*100),locationName=str(b.location_name,100)||"Main Store";
    if(!item||qty<=0||cost<0)return json({detail:"Inventory item, positive received quantity and valid unit cost are required."},400);
    const valid=await env.DB.prepare("SELECT id FROM inventory_items WHERE id=? AND tenant_id=? AND facility_id=? AND active=1").bind(item,...scoped(s)).first();
    if(!valid)return json({detail:"Inventory item not found."},404);
    let location=await env.DB.prepare("SELECT id FROM stock_locations WHERE tenant_id=? AND facility_id=? AND name=? AND active=1").bind(s.tenantId,s.facilityId,locationName).first<{id:string}>();
    if(!location){const locationId=uid();await env.DB.prepare("INSERT INTO stock_locations(id,tenant_id,facility_id,name,location_type,active) VALUES(?,?,?,?,'STORE',1)").bind(locationId,s.tenantId,s.facilityId,locationName).run();location={id:locationId};}
    const id=uid(),t=now();
    try{await env.DB.batch([
      env.DB.prepare("INSERT INTO stock_batches(id,tenant_id,facility_id,item_id,location_id,batch_number,expiry_date,quantity_received,quantity_on_hand,unit_cost_minor,received_at,status) VALUES(?,?,?,?,?,?,?,?,?,?,?,'AVAILABLE')").bind(id,s.tenantId,s.facilityId,item,location.id,batch,str(b.expiry_date,10)||null,qty,qty,cost,t),
      env.DB.prepare("INSERT INTO stock_movements(id,tenant_id,facility_id,item_id,batch_id,to_location_id,movement_type,quantity,unit_cost_minor,reason,performed_by,occurred_at) VALUES(?,?,?,?,?,?,'RECEIPT',?,?,?, ?,?)").bind(uid(),s.tenantId,s.facilityId,item,id,location.id,qty,cost,str(b.reason,300)||"Initial stock receipt",s.userId,t)
    ]);}catch{return json({detail:"Stock receipt failed. Check the batch number and location."},409);}
    await audit(env,s,"INVENTORY.STOCK_RECEIVED","stock_batch",id,req);
    return json({id,item_id:item,batch_number:batch,quantity:qty,unit_cost:cost/100,location:locationName,received_at:t},201);
  }
  if(path==="/api/v1/inventory/stock/"&&method==="GET"){
    const denied=await can("INVENTORY.READ");if(denied)return denied;
    const rows=await env.DB.prepare("SELECT i.id AS item_id,i.name AS item,i.category,i.reorder_level,COALESCE(SUM(b.quantity_on_hand),0) AS quantity,MIN(b.batch_number) AS batch_number,CASE WHEN COALESCE(SUM(b.quantity_on_hand),0)<=i.reorder_level THEN 1 ELSE 0 END AS reorder_alert FROM inventory_items i LEFT JOIN stock_batches b ON b.item_id=i.id AND b.tenant_id=i.tenant_id AND b.facility_id=i.facility_id AND b.status='AVAILABLE' WHERE i.tenant_id=? AND i.facility_id=? AND i.active=1 GROUP BY i.id ORDER BY i.name").bind(...scoped(s)).all();
    return json(rows.results);
  }

  if(path==="/api/v1/billing/invoices/"&&method==="GET"){
    const denied=await can("BILLING.READ");if(denied)return denied;
    const invoices=await env.DB.prepare("SELECT i.id,i.patient_id AS patient,p.given_name || ' ' || p.family_name AS patient_name,i.invoice_number,i.status,i.subtotal_minor,i.amount_paid_minor,i.total_minor,i.created_at FROM invoices i LEFT JOIN patients p ON p.id=i.patient_id AND p.tenant_id=i.tenant_id WHERE i.tenant_id=? AND i.facility_id=? ORDER BY i.created_at DESC LIMIT 500").bind(...scoped(s)).all<any>();
    const results=await Promise.all(invoices.results.map(async(i:any)=>{
      const lines=await env.DB.prepare("SELECT item_type AS service_code,description,quantity,unit_price_minor,line_total_minor FROM invoice_lines WHERE invoice_id=? AND tenant_id=?").bind(i.id,s.tenantId).all<any>();
      return {...i,subtotal:i.subtotal_minor/100,paid_total:i.amount_paid_minor/100,amount:i.total_minor/100,paid:i.amount_paid_minor/100,lines:lines.results.map((l:any)=>({...l,unit_price:l.unit_price_minor/100,line_total:l.line_total_minor/100}))};
    }));
    return json(results);
  }
  if(path==="/api/v1/billing/invoices/"&&method==="POST"){
    const denied=await can("BILLING.CREATE");if(denied)return denied;
    const b=await read(req),patient=str(b.patient,80),invoiceNo=str(b.invoice_number,80),lines=Array.isArray(b.lines)?b.lines as Record<string,unknown>[]:[];
    if(!invoiceNo||!lines.length||lines.some(l=>!str(l.description,300)||number(l.quantity)<=0||number(l.unit_price)<0))return json({detail:"Invoice number and valid itemised charge lines are required."},400);
    if(patient){const valid=await env.DB.prepare("SELECT id FROM patients WHERE id=? AND tenant_id=? AND facility_id=?").bind(patient,...scoped(s)).first();if(!valid)return json({detail:"The selected patient is not available in this facility."},404);}
    const id=uid(),t=now(),prepared=lines.map(l=>({description:str(l.description,300),category:str(l.service_code,50)||"SERVICE",quantity:number(l.quantity),unit:Math.round(number(l.unit_price)*100)}));
    const total=prepared.reduce((sum,l)=>sum+Math.round(l.quantity*l.unit),0);
    try{
      await env.DB.batch([
        env.DB.prepare("INSERT INTO invoices(id,tenant_id,facility_id,patient_id,invoice_number,status,currency_code,subtotal_minor,total_minor,balance_minor,created_by,created_at,updated_at) VALUES(?,?,?,?,?,'DRAFT','UGX',?,?,?, ?,?,?)").bind(id,s.tenantId,s.facilityId,patient||null,invoiceNo,total,total,total,s.userId,t,t),
        ...prepared.map(l=>env.DB.prepare("INSERT INTO invoice_lines(id,tenant_id,invoice_id,item_type,description,quantity,unit_price_minor,line_total_minor) VALUES(?,?,?,?,?,?,?,?)").bind(uid(),s.tenantId,id,l.category,l.description,l.quantity,l.unit,Math.round(l.quantity*l.unit)))
      ]);
    }catch{return json({detail:"Invoice could not be saved. Check the invoice number and charge lines."},409);}
    await audit(env,s,"BILLING.INVOICE_CREATED","invoice",id,req);
    return json({id,invoice_number:invoiceNo,patient,status:"DRAFT",subtotal:total/100,paid_total:0,amount:total/100,created_at:t},201);
  }
  const issueInvoice=path.match(/^\/api\/v1\/billing\/invoices\/([^/]+)\/issue\/$/);
  if(issueInvoice&&method==="POST"){
    const denied=await can("BILLING.CREATE");if(denied)return denied;
    const result=await env.DB.prepare("UPDATE invoices SET status='ISSUED',issued_at=?,updated_at=? WHERE id=? AND tenant_id=? AND facility_id=? AND status='DRAFT'").bind(now(),now(),issueInvoice[1],...scoped(s)).run();
    if(!result.meta.changes)return json({detail:"Draft invoice not found or already issued."},409);
    await audit(env,s,"BILLING.INVOICE_ISSUED","invoice",issueInvoice[1],req);
    return json({success:true,status:"ISSUED"});
  }
  if(path==="/api/v1/billing/payments/"&&method==="POST"){
    const denied=await can("BILLING.CREATE");if(denied)return denied;
    const b=await read(req),invoice=str(b.invoice,80),receipt=str(b.receipt_number,80),amount=Math.round(number(b.amount)*100),methodName=str(b.method,30).toUpperCase();
    if(!invoice||!receipt||amount<=0||!["CASH","MOBILE_MONEY","CARD","BANK_TRANSFER","INSURANCE","OTHER"].includes(methodName))return json({detail:"Invoice, receipt number, positive amount and valid payment method are required."},400);
    const target=await env.DB.prepare("SELECT id,balance_minor,status FROM invoices WHERE id=? AND tenant_id=? AND facility_id=?").bind(invoice,...scoped(s)).first<{id:string;balance_minor:number;status:string}>();
    if(!target||target.status==="DRAFT")return json({detail:"An issued invoice is required before payment."},404);
    if(amount>target.balance_minor)return json({detail:"Payment exceeds the outstanding invoice balance."},400);
    const id=uid(),t=now();
    try{await env.DB.batch([
      env.DB.prepare("INSERT INTO payments(id,tenant_id,facility_id,invoice_id,receipt_number,amount_minor,currency_code,method,received_by,received_at,status) VALUES(?,?,?,?,?,?,'UGX',?,?,?,'POSTED')").bind(id,s.tenantId,s.facilityId,invoice,receipt,amount,methodName,s.userId,t),
      env.DB.prepare("UPDATE invoices SET amount_paid_minor=amount_paid_minor+?,balance_minor=balance_minor-?,status=CASE WHEN balance_minor-?=0 THEN 'PAID' ELSE 'PARTIALLY_PAID' END,updated_at=? WHERE id=? AND tenant_id=? AND facility_id=?").bind(amount,amount,amount,t,invoice,...scoped(s))
    ]);}catch{return json({detail:"Payment could not be recorded. Check the receipt number for duplicates."},409);}
    await audit(env,s,"BILLING.PAYMENT_RECORDED","payment",id,req);
    return json({id,invoice,receipt_number:receipt,amount:amount/100,method:methodName,status:"POSTED",received_at:t},201);
  }

  if(path==="/api/v1/hr/staff/"&&method==="GET"){
    const denied=await can("HR.READ");if(denied)return denied;
    const rows=await env.DB.prepare("SELECT s.id,s.employee_number,s.given_name,s.family_name,s.designation,s.department_id,d.name AS department,s.email,s.phone,s.professional_registration,s.employment_status FROM staff_members s LEFT JOIN departments d ON d.id=s.department_id AND d.tenant_id=s.tenant_id WHERE s.tenant_id=? AND s.facility_id=? ORDER BY s.family_name,s.given_name").bind(...scoped(s)).all();
    return json(rows.results);
  }
  if(path==="/api/v1/hr/staff/"&&method==="POST"){
    const denied=await can("HR.MANAGE");if(denied)return denied;
    const b=await read(req),employee=str(b.employee_number,60),given=str(b.given_name,100),family=str(b.family_name,100),designation=str(b.designation,120);
    if(!employee||!given||!family||!designation)return json({detail:"Employee number, given name, family name and designation are required."},400);
    const department=str(b.department,80)||null,id=uid(),t=now();
    if(department){const d=await env.DB.prepare("SELECT id FROM departments WHERE id=? AND tenant_id=? AND facility_id=? AND active=1").bind(department,...scoped(s)).first();if(!d)return json({detail:"The selected department is not available."},404);}
    try{await env.DB.prepare("INSERT INTO staff_members(id,tenant_id,facility_id,employee_number,given_name,family_name,designation,department_id,email,phone,professional_registration,employment_status,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,'ACTIVE',?,?)")
      .bind(id,s.tenantId,s.facilityId,employee,given,family,designation,department,str(b.email,254)||null,str(b.phone,50)||null,str(b.professional_registration,100)||null,t,t).run();}
    catch{return json({detail:"Staff profile could not be saved. The employee number may already exist."},409);}
    await audit(env,s,"HR.STAFF_CREATED","staff_member",id,req);
    return json({id,employee_number:employee,given_name:given,family_name:family,designation,department,employment_status:"ACTIVE"},201);
  }

  const exportMatch=path.match(/^\/api\/v1\/exports\/(patients|invoices|staff)\/$/);
  if(exportMatch&&method==="GET"){
    const dataset=exportMatch[1],format=new URL(req.url).searchParams.get("format")||"csv";
    if(format!=="csv")return json({detail:"This Cloudflare export endpoint currently supports CSV. Use Print page to save a PDF."},400);
    const permission=dataset==="patients"?"PATIENT.READ":dataset==="invoices"?"BILLING.READ":"HR.READ";
    const denied=await can(permission);if(denied)return denied;
    let headers:string[],rows:Record<string,unknown>[];
    if(dataset==="patients"){
      headers=["Patient number","Given name","Middle name","Family name","Date of birth","Sex","Phone","Email","Blood group","Status"];
      const result=await env.DB.prepare("SELECT patient_number,given_name,middle_name,family_name,date_of_birth,sex_at_birth,phone,email,blood_group,status FROM patients WHERE tenant_id=? AND facility_id=? ORDER BY created_at DESC").bind(...scoped(s)).all<Record<string,unknown>>();
      rows=result.results;
    }else if(dataset==="invoices"){
      headers=["Invoice number","Patient","Status","Subtotal UGX","Paid UGX","Balance UGX","Created at"];
      const result=await env.DB.prepare("SELECT i.invoice_number,COALESCE(p.given_name || ' ' || p.family_name,'') AS patient,i.status,i.subtotal_minor/100.0 AS subtotal_ugx,i.amount_paid_minor/100.0 AS paid_ugx,i.balance_minor/100.0 AS balance_ugx,i.created_at FROM invoices i LEFT JOIN patients p ON p.id=i.patient_id AND p.tenant_id=i.tenant_id WHERE i.tenant_id=? AND i.facility_id=? ORDER BY i.created_at DESC").bind(...scoped(s)).all<Record<string,unknown>>();
      rows=result.results;
    }else{
      headers=["Employee number","Given name","Family name","Designation","Department","Email","Phone","Professional registration","Employment status"];
      const result=await env.DB.prepare("SELECT s.employee_number,s.given_name,s.family_name,s.designation,d.name AS department,s.email,s.phone,s.professional_registration,s.employment_status FROM staff_members s LEFT JOIN departments d ON d.id=s.department_id AND d.tenant_id=s.tenant_id WHERE s.tenant_id=? AND s.facility_id=? ORDER BY s.family_name,s.given_name").bind(...scoped(s)).all<Record<string,unknown>>();
      rows=result.results;
    }
    const cell=(value:unknown)=>{const raw=String(value??"");const safe=/^[=+\-@\t\r]/.test(raw)?"'"+raw:raw;return '"'+safe.replace(/"/g,'""')+'"';};
    const csv=[headers.map(cell).join(","),...rows.map(row=>Object.values(row).map(cell).join(","))].join("\r\n");
    await audit(env,s,"REPORT.CSV_EXPORTED",dataset,dataset,req);
    return new Response("\uFEFF"+csv,{status:200,headers:{"content-type":"text/csv; charset=utf-8","content-disposition":'attachment; filename="musawu-'+dataset+'-'+new Date().toISOString().slice(0,10)+'.csv"',"cache-control":"no-store"}});
  }
  return null;
}
