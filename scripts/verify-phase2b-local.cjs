// Reproduce both browser workflows in a regular, authorized local terminal.
// No install, real infrastructure, shell commands, or port outside loopback.
const {spawn,spawnSync}=require("node:child_process");
const path=require("node:path");
const fs=require("node:fs");
const root=path.resolve(__dirname,"..");
const core=path.join(root,"services","core");
const web=path.join(root,"apps","web");
const next=path.join(web,"node_modules","next","dist","bin","next");
const py=process.env.RESQGRID_PYTHON || (process.platform==="win32"?path.join(core,".venv-312-approved","Scripts","python.exe"):"python3");
const backend=Number(process.env.RESQGRID_BACKEND_PORT||8001);
const frontend=Number(process.env.RESQGRID_WEB_PORT||3001);
const env={...process.env,RESQGRID_BACKEND_PORT:String(backend),RESQGRID_WEB_PORT:String(frontend),
  RESQGRID_BROWSER_ARTIFACT_DIR:process.env.RESQGRID_BROWSER_ARTIFACT_DIR||path.join(root,"evidence","browser","phase2b")};
const children=[];
function execute(command,args,cwd){
  const r=spawnSync(command,args,{cwd,env,stdio:"inherit"});
  if(r.error||r.status!==0)throw r.error||new Error(`Command failed: ${command} (exit ${r.status})`);
}
function launch(command,args,cwd){
  const child=spawn(command,args,{cwd,env,stdio:"inherit",windowsHide:true});
  child.on("error",e=>console.error("Server launch error:",e.message));
  children.push(child);return child;
}
function stop(){for(const child of children){if(child.exitCode===null&&!child.killed)child.kill();}}
function sleep(ms){return new Promise(resolve=>setTimeout(resolve,ms));}
async function ready(port,child){
  for(let i=0;i<30;i++){
    if(child.exitCode!==null)throw new Error(`Server on port ${port} stopped (${child.exitCode})`);
    try{const r=await fetch(`http://127.0.0.1:${port}/api/scenarios`,{signal:AbortSignal.timeout(1000)});
      if(r.ok&&(await r.json()).scenarios?.length===4)return;
    }catch{}
    await sleep(500);
  }
  throw new Error(`Loopback readiness timeout on ${port}`);
}
async function main(){
  if(![backend,frontend].every(p=>Number.isInteger(p)&&p>=1024&&p<=65535)||backend===frontend)throw new Error("Invalid loopback ports");
  if(!fs.existsSync(next))throw new Error("Install locked web dependencies first (npm ci)");
  // Avoid accidentally using an old service on these ports.
  for(const p of [backend,frontend]){
    let occupied=false;try{await fetch(`http://127.0.0.1:${p}/`,{signal:AbortSignal.timeout(1000)});occupied=true;}catch{}
    if(occupied)throw new Error(`Port ${p} already responds; choose unused loopback ports or close your earlier server`);
  }
  execute(process.execPath,[next,"build"],web);
  const api=launch(py,["-m","uvicorn","resqgrid.api:app","--host","127.0.0.1","--port",String(backend)],core);
  await ready(backend,api);
  const ui=launch(process.execPath,[next,"start","--hostname","127.0.0.1","--port",String(frontend)],web);
  await ready(frontend,ui);
  if(process.env.RESQGRID_VERIFY_HTTP_ONLY==="1"){execute(process.execPath,[path.join(__dirname,"verify-phase3a-http.cjs")],root);if(process.env.RESQGRID_VERIFY_COVERAGE==="1")execute(process.execPath,[path.join(__dirname,"verify-phase3b-http.cjs")],root);return;}
  execute(process.execPath,[path.join(__dirname,"verify-phase2a-browser.cjs")],root);
  execute(process.execPath,[path.join(__dirname,"verify-phase2b-browser.cjs")],root);
  if(process.env.RESQGRID_VERIFY_JOINT==="1"){execute(process.execPath,[path.join(__dirname,"verify-phase3a-browser.cjs")],root); console.log("PASS: all three production browser workflows");}else console.log("PASS: both production browser workflows");
  if(process.env.RESQGRID_VERIFY_COVERAGE==="1"){execute(process.execPath,[path.join(__dirname,"verify-phase3b-browser.cjs")],root);}
}
process.on("SIGINT",()=>{stop();process.exit(130);});
main().catch(e=>{console.error(e.message);process.exitCode=1}).finally(stop);
