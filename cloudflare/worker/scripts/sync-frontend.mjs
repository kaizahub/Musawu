import { copyFile, mkdir } from "node:fs/promises";
import { dirname, resolve } from "node:path";
const source = resolve("../../index.html");
const destination = resolve("public/index.html");
await mkdir(dirname(destination), { recursive: true });
await copyFile(source, destination);
console.log("Synced repository index.html to Cloudflare Worker static assets.");
