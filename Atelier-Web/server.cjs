'use strict';
// Atelier local. Le processus MCP garde l’état du plan entre deux clics.
const http = require('node:http');
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const { spawn, execFile, execFileSync } = require('node:child_process');
const { createInterface } = require('node:readline');
const run = require('node:util').promisify(execFile);
const cwd = __dirname;
const root = path.join(cwd, '..', 'Atelier-Voix-Simulation');
const python = path.join(process.env.ProgramFiles, 'Inkscape','bin','python.exe');
const web = path.join(cwd,'public');
const opts = {cwd, windowsHide:true, encoding:'utf8'};
const silent = process.argv.includes('--no-open');
let activate=()=>{};
if(silent)start(null);
else require('./singleton.cjs')(start,()=>activate());

function start(lease){
const cfg = JSON.parse(execFileSync(python,['-B','companion.py','config'],opts));
const usb = cfg.usb && !silent && process.env.CURIO_USB_OPT_IN !== '0';
const csrf = crypto.randomBytes(32).toString('hex');
const boot = crypto.randomBytes(4).toString('hex');
const allowed = new Set(('lire_media_v116 mesurer_hauteur_a4 preparer_media_studio preparer_temoin_decoupe confirmer_apercu_decoupe simuler_execution_temoin_decoupe agenda agenda_noter agenda_terminer bilan_reglages noter_essai observations_hauteur calibrer_hauteur identifier_outils enregistrer_hauteur etat_atelier diagnostic_machine rapport_execution reprendre_travail reprendre_en_cours valider_travail annuler executer_perimetre executer_essai executer_travail surveiller_travail clore_suivi_interrompu '+
 'catalogue catalogue_agent catalogue_annoter catalogue_favori catalogue_importer image_apercu analyser_image preparer_export lettrage etat zone_utilisable perimetre_gravure plan_atelier apercu controle connaissance feedback_atelier feedback_liste journal essai_releve preparer lancer_simulation ouvrir_panneau_feutre').split(' '));
const granted = new Set();
const clients = new Set();
const workers = [];
let lastSeen = Date.now(), importsOpen=false, origin, host, exiting=false;

function worker(args, hardware=false){
  const child=spawn(python,['-B',...args],{...opts,env:{...process.env,CURIO_USB_OPT_IN:hardware && usb?'1':'0'}});
  workers.push(child);
  let request=0,dead=false;
  const waiters=new Map();
  function fail(){
    dead=true;
    for(const job of waiters.values()) job.reject(new Error('Harnais déconnecté. Rouvrez l’Atelier. Aucun nouvel envoi automatique.'));
    waiters.clear();
  }
  child.stdout.setEncoding('utf8');
  child.stderr.on('data',buf=>console.error(buf.toString()));
  child.on('exit',fail);child.on('error',fail);child.stdin.on('error',fail);
  createInterface({input:child.stdout}).on('line',line=>{
    try{
      const answer=JSON.parse(line),job=waiters.get(answer.id);
      if(!job)return;
      waiters.delete(answer.id);
      if(answer.error)job.reject(new Error(answer.error.message));
      else job.resolve(answer.result);
    } catch {fail();}
  });
  return (method,params)=>new Promise((resolve,reject)=>{
    if(dead||exiting)return reject(new Error('Service local arrêté'));
    if(waiters.size>=128)return reject(new Error('Service occupé'));
    const id=++request;
    waiters.set(id,{resolve,reject});
    child.stdin.write(JSON.stringify({jsonrpc:'2.0',id,method,params})+'\n');
  });
}

function bridge(hardware){
  const rpc=worker([path.join(root,'mcp_curio.py')],hardware);
  const ready=rpc('initialize',{protocolVersion:'2024-11-05',capabilities:{},clientInfo:{name:'Atelier-Web',version:'1.0'}})
    .then(()=>rpc('tools/list',{})).then(x=>new Set(x.tools.map(t=>t.name)));
  return async(name,args={})=>{
    if(!(await ready).has(name))throw new Error('Outil indisponible : '+name+' · relancez l’Atelier après la mise à jour.');
    const reply=await rpc('tools/call',{name,arguments:args});
    const text=reply.content[0].text;
    if(reply.isError)throw new Error(text);
    return JSON.parse(text);
  };
}
const call=bridge(true),monitor=bridge(false);
const traces=worker(['companion.py','traces']);
const preview=worker(['companion.py','previews']);
const isExport=p=>typeof p==='string' && path.dirname(p).toLowerCase()===path.join(cfg.data,'exports').toLowerCase()
   && /^[a-f0-9]{32}\.(svg|png|json)$/i.test(path.basename(p)) && fs.existsSync(p) && !fs.lstatSync(p).isSymbolicLink();
const lockFile=path.join(root,'manoeuvre.lock')
const locked=()=>fs.existsSync(lockFile)
const motions=new Set(['mesurer_hauteur_a4','executer_perimetre','executer_essai','executer_travail','reprendre_en_cours','ouvrir_panneau_feutre','essai_releve'])
let moving=0
async function tool(name,args){
  if(motions.has(name)&&locked())throw Error('Atelier désarmé. Vérifie le logement avant de réarmer.')
  if(!allowed.has(name)||!args||Object.getPrototypeOf(args)!==Object.prototype)throw Error('Requête inconnue');
  if(name==='clore_suivi_interrompu'&&moving)throw Error('Attends la fin de la commande en cours.');
  if(name==='catalogue_importer' && !granted.has(args.path) && !isExport(args.path))throw Error('Sélectionnez ce fichier dans l’Atelier.');
  let result
  if(motions.has(name))moving++
  try{result=await (name==='surveiller_travail'?monitor:call)(name,args)}
  finally{if(motions.has(name))moving--}
  if(name==='agenda')for(const entry of result)if(entry.fichier)granted.add(entry.fichier);
  return result;
}
async function pick(){
  if(importsOpen)throw Error('Une sélection est déjà ouverte.');
  importsOpen=true;
  try{
    const selected=JSON.parse((await run(python,['-B','companion.py','pick'],opts)).stdout);
    for(const item of selected)await call('catalogue_importer',{path:item.path});
    return selected;
  }finally{importsOpen=false;}
}
// Une version commune au HTML et au flux évite les rechargements en boucle.
function uiVersion(){
  const hash=crypto.createHash('sha256');
  hash.update(boot);
  for(const name of fs.readdirSync(web).sort()){
    if(!/\.(html|css|m?js|svg|png)$/i.test(name))continue;
    const stat=fs.statSync(path.join(web,name));
    hash.update(JSON.stringify([name,stat.size,stat.mtimeMs]));
  }
  return hash.digest('hex').slice(0,20);
}
let polling=false,lastStatus='idle';
async function tick(){
  if(!clients.size||polling)return;
  polling=true;
  let state;
  try{state=await monitor('surveiller_travail');}
  catch(err){state={status:'stale',stale:true,reason:err.message};}
  finally{polling=false;}
  lastStatus=state.status||'idle';
  state.disarmed=locked();state.motionPending=moving>0;
  let version='';
  try{version=uiVersion();}catch{} // Remplacement atomique d'un fichier en cours.
  for(const client of clients)if(!client.writableNeedDrain){
    client.write('data: '+JSON.stringify(state)+'\n\n');
    if(version)client.write('event: version\ndata: '+version+'\n\n');
  }
}
function launch(file,args){
  const child=spawn(file,args,{cwd,detached:true,stdio:'ignore',windowsHide:false});
  child.unref();
}
function json(res,data,code=200){
  res.writeHead(code,{'Content-Type':'application/json; charset=utf-8'});
  res.end(JSON.stringify(data));
}
async function handle(req,res){
  res.setHeader('X-Content-Type-Options','nosniff');
  res.setHeader('Cross-Origin-Resource-Policy','same-origin');
  res.setHeader('X-Frame-Options','DENY');
  res.setHeader('Referrer-Policy','no-referrer');
  res.setHeader('Cache-Control','no-store');
  res.setHeader('Content-Security-Policy',"default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; font-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; object-src 'none'; form-action 'none'");
  const h=req.headers;
  if(h.host!==host || (h.origin && h.origin!==origin) || (h['sec-fetch-site']&&!['none','same-origin'].includes(h['sec-fetch-site'])))return res.writeHead(403).end();
  const url=new URL(req.url,origin);
  const route=decodeURIComponent(url.pathname);
  lastSeen=Date.now();
  if(req.method==='POST'){
    if(h.origin!==origin || h['x-csrf-token']!==csrf || !/^application\/json\b/i.test(h['content-type']||''))return res.writeHead(403).end();
    const chunks=[];
    let size=0;
    for await(const buf of req){size+=buf.length;if(size>262144)throw Error('Requête trop grande');chunks.push(buf);}
    const body=JSON.parse(Buffer.concat(chunks).toString('utf8')||'{}');
    let result;
    if(route==='/api/manoeuvre'){
      if(!usb)throw Error('Commande indisponible hors ligne.')
      if(body.disarm===true){
        fs.writeFileSync(lockFile,String(Date.now()))
        fs.writeFileSync(path.join(root,'annuler-panneau'),String(Date.now()))
        await call('annuler',{evenement:crypto.randomUUID()})
      }else if(body.disarm===false&&body.clear===true){
        const d=await monitor('surveiller_travail')
        if(moving||d.stale||!['idle','complete','stopped'].includes(d.status))throw Error('Arrêt non confirmé. Vérifie la machine.')
        const x=await call('identifier_outils')
        const atHome=p=>Array.isArray(p)&&p.length===3&&[0,1].includes(p[0])&&[0,1].includes(p[1])&&p[2]===10
        if(moving||x.etat_brut!=='0'||!atHome(x.position_brute))throw Error('Repos à l’origine non confirmé.')
        if(locked())fs.unlinkSync(lockFile)
      }else throw Error('Commande incomplète.')
      result={disarmed:locked()}
    }
    else if(route==='/api/cut-preview') result=await traces('cut',body);
    else if(route==='/api/traces') result=await traces('traces',body);
    else if(route==='/api/tool') result=await tool(body.name,body.arguments===undefined?{}:body.arguments);
    else if(route==='/api/import') result=await pick();
    else if(route==='/api/legacy'){
      if(locked())throw Error('Atelier désarmé.')
      launch(path.join(path.dirname(python),'pythonw.exe'),['-B',path.join(cfg.prod,'atelier.py')]);
      result={ouvert:true};
    }
    else return res.writeHead(404).end();
    return json(res,{ok:true,result});
  }
  if(req.method!=='GET')return res.writeHead(405).end();
  if(route==='/api/trace'){
    const id=url.searchParams.get('id')
    if(!/^[a-f0-9]{32}$/.test(id||''))return res.writeHead(400).end()
    const file=path.join(root,'parcours-dot.json')
    if(!fs.existsSync(file))return json(res,null)
    const trace=JSON.parse(await fs.promises.readFile(file,'utf8'))
    return json(res,trace.id===id?trace:null)
  }
  if(route==='/api/live'){
    res.writeHead(200,{'Content-Type':'text/event-stream; charset=utf-8','Connection':'keep-alive'});
    res.write(': Atelier\n\n');clients.add(res);
    res.on('close',()=>{clients.delete(res);lastSeen=Date.now();});
    tick();return;
  }
  if(route==='/api/preview'){
    const key=url.searchParams.get('id');
    if(!key||key.length>4096)throw Error('Aperçu introuvable');
    const data=await preview('png',{key});
    return res.writeHead(200,{'Content-Type':'image/png','Cache-Control':'private, max-age=30'}).end(Buffer.from(data,'base64'));
  }
  if(route==='/api/download'){
    const file=url.searchParams.get('path');
    if(!isExport(file))return res.writeHead(404).end();
    res.writeHead(200,{'Content-Type':'application/octet-stream','Content-Disposition':'attachment; filename="'+path.basename(file)+'"'});
    return fs.createReadStream(file).on('error',()=>res.destroy()).pipe(res);
  }
  const rel=route==='/'?'index.html':route.slice(1);
  if(!/^[a-zA-Z0-9_./-]+$/.test(rel)||rel.includes('..')||rel.startsWith('/'))return res.writeHead(404).end();
  const mime={'.html':'text/html; charset=utf-8','.css':'text/css; charset=utf-8','.js':'text/javascript; charset=utf-8','.mjs':'text/javascript; charset=utf-8','.png':'image/png','.svg':'image/svg+xml','.ico':'image/x-icon','.woff2':'font/woff2','.jpg':'image/jpeg','.webp':'image/webp'}[path.extname(rel)];
  const file=path.resolve(web,rel);
  if(!mime||!fs.existsSync(file)||!fs.realpathSync(file).startsWith(web+path.sep))return res.writeHead(404).end();
  let data=await fs.promises.readFile(file);
  if(mime.startsWith('text/html'))data=data.toString('utf8').replace(/<head\b[^>]*>/i,'$&<meta name="atelier-lock" content="3"><meta name="ui-version" content="'+uiVersion()+'"><meta name="csrf-token" content="'+csrf+'">');
  res.writeHead(200,{'Content-Type':mime}).end(data);
}
const server=http.createServer((req,res)=>handle(req,res).catch(err=>{
  if(!res.headersSent)json(res,{ok:false,error:String(err.message||'Erreur locale')},400);
  else res.destroy();
}));
function stop(){
  if(exiting)return;
  exiting=true;
  for(const client of clients)client.end();
  for(const child of workers)child.stdin.end();
  server.close();
  process.exitCode=0;
  clearInterval(clock);
  if(lease)lease.close();
}
const clock=setInterval(()=>{
  const jobActive=!['idle','complete','stopped','error','stale'].includes(lastStatus);
  if(!silent&&!importsOpen&&!jobActive&&!clients.size&&Date.now()-lastSeen>45000)return stop();
  tick();
},300);
process.on('SIGINT',stop);
process.on('SIGTERM',stop);
// Reprise de la fenêtre existante après mise à jour locale.
const resumePort=Number(process.argv.find(x=>/^--resume-port=\d+$/.test(x))?.split('=')[1]||0);
server.listen(resumePort,'127.0.0.1',()=>{
  host='127.0.0.1:'+server.address().port;origin='http://'+host;
  console.log(origin);
  if(!silent){
    const edge=[process.env['ProgramFiles(x86)'],process.env.ProgramFiles].map(p=>path.join(p,'Microsoft/Edge/Application/msedge.exe')).find(fs.existsSync);
    if(!edge)throw Error('Microsoft Edge introuvable');
    let opening=0, connected=false;
    server.on('request',req=>{if(req.url==='/api/live')connected=true;});
    activate=()=>{
      if(exiting)return;
      if(clients.size || (Date.now()-opening<(connected ? 2500:15000))){
        const child=spawn('wscript.exe',[path.join(cwd,'activer.vbs')],{cwd,windowsHide:true,stdio:'ignore'});
        child.unref();
        return;
      }
      connected=false;
      opening=lastSeen=Date.now();
      launch(edge,['--app='+origin+'/','--window-size=1380,900']);
    };
    if(!resumePort)activate();
  }
});

}
