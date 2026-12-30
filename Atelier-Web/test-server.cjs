const assert = require('node:assert/strict');
const {spawn}=require('node:child_process');
const child=spawn(process.execPath,['server.cjs','--no-open'],{cwd:__dirname,windowsHide:true,stdio:['ignore','pipe','inherit']});
async function run(){
 const origin=(await require('node:events').once(child.stdout,'data'))[0].toString().trim();
 const html=await (await fetch(origin)).text();
 const token=html.match(/name="csrf-token" content="([a-f0-9]+)"/)[1];
 const post=(name,args={},headers={})=>fetch(origin+'/api/tool',{method:'POST',headers:{origin,'Content-type':'application/json','X-CSRF-Token':token,...headers},body:JSON.stringify({name,arguments:args})});
 const tool=async(name,args)=>{const a=await(await post(name,args)).json();assert(a.ok,a.error);return a.result;};
 assert.equal((await post('etat',{}, {'X-CSRF-Token':'invalid'})).status,403);
 assert.equal((await post('etat',{}, {origin:'https://example.org'})).status,403);
 assert.equal((await post('catalogue_importer',{path:'C:/Windows/win.ini'})).status,400);
 assert.equal((await fetch(origin+'/api/download?path=C:/Windows/win.ini')).status,404);
 assert.equal((await fetch(origin+'/api/preview?id=C:/Windows/win.ini')).status,400);
 const state=await tool('etat_atelier');
 assert.equal(state.usb_autorise,false);
 const witness=await tool('preparer_temoin_decoupe',{largeur_mm:210,hauteur_mm:297,x_mm:45,y_mm:15,profondeur:2,pression:1,vitesse:1,zone_vierge:true});
 assert.equal(witness.envoi_physique,false);assert.equal(witness.profondeur,2);assert.equal(witness.longueur_mm,60);
 const conf=await tool('confirmer_apercu_decoupe',{code_apercu:witness.code_apercu,accord_apercu:true});
 assert.equal(conf.envoi_physique,false);assert.equal(conf.coupe_disponible,false);
 const mock=await tool('simuler_execution_temoin_decoupe',{code_maquette:conf.code_maquette,operateur_present:true,outil_verrouille:true,support_immobile:true,hauteur_verifiee:true,origine_verifiee:true,zone_libre:true});
 assert.equal(mock.statut,'simulation_terminee');assert.equal(mock.envoi_physique,false);assert.equal(mock.observation_physique,null);
 const cats=await tool('catalogue_agent',{query:'Talima'});
 assert(cats.length>0);
 const png=await fetch(origin+'/api/preview?id='+encodeURIComponent(cats[0].id));
 assert.equal(png.headers.get('Content-Type'),'image/png');
 assert((await png.arrayBuffer()).byteLength>1000);
 const entries=await tool('agenda',{jour:'2026-12-27'});
 const sse=await fetch(origin+'/api/live',{signal:AbortSignal.timeout(6000)});
 let t='';
 for await(const chunk of sse.body){t+=Buffer.from(chunk).toString();if(/^data: \{.*\}\r?$/m.test(t))break;}
 const live=JSON.parse(t.match(/^data: (\{.*\})\r?$/m)[1]);
 assert.equal(typeof live.status,"string");
 assert.equal(typeof live.completed,"number");
 assert.equal(typeof live.total,"number");
 assert(!String(live.reason).includes("Outil indisponible"));
 console.log('Vérifications HTTP, CSRF, aperçu, catalogue, agenda, état et SSE OK.',state.harnais,entries.length,live.status,live.reason||'');
}
run().catch(e=>{console.error(e);process.exitCode=1;}).finally(()=>child.kill());
