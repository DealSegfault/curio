import {createMediaGuide} from './media-guide.js'
import {drawLivePath,createEtaTracker,drawMmPerSec,TRAVEL_MM_S,STROKE_OVERHEAD_S} from './live-plot.js'
import {formatAgendaDetails} from './agenda-format.js'
const $=s=>document.querySelector(s), view=$('#view'), actions=$('#actions')
const esc=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))
const token=$('meta[name=csrf-token]').content
let requests=0,reloading=false,hydrated=false,lastDraftSync=Promise.resolve()
function reloadIfIdle(){
 if(reloading||!hydrated||live?.motionPending||!['idle','complete','stopped','error','stale'].includes(live?.status||'idle'))return false
 if(!saveWorkspace())return false
 reloading=true
 Promise.race([lastDraftSync,new Promise(r=>setTimeout(r,450))]).finally(()=>location.reload())
 return true
}
async function post(path,data={}){
 requests++
 try{return await sendRequest(path,data)}finally{requests--}
}
async function sendRequest(path,data={}){
 const r=await fetch('/api/'+path,{method:'POST',headers:{'Content-Type':'application/json','X-CSRF-Token':token},body:JSON.stringify(data)})
 if(r.status===403){reloadIfIdle();throw Error('Accès refusé. Recharge la fenêtre de l’atelier.')}
 const res=await r.json();if(!res.ok)throw Error(res.error||'Erreur locale');return res.result
}
const tool=(name,args={})=>post('tool',{name,arguments:args})
let timer
function toast(text){const node=$('#toast');node.textContent=text;node.hidden=false;clearTimeout(timer);timer=setTimeout(()=>node.hidden=true,5500)}
window.addEventListener('unhandledrejection',e=>toast(e.reason?.message||'Connexion locale perdue'))
const media=createMediaGuide(tool)
let current,cleanup,live,connected=false,usbPresent=null,lastLive=0
const canPollMedia=()=>connected&&usbPresent!==false&&['idle','complete','stopped','error'].includes(live?.status)
const state={},ctx={media,canPoll:canPollMedia,onLive:fn=>{repaint=fn},save:()=>queueSave(),tool,cut:args=>post("cut-preview",args),traces:args=>post("traces",args),toast,navigate,state,importFiles:()=>post('import'),preview:id=>'/api/preview?id='+encodeURIComponent(id)}
const pages={
 agenda:['Agenda','Carnet de bord','M4 5h16v16H4z M4 10h16 M8 3v4 M16 3v4 M8 14h2 M14 14h2 M8 17h2'],
 creation:['Création','Création','M3 21l5-1 13-13-4-4L4 16z M14 6l4 4 M4 16l4 4'],
 essais:['Réglages','Réglages et essais','M3 6h5 M12 6h9 M3 12h11 M18 12h3 M3 18h3 M10 18h11 M8 4h4v4H8z M14 10h4v4h-4z M6 16h4v4H6z'],
 suivi:['Suivi en direct','Suivi en direct','M2 12h5l3-8 4 16 3-8h5']
}
$('nav').innerHTML=Object.entries(pages).map(([k,[label,,path]])=>'<button data-page="'+k+'"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="'+path+'"/></svg>'+label+'</button>').join('')
for(const b of document.querySelectorAll('nav button'))b.onclick=()=>navigate(b.dataset.page)
async function navigate(k){
 if(!pages[k])return
 if(k!=='creation'&&k!=='suivi')media.stopWaiting()
 cleanup?.();cleanup=null;repaint=()=>{};current=k
 for(const b of document.querySelectorAll('nav button')){if(b.dataset.page===k)b.setAttribute('aria-current','page');else b.removeAttribute('aria-current')}
 $('h1').textContent=pages[k][1];$('#kicker').textContent='Atelier Curio 2   /   '+new Date().toLocaleDateString('fr-FR',{weekday:'long',day:'numeric',month:'long'})
 actions.replaceChildren();let root=document.createElement('div');view.replaceChildren(root);window.scrollTo(0,0)
 if(k==='agenda')await agenda(root)
 if(k==='essais')settings(root)
 if(k==='suivi'){const off=monitor(root);if(typeof off==='function')cleanup=off}
 if(k==='creation'){const mod=await import('./creation.js');if(current===k){const off=await mod.mount(root,ctx);if(typeof off==='function'){if(current===k)cleanup=off;else off()}}}
}
$('#legacy').onclick=async()=>{if(confirm('Ouvrir les outils historiques dans une fenêtre séparée ? Ne connecte pas deux pilotes simultanément.'))await post('legacy')}
const iso=d=>[d.getFullYear(),String(d.getMonth()+1).padStart(2,'0'),String(d.getDate()).padStart(2,'0')].join('-')
const today=()=>iso(new Date()), asDate=x=>new Date(x+'T12:00:00')
let day=today(),filter='day',query='',includeImports=false
const fold=s=>s.toLowerCase().normalize('NFD').replace(/\p{M}/gu,'')
async function agenda(root){
 actions.innerHTML='<button id="now">Aujourd’hui</button><button class="primary" id="newNote">＋ Ajouter une note</button>'
 root.innerHTML=`<div class="split"><div class="stack"><section class="sheet stack cal"><div class="spread"><button class="arrow" aria-label="Mois précédent" id="prev">‹</button><h3 id="period"></h3><button class="arrow" aria-label="Mois suivant" id="next">›</button></div><div id="month"></div><button id="last">Dernier jour d’activité</button></section>
 <div id="pending" class="sheet"></div></div><section class="stack"><div class="row"><input type="search" id="search" aria-label="Rechercher sur toutes les dates" placeholder="Rechercher un dessin, un réglage…" maxlength="120"><button id="all">Toutes les dates</button></div><div class="spread"><h2 id="day"></h2><label class="muted"><input type="checkbox" id="imports"> Imports inclus</label></div><div id="list"><p>Lecture du carnet…</p></div></section></div>`
 let all=[],dialog=$('#note'),form=dialog.querySelector('form')
 function note(x={}){
  form.reset();form.elements.titre.value=x.titre||'';dialog.showModal()
  form.onsubmit=async e=>{e.preventDefault();const args=Object.fromEntries(new FormData(form));if(!args.titre.trim()||!(args.details.trim()||args.suite.trim())){form.elements.details.focus();form.elements.details.placeholder='Ajoute un résultat ou une prochaine étape.';return}
   const submit=form.querySelector('button.primary');submit.disabled=true
   try{await tool('agenda_noter',args);dialog.close();day=today();query='';filter='day';await refresh()}catch(e){alert(e.message)}finally{submit.disabled=false}}
 }
 $('#dismiss').onclick=()=>dialog.close();$('#newNote').onclick=()=>note()
 function choose(d){day=d;filter='day';query='';render()}
 $('#now').onclick=()=>choose(today())
 $('#last').onclick=()=>choose(all.find(x=>x.type!=='Bibliothèque')?.date||today())
 $('#imports').checked=includeImports;$('#imports').onchange=e=>{includeImports=e.target.checked;render()}
 $('#search').value=query;$('#search').oninput=e=>{query=e.target.value;filter='all';render()}
 $('#all').onclick=()=>{filter='all';query='';render()}
 for(const [id,n] of [['prev',-1],['next',1]])$('#'+id).onclick=()=>{const d=asDate(day);choose(iso(new Date(d.getFullYear(),d.getMonth()+n,1)))}
 function render(){
  if(!root.isConnected)return
  const rows=all.filter(x=>includeImports||x.type!=='Bibliothèque'),marks=new Set(rows.map(x=>x.date)),d=asDate(day),year=d.getFullYear(),m=d.getMonth()
  $('#period').textContent=d.toLocaleDateString('fr-FR',{month:'long',year:'numeric'})
  let grid=Array.from('LMMJVSD',x=>'<small>'+x+'</small>').join('')+'<span></span>'.repeat((new Date(year,m,1).getDay()+6)%7)
  for(let i=1;i<=new Date(year,m+1,0).getDate();i++){const date=iso(new Date(year,m,i));grid+='<button data-date="'+date+'" aria-label="'+date+(marks.has(date)?', activité':'')+'" aria-pressed="'+(date===day&&filter==='day')+'" '+(marks.has(date)?'data-active':'')+'>'+i+'</button>'}
  $('#month').innerHTML=grid;$('#month').onclick=e=>{if(e.target.dataset.date)choose(e.target.dataset.date)}
  const pending=rows.filter(x=>x.suite&&!x.termine)
  $('#pending').innerHTML=`<div class="spread"><h3>À reprendre</h3><strong>${pending.length}</strong></div><p>${esc(pending[0]?.suite||'Aucune étape en attente.')}</p><button>Voir les étapes →</button>`
  $('#pending button').onclick=()=>{filter='pending';query='';render()}
  $('#search').value=query
  const list=filter==='pending'?pending:filter==='day'?rows.filter(x=>x.date===day):rows.filter(x=>fold([x.titre,x.type,x.details,x.suite,x.date].join(' ')).includes(fold(query)))
  if(filter==='day')list.sort((a,b)=>Number(b.type==='Bilan')-Number(a.type==='Bilan'))
  $('#day').textContent=filter==='day'?d.toLocaleDateString('fr-FR',{weekday:'long',day:'numeric',month:'long'}):filter==='pending'?'Étapes à reprendre':'Historique · '+list.length
  $('#list').innerHTML=list.map((x,i)=>`<details class="event" ${i===0?'open':''}><summary><small>${filter==='day'?esc(x.heure.slice(0,5)||'Bilan'):asDate(x.date).toLocaleDateString('fr-FR',{dateStyle:'short'})}</small><div><span class="tag">${esc(x.type)}</span><b>${esc(x.titre)}</b></div></summary><div class="body">${formatAgendaDetails(x.details,{fichier:x.fichier,preview:ctx.preview})}
  ${x.suite?`<p class="next"><b>${x.termine?'Terminé':'À reprendre'}</b><br>${esc(x.suite)}</p>`:''}
  <div class="row" data-i="${i}">${x.fichier?'<button data-act="open">Rouvrir le dessin</button>':''}<button data-act="note">Ajouter une note</button>${x.suite&&!x.termine?'<button data-act="done">Étape terminée</button>':''}</div></div></details>`).join('')||'<div class="sheet empty">Aucune entrée ici.<br>Choisis un jour marqué ou le dernier jour d’activité.</div>'
  $('#list').onclick=async e=>{const b=e.target.closest('button[data-act]');if(!b)return;const x=list[b.parentNode.dataset.i]
   if(b.dataset.act==='open'){state.reopenPath=x.fichier;await navigate('creation')}
   if(b.dataset.act==='note')note(x)
   if(b.dataset.act==='done'&&confirm('Marquer comme terminé ?\n'+x.suite)){await tool('agenda_terminer',{ref:x.id});await refresh()}}
 }
 async function refresh(){all=await tool('agenda',{imports:true});if(!state.opened){day=all.find(x=>x.type!=='Bibliothèque')?.date||today();state.opened=true}render()}
 $('#list').addEventListener('error',e=>{if(e.target?.matches?.('img.ev-thumb,img.ev-source'))e.target.hidden=true},true)
 await refresh()
}

const draft={mode:'dessin',matiere:'',outil:'',fixation:'',pression:1,vitesse:1,passes:1,profondeur:1,note:'',commentaire:'',conforme:'',hauteur_declaree:false,avant:'',apres:''}
function settings(root){
 const d=draft,profile=()=>({mode:d.mode,matiere:d.matiere.trim(),outil:d.outil.trim(),fixation:d.fixation.trim()})
 const fields=d.mode==='gravure'
  ?[['matiere','Matériau et épaisseur','Plexiglas 2 mm'],['outil','Outil','Pointe de gravure'],['fixation','Fixation','Bac de récupération + ruban']]
  :[['matiere','Matériau et épaisseur','Papier 180 g/m²'],['outil','Outil','Feutre'],['fixation','Fixation','Adhérence électrostatique']]
 const scales=[['pression','Force',33],['vitesse','Vitesse',30],['passes','Passes',10],['profondeur','Cran AutoBlade',10]]
 root.className='stack'
 root.innerHTML=`<section class="sheet fields"><label>Mode<select id="mode"><option value="dessin">Dessin</option><option value="gravure">Gravure</option><option value="decoupe">Découpe</option></select></label>${fields.map(([id,n,h])=>`<label>${n}<input id="${id}" placeholder="${h}" maxlength="100" value="${esc(d[id])}"></label>`).join('')}</section>
 <div class="duo"><section class="sheet stack"><h2>Détection de l’épaisseur</h2>
 <p>Fixe le support à plat. Vérifie que le capteur du porte-outil 2 se trouve au-dessus du matériau, loin du bord. Sur une surface brillante, choisis une zone de ruban mat hors motif.</p>
 <div><button id="avant">1 · Lire avant</button><p class="muted" id="a0"></p></div>
 <p>Appuie sur le bouton de détection de la Curio. Attends l’arrêt complet avant de faire la lecture suivante.</p>
 <div><button id="apres">2 · Lire après arrêt</button><p class="muted" id="a1"></p></div>
 <p class="muted">Les positions USB ne mesurent pas l’épaisseur. L’appui sur le bouton n’est pas détecté automatiquement.</p>
 <label><input id="checked" type="checkbox"> J’ai vérifié la mesure sur la machine</label>
 <div class="row"><button id="height">Consigner ma vérification</button><button id="reset">Nouveau montage</button></div></section>
 <section class="sheet stack"><h2>Carnet d’essais</h2>
 <div class="duo sliders">${scales.map(([id,n,max])=>`<label><span class="spread">${n} <output id="o${id}" for="${id}">${d[id]}</output></span><input id="${id}" type="range" min="1" max="${max}" step="1" value="${d[id]}"><span class="spread muted"><span>1</span><span>${max}</span></span></label>`).join('')}</div>
 <p class="muted">Échelles indicatives de Studio pour consigner tes essais. Aucun réglage envoyé au pilote. Choisis la vitesse réelle du feutre dans Création (1 ou 2).</p>
 <div class="fields"><label>Note sur 5<select id="score"><option value="">Choisir</option>${[1,2,3,4,5].map(x=>'<option>'+x+'</option>').join('')}</select></label><label>Conforme<select id="ok"><option value="">À vérifier</option><option>Oui</option><option>Non</option></select></label></div>
 <textarea rows="2" id="comment" aria-label="Résultat" placeholder="Finesse, densité, bavures, résultat au tirage…"></textarea>
 <button class="primary" id="record">Enregistrer l’essai</button></section></div>
 <section class="sheet stack"><div class="spread"><h2>Vitesse et force</h2><button id="compare">Comparer ce profil</button></div><div id="results" class="scroll muted">Choisis les mêmes matériau, outil et fixation pour comparer les combinaisons essayées.</div></section>`
 const w=document.createElement('section');w.className='sheet stack'
 w.innerHTML='<h2>Témoin de découpe — 15 mm</h2><p>Préparation virtuelle uniquement. Pilote AutoBlade non qualifié.</p><div class="fields"><label>Largeur papier (mm)<input type="number" id="cw" value="210"></label><label>Hauteur papier (mm)<input type="number" id="ch" value="297"></label><label>X depuis le bord gauche (mm)<input type="number" id="cx" value="45"></label><label>Y depuis le bord haut (mm)<input type="number" id="cy" value="15"></label></div><label><input id="blank" type="checkbox"> Zone vierge vérifiée sur le papier</label><p>Réglages du carnet ci-dessus, une seule passe.</p><button id="wpreview">Préparer le témoin virtuel</button><div id="wresult" aria-live="polite"></div><button id="wconfirm" disabled>Confirmer cet aperçu, sans mouvement</button>'
 root.append(w)
 let pending=null
 let revision=0
 const invalidate=()=>{revision++;pending=null;$('#wconfirm').disabled=true;$('#wresult').replaceChildren()}
 for(const id of ['cw','ch','cx','cy','blank','pression','vitesse','profondeur','passes','checked','matiere','outil','fixation'])$('#'+id).addEventListener('input',invalidate)
 $('#wpreview').onclick=async()=>{
  invalidate()
  if(d.mode!=='decoupe')return toast('Choisis le mode Découpe.')
  if(d.passes!==1)return toast('Le témoin est limité à une passe.')
  const stamp=revision
  const r=await tool('preparer_temoin_decoupe',{largeur_mm:$('#cw').valueAsNumber,hauteur_mm:$('#ch').valueAsNumber,x_mm:$('#cx').valueAsNumber,y_mm:$('#cy').valueAsNumber,profondeur:d.profondeur,pression:d.pression,vitesse:d.vitesse,zone_vierge:$('#blank').checked})
  if(!root.isConnected||stamp!==revision)return
  pending=r
  const result=$('#wresult'),ns='http://www.w3.org/2000/svg',svg=document.createElementNS(ns,'svg'),rect=document.createElementNS(ns,'rect')
  svg.setAttribute('viewBox','0 0 '+r.support_mm.join(' '));svg.setAttribute('width','160');svg.setAttribute('height','220');svg.style.background='white';svg.style.border='1px solid grey'
  rect.setAttribute('x',r.contour_mm[0][0]);rect.setAttribute('y',r.contour_mm[0][1]);rect.setAttribute('width','15');rect.setAttribute('height','15');rect.setAttribute('fill','none');rect.setAttribute('stroke','black');svg.append(rect)
  const info=document.createElement('p');info.textContent='15 × 15 mm · 60 mm · cran '+r.profondeur+' · force '+r.pression+' · vitesse '+r.vitesse+' · 1 passe. '+r.blocage
  result.replaceChildren(svg,info);$('#wconfirm').disabled=false
 }
 $('#wconfirm').onclick=async()=>{
  const r=pending;pending=null;$('#wconfirm').disabled=true;if(!r)return
  const q=await tool('confirmer_apercu_decoupe',{code_apercu:r.code_apercu,accord_apercu:true})
  if(!root.isConnected)return
  const p=document.createElement('p');p.textContent=q.statut;$('#wresult').append(p)
  const f=document.createElement('fieldset'),l=document.createElement('legend');l.textContent='Hypothèses de la maquette uniquement (aucune lecture machine)';f.append(l)
  const checks={operateur_present:'Opérateur présent',outil_verrouille:'Outil verrouillé',support_immobile:'Support fixé',hauteur_verifiee:'Hauteur vérifiée',origine_verifiee:'Origine vérifiée',zone_libre:'Zone et mains dégagées'}
  const boxes={}
  for(const [key,value] of Object.entries(checks)){
   const label=document.createElement('label'),box=document.createElement('input');box.type='checkbox';boxes[key]=box;label.append(box,' '+value);f.append(label)
  }
  const b=document.createElement('button');b.textContent='Simuler les étapes (aucun USB)';f.append(b)
  b.onclick=async()=>{
   const args=Object.fromEntries(Object.entries(boxes).map(([k,v])=>[k,v.checked]))
   if(!Object.values(args).every(Boolean))return toast('Confirme les hypothèses pour la maquette.')
   b.disabled=true
   const stamp=revision
   const sim=await tool('simuler_execution_temoin_decoupe',{...args,code_maquette:q.code_maquette})
   if(!root.isConnected||stamp!==revision)return
   const res=document.createElement('p');res.textContent=sim.statut+' · '+sim.evenements.length+' événements synthétiques · aucune coupe réelle ni lecture USB.'
   f.append(res)
  }
  $('#wresult').append(f)
 }
 function status(){
  $('#a0').textContent=d.avant;$('#a1').textContent=d.apres;$('#checked').checked=d.hauteur_declaree
  $('#profondeur').disabled=d.mode!=='decoupe';$('#oprofondeur').textContent=d.mode==='decoupe'?d.profondeur:'—'
  $('#score').value=d.note;$('#ok').value=d.conforme;$('#comment').value=d.commentaire
 }
 function reset(newMount=false){media.reset({newMount});d.avant=d.apres='';d.hauteur_declaree=false;invalidate();status()}
 $('#mode').value=d.mode;status()
 $('#mode').onchange=e=>{media.reset({newMount:true});Object.assign(d,{mode:e.target.value,pression:1,vitesse:1,profondeur:1,passes:1,note:'',conforme:'',commentaire:'',avant:'',apres:'',hauteur_declaree:false});settings(root)}
 for(const [id] of fields)$('#'+id).oninput=e=>{d[id]=e.target.value;reset(true);$('#results').textContent='Profil modifié. Actualise la comparaison.'}
 for(const [id] of scales)$('#'+id).oninput=e=>{d[id]=e.target.valueAsNumber;$('#o'+id).textContent=d[id];if(id==='profondeur')reset(false)}
 $('#checked').onchange=e=>d.hauteur_declaree=e.target.checked;$('#reset').onclick=()=>reset(true)
 $('#score').onchange=e=>d.note=e.target.value;$('#ok').onchange=e=>d.conforme=e.target.value;$('#comment').oninput=e=>d.commentaire=e.target.value
 for(const id of ['avant','apres'])$('#'+id).onclick=async()=>{
  if(id==='avant')reset()
  const area=root.querySelectorAll('button,input,select,textarea');const r=Array.from(area).filter(x=>!x.disabled);r.forEach(x=>x.disabled=true)
  try{const x=await tool('identifier_outils');d[id]=new Date().toLocaleTimeString('fr-FR')+' • '+x.firmware+' • état '+x.etat_brut+' • position '+x.position_brute.join(', ')+' • outils '+x.outils_bruts;if(root.isConnected)status()}
  finally{r.forEach(x=>x.disabled=false)}
 }
 $('#height').onclick=async()=>{if(!d.matiere.trim()||!(d.hauteur_declaree||d.apres))return toast('Indique le matériau et confirme ton observation ou lis la position après arrêt.')
 await tool('enregistrer_hauteur',{...profile(),avant:d.avant,apres:d.apres,verification:d.hauteur_declaree});toast('Observation ajoutée au carnet.')}
 async function compare(){
  if(!Object.values(profile()).every(Boolean))return toast('Précise la matière, l’outil et la fixation.')
  const r=await tool('bilan_reglages',profile());if(!root.isConnected)return
  $('#results').innerHTML=r.resultats.length?`<table><thead><tr>${['Vitesse','Force','Cran','Passes','Conformes','Note moyenne'].map(x=>'<th scope="col">'+x+'</th>').join('')}</tr></thead><tbody>${r.resultats.map(x=>`<tr><td>${x.vitesse}</td><td>${x.pression}</td><td>${x.profondeur??'—'}</td><td>${x.passes}</td><td>${x.reussis} / ${x.n}</td><td>${x.qualite} / 5</td></tr>`).join('')}</tbody></table>`:'Aucun essai enregistré avec ce profil exact.'
 }
 $('#compare').onclick=compare
 $('#record').onclick=async e=>{
  if(!Object.values(profile()).every(Boolean)||!d.note||!d.conforme)return toast('Renseigne le profil, la note et la conformité.')
  const b=e.currentTarget;b.disabled=true
  try{await tool('noter_essai',{...profile(),vitesse:d.vitesse,pression:d.pression,passes:d.passes,note:Number(d.note),conforme:d.conforme==='Oui',commentaire:d.commentaire,hauteur_declaree:d.hauteur_declaree,...(d.mode==='decoupe'?{profondeur:d.profondeur}:{})})
   d.note=d.commentaire=d.conforme='';toast('Essai ajouté au carnet du jour.');if(root.isConnected){status();await compare()}
  }finally{b.disabled=false}
 }
}

const stages={idle:'Aucun travail actif',waiting:'Accord local attendu',checking:'Vérification USB',boundary:'Contour à blanc',confirming:'Vérifie le contour',running:'Tracé en cours',paused:'Tracé en pause',stopping:'Arrêt demandé',stopped:'Travail interrompu',complete:'Parcours terminé',error:'Incident machine',stale:'Signal interrompu'}
const op={perimetre:'Périmètre relevé',essai:'Carré témoin de 3 mm',travail:'Dessin complet'}
const duration=s=>s==null?'—':[Math.floor(s/3600),Math.floor(s/60)%60,Math.floor(s)%60].map(x=>String(x).padStart(2,'0')).join(':')
let repaint=()=>{}
function monitor(root){
 root.className='stack'
 actions.innerHTML='<button id="releaseMachine" type="button" class="primary">Libérer la machine (remonter outils 1 &amp; 2 · 0,0 · électrostatique OFF)</button><button id="recent">Historique des travaux</button>'
 $('#releaseMachine').onclick=runReleaseMachine
 $('#recent').onclick=()=>{filter='all';query='';navigate('agenda')}
 root.innerHTML=`<div class="runLayout">
 <section class="sheet" id="runVisual"><div class="spread"><h2 id="visualTitle">Aperçu</h2><small id="cursor"></small></div>
 <div id="sheetPreview"></div><div id="plot" hidden>
 <div class="plotBar" role="toolbar" aria-label="Zoom et suivi du parcours">
 <button type="button" data-zoom="out" aria-label="Zoom arrière">−</button>
 <span id="zoomPct">100 %</span>
 <button type="button" data-zoom="in" aria-label="Zoom avant">+</button>
 <button type="button" data-zoom="reset">Tout voir</button>
 <button type="button" id="followHead" aria-pressed="false">Suivre la tête</button>
 </div>
 <canvas id="path" width="1300" height="1100" aria-label="Progression du dessin"></canvas>
 <small>Gris · prévu　 Noir épais · tracé confirmé　 Croix X/Y · position machine　 Molette / glisser pour zoomer et se déplacer</small></div></section>
 <div class="stack runSide"><section class="monitor" id="runInfo">
 <div class="spread"><small id="liveTime"></small><small id="op"></small></div>
 <h2 id="stage" role="status"></h2><span id="fileName" hidden></span>
 <div class="row"><strong id="percent"></strong><progress id="bar" max="100" aria-label="Progression"></progress></div>
 <div class="stats"><div><small id="unit"></small><b id="count"></b></div><div><small>Temps écoulé</small><b id="elapsed"></b></div><div><small>Reste estimé</small><b id="eta"></b></div><div><small>Retour au zéro</small><b id="parked"></b></div></div>
 <div id="liveSpeed" class="liveSpeed" hidden><div class="spread"><small>Vitesse en direct (au trait suivant)</small><b id="liveSpeedVal">1</b></div><input id="liveSpeedRange" type="range" min="1" max="10" step="1" value="1" aria-label="Vitesse en direct"></div></section>
 <div id="runPlan" class="sheet stack"><div id="chosen"></div><div id="setupChecks"></div>
 <div class="row" id="mountActions"><button id="refreshMount" class="primary">Vérifier le montage</button><button id="recheckMount" type="button">Revérifier</button></div>
 <section id="runEstimate" class="drawingEstimate" aria-label="Estimation du dessin" hidden>
 <div><strong>Temps estimé du dessin</strong><small>Hors préparation et confirmations</small></div><b></b></section>
 <section id="gravSettings" class="gravSettings" aria-label="Réglages de gravure" hidden>
 <div class="gravHead"><strong>Réglages de gravure</strong><small>Modifiables avant démarrage</small></div>
 <div class="gravGrid">
 <label for="gravSpeed"><span>Vitesse</span><b id="gravSpeedVal">1</b><input id="gravSpeed" type="range" min="1" max="10" step="1" value="1"></label>
 <label for="gravForce"><span>Pression</span><b id="gravForceVal">1</b><input id="gravForce" type="range" min="1" max="33" step="1" value="1"></label>
 <label for="gravPasses"><span>Passes</span><b id="gravPassesVal">1</b><input id="gravPasses" type="range" min="1" max="10" step="1" value="1"></label>
 <label for="gravDepth"><span>Profondeur</span><b id="gravDepthVal">Manuelle</b><input id="gravDepth" type="range" min="0" max="10" step="1" value="0"></label>
 </div>
 <small class="gravNote">Profondeur 0 = réglage manuel sur l’outil (sans commande AutoBlade).</small>
 </section>
 <label class="adaptiveOpt" id="adaptiveSpeedBox" hidden><input id="adaptiveSpeed" type="checkbox"><span><b>Vitesse adaptative</b><small>Accélère sur les traits longs/droits, ralentit sur les détails et courbes (désactivé par défaut).</small></span></label>
 <p id="launchBlocked" role="status" class="wrap" hidden></p>
 <button class="launch" data-op="travail" disabled>Démarrer le dessin</button>
 <div class="row"><button data-op="perimetre" disabled>Périmètre à blanc</button><button data-op="essai" disabled>Essai 3 mm sur chute</button></div>
 <small id="consent">Lancement direct depuis l’Atelier (contour à blanc puis tracé). Garde l’arrêt physique à portée.</small>
 <button id="prepare">Retour à la création</button></div>
 <p id="incident" role="status" class="wrap"></p><button id="resumeRun" class="primary" hidden></button><button id="recoverRun" class="primary" hidden>Vérifier après l’interruption</button><button id="pauseRun" type="button" hidden>Mettre en pause (entre deux traits)</button><button class="danger" id="stop">Demander l’arrêt logiciel</button>
 </div></div>`
 $('#prepare').onclick=()=>navigate('creation')
 const setupOk=media.ready
 const plan=state.plan
 const isGravure=plan?.profil==='plexi_scotch'
 const canLaunch=!!(plan&&state.validation?.panneau_disponible&&!isGravure)
 const canGravure=!!(plan&&isGravure&&state.validation?.gravure_disponible)
 const canPerimeter=canLaunch||!!(plan&&isGravure&&state.validation?.perimetre_disponible)
 const ready=canLaunch||!!(plan&&isGravure&&state.validation?.geometrie_ok)
 const estimate=canLaunch?state.validation.drawingDuration:''
 const gs=(state.creation??={})
 gs.gravSpeed??=1;gs.gravForce??=1;gs.gravPasses??=1;gs.gravDepth??=0;gs.adaptiveSpeed??=false
 const adaptiveEl=$('#adaptiveSpeed')
 adaptiveEl.checked=!!gs.adaptiveSpeed
 adaptiveEl.onchange=e=>{gs.adaptiveSpeed=!!e.target.checked;saveWorkspace()}
 const clampInt=(v,min,max,def)=>{const n=Math.round(Number(v));return Number.isFinite(n)?Math.max(min,Math.min(max,n)):def}
 const readGrav=()=>{
  const v=clampInt(gs.gravSpeed,1,10,1)
  const p=clampInt(gs.gravForce,1,33,1)
  const pa=clampInt(gs.gravPasses,1,10,1)
  const d=clampInt(gs.gravDepth,0,10,0)
  return {vitesse:v,pression:p,passes:pa,profondeur:d}
 }
 const estimateGravure=(val,gr)=>{
  const {encre_mm,vide_mm}=val?.mesures?.apres??{}
  const traits=val?.traits??val?.mesures?.apres?.traits
  if(![encre_mm,vide_mm,traits].every(Number.isFinite))return ''
  const seconds=Math.max(1,Math.round((encre_mm/drawMmPerSec(gr.vitesse)+vide_mm/TRAVEL_MM_S+STROKE_OVERHEAD_S*traits)*gr.passes))
  return duration(seconds)
 }
 let currentEstimate=estimate
 const updateEstimate=()=>{
  const el=$('#runEstimate')
  const title=el.querySelector('strong')
  const sub=el.querySelector('small')
  const valEl=el.querySelector('b')
  if(isGravure&&ready){
   const gr=readGrav()
   const d=estimateGravure(state.validation,gr)
   const {encre_mm}=state.validation?.mesures?.apres??{}
   const traits=state.validation?.traits??state.validation?.mesures?.apres?.traits
   const gain=state.validation?.mesures?.gain_vide_pct
   title.textContent='Temps estimé de la gravure'
   if(Number.isFinite(traits)&&Number.isFinite(encre_mm)){
    const totalTraits=traits*gr.passes
    const meters=(encre_mm*gr.passes/1000).toLocaleString('fr-FR',{maximumFractionDigits:2})
    const gainTxt=Number.isFinite(gain)?` · −${Math.round(gain)} % à vide`:''
    sub.textContent=`${totalTraits} traits (${gr.passes} × ${traits}) · ${meters} m gravé${gainTxt}`
   }else{
    sub.textContent='Hors préparation et confirmations'
   }
   currentEstimate=d||''
   valEl.textContent=currentEstimate
   return
  }
  title.textContent='Temps estimé du dessin'
  const traits=state.validation?.traits
  const gain=state.validation?.mesures?.gain_vide_pct
  if(Number.isFinite(traits)){
   const gainTxt=Number.isFinite(gain)?` · −${Math.round(gain)} % à vide`:''
   sub.textContent=`${traits} traits${gainTxt} · Hors préparation`
  }else{
   sub.textContent='Hors préparation et confirmations'
  }
  currentEstimate=estimate||''
  valEl.textContent=currentEstimate
 }
 const updateChosen=()=>{
  const gr=readGrav()
  const depthText=gr.profondeur>0?`Cran ${gr.profondeur}`:'Manuelle'
  $('#chosen').innerHTML=isGravure&&ready?`<b class="wrap">${esc(state.source?.nom||plan.id)}</b><p>Gravure · plexiglas · ${esc(state.validation.traits??'—')} traits · ${state.validation.objets?.length||1} motifs · ${plan.support_largeur_mm} × ${plan.support_hauteur_mm} mm · V${gr.vitesse} · P${gr.pression} · ${gr.passes} passe(s) · Prof. ${depthText}</p>`:ready?`<b class="wrap">${esc(state.source?.nom||plan.id)}</b><p>Vitesse ${state.validation.speed} · ${state.validation.traits} traits · ${state.validation.objets?.length||1} motifs · ${plan.support_largeur_mm} × ${plan.support_hauteur_mm} mm</p>`:'Valide un plan dans Création pour vérifier le montage et lancer le périmètre ou le tracé.'
  updateEstimate()
 }
 const gravInputs={
  gravSpeed:{el:$('#gravSpeed'),val:$('#gravSpeedVal'),fmt:v=>String(v)},
  gravForce:{el:$('#gravForce'),val:$('#gravForceVal'),fmt:v=>String(v)},
  gravPasses:{el:$('#gravPasses'),val:$('#gravPassesVal'),fmt:v=>String(v)},
  gravDepth:{el:$('#gravDepth'),val:$('#gravDepthVal'),fmt:v=>v>0?'Cran '+v:'Manuelle'},
 }
 const syncGravUI=()=>{
  const gr=readGrav()
  gravInputs.gravSpeed.el.value=String(gr.vitesse);gravInputs.gravSpeed.val.textContent=gravInputs.gravSpeed.fmt(gr.vitesse)
  gravInputs.gravForce.el.value=String(gr.pression);gravInputs.gravForce.val.textContent=gravInputs.gravForce.fmt(gr.pression)
  gravInputs.gravPasses.el.value=String(gr.passes);gravInputs.gravPasses.val.textContent=gravInputs.gravPasses.fmt(gr.passes)
  gravInputs.gravDepth.el.value=String(gr.profondeur);gravInputs.gravDepth.val.textContent=gravInputs.gravDepth.fmt(gr.profondeur)
  updateChosen()
 }
 for(const [k,cfg] of Object.entries(gravInputs)){
  cfg.el.oninput=e=>{
   gs[k]=Number(e.target.value)
   cfg.val.textContent=cfg.fmt(gs[k])
   updateChosen()
   saveWorkspace()
  }
 }
 $('#setupChecks').hidden=!ready
 syncGravUI()
 const initialId=live?.id
 if(ready&&state.preview){
   const svg=state.preview.cloneNode(true)
   svg.querySelectorAll('rect:not(.cr-paper):not(.cr-zone),circle,text').forEach(n=>n.remove())
   $('#sheetPreview').append(svg)
 }else $('#sheetPreview').textContent='Sélectionne un dessin et vérifie le plan dans Création.'
 let busy=false,trace=null,seen='',lastCount=-1,lastFrame='',submitted=false,autoChecked=false,etaTracker=null,lastLiveData=null,lastReleasedId=''
 const cam={zoom:1,panX:0,panY:0,targetPanX:0,targetPanY:0,follow:false}
 const anim={cur:null,target:null,lastT:0,raf:0,pathIdx:-1,ptIdx:-1,targetPtIdx:-1}
 const cv=$('#path'),g=cv.getContext('2d')
 const clampPan=()=>{
  const maxX=cv.width*(cam.zoom-1)/2+160
  const maxY=cv.height*(cam.zoom-1)/2+160
  cam.panX=Math.max(-maxX,Math.min(maxX,cam.panX))
  cam.panY=Math.max(-maxY,Math.min(maxY,cam.panY))
  cam.targetPanX=Math.max(-maxX,Math.min(maxX,cam.targetPanX))
  cam.targetPanY=Math.max(-maxY,Math.min(maxY,cam.targetPanY))
 }
 const syncZoomUI=()=>{
  $('#zoomPct').textContent=Math.round(cam.zoom*100)+' %'
  $('#followHead').setAttribute('aria-pressed',String(cam.follow))
 }
 const startAnim=()=>{
  if(anim.raf||!trace||!root.isConnected)return
  anim.lastT=performance.now()
  anim.raf=requestAnimationFrame(renderFrame)
 }
 const renderFrame=now=>{
  anim.raf=0
  if(!root.isConnected||!trace||!lastLiveData)return
  const dt=Math.min(0.08,Math.max(0.001,(now-anim.lastT)/1000||0.016))
  anim.lastT=now
  let moving=false
  if(anim.target){
   if(!anim.cur||anim.cur.length!==3){
    anim.cur=anim.target.slice()
    anim.ptIdx=anim.targetPtIdx
   }else{
    const sameStroke=anim.pathIdx===(lastLiveData.completed||0)&&anim.target[2]===11&&anim.cur[2]===11&&anim.targetPtIdx>=0&&anim.ptIdx>=0
    if(sameStroke){
     const dIdx=anim.targetPtIdx-anim.ptIdx
     if(Math.abs(dIdx)>0.02){
      anim.ptIdx+=dIdx*(1-Math.exp(-10*dt))
      const path=trace.paths[anim.pathIdx]
      if(path?.length){
       const w=Math.max(0,Math.min(path.length-1,Math.floor(anim.ptIdx)))
       const f=Math.max(0,Math.min(1,anim.ptIdx-w))
       const a=path[w],b=path[Math.min(path.length-1,w+1)]
       anim.cur=[a[0]+(b[0]-a[0])*f,a[1]+(b[1]-a[1])*f,11]
      }
      moving=true
     }else{
      anim.ptIdx=anim.targetPtIdx
      anim.cur=anim.target.slice()
     }
    }else{
     const dx=anim.target[0]-anim.cur[0],dy=anim.target[1]-anim.cur[1]
     if(Math.hypot(dx,dy)>0.8){
      const k=1-Math.exp(-12*dt)
      anim.cur=[anim.cur[0]+dx*k,anim.cur[1]+dy*k,anim.target[2]]
      moving=true
     }else{
      anim.cur=anim.target.slice()
     }
     anim.ptIdx=anim.targetPtIdx
    }
   }
  }
  const [bx,by,br,bb]=trace.box
  const k0=Math.min((cv.width-112)/Math.max(1,br-bx),(cv.height-112)/Math.max(1,bb-by))
  const X0=u=>cv.width/2+(u-(bx+br)/2)*k0
  const Y0=v=>cv.height/2+(v-(by+bb)/2)*k0
  if(cam.follow&&anim.cur){
   cam.targetPanX=-(X0(anim.cur[0])-cv.width/2)*cam.zoom
   cam.targetPanY=-(Y0(anim.cur[1])-cv.height/2)*cam.zoom
  }
  clampPan()
  const pdx=cam.targetPanX-cam.panX,pdy=cam.targetPanY-cam.panY
  if(Math.hypot(pdx,pdy)>0.5){
   const kp=1-Math.exp(-7*dt)
   cam.panX+=pdx*kp;cam.panY+=pdy*kp
   moving=true
  }else{
   cam.panX=cam.targetPanX;cam.panY=cam.targetPanY
  }
  clampPan()
  const info=drawLivePath(g,trace,lastLiveData,cv.width,cv.height,{view:cam,pos:anim.cur,partialIndex:anim.ptIdx})
  $('#cursor').textContent=lastLiveData.parked?'Origine (0,0)':info.pos?'X '+(info.pos[0]/20).toFixed(1)+' · Y '+(info.pos[1]/20).toFixed(1)+' mm · '+(info.penDown?'Pointe posée':'Pointe relevée'):''
  if(moving)anim.raf=requestAnimationFrame(renderFrame)
 }
 const setZoom=(nextZoom,cx=cv.width/2,cy=cv.height/2)=>{
  const z=Math.max(1,Math.min(12,nextZoom))
  const ratio=z/cam.zoom
  cam.panX=(cx-cv.width/2)-(cx-cv.width/2-cam.panX)*ratio
  cam.panY=(cy-cv.height/2)-(cy-cv.height/2-cam.panY)*ratio
  cam.zoom=z
  if(z===1&&!cam.follow){cam.panX=0;cam.panY=0}
  cam.targetPanX=cam.panX;cam.targetPanY=cam.panY
  clampPan();syncZoomUI();startAnim()
 }
 const cvPoint=e=>{
  const rect=cv.getBoundingClientRect()
  const s=Math.min(rect.width/cv.width,rect.height/cv.height)||1
  const ox=(rect.width-cv.width*s)/2,oy=(rect.height-cv.height*s)/2
  return [(e.clientX-rect.left-ox)/s,(e.clientY-rect.top-oy)/s,s]
 }
 root.querySelectorAll('[data-zoom]').forEach(b=>b.onclick=()=>{
  const act=b.dataset.zoom
  if(act==='in')setZoom(cam.zoom*1.4)
  else if(act==='out')setZoom(cam.zoom/1.4)
  else{cam.zoom=1;cam.panX=cam.panY=cam.targetPanX=cam.targetPanY=0;cam.follow=false;syncZoomUI();startAnim()}
 })
 $('#followHead').onclick=()=>{
  cam.follow=!cam.follow
  if(cam.follow&&cam.zoom<2)cam.zoom=3.5
  syncZoomUI();startAnim()
 }
 cv.ondblclick=()=>{cam.zoom=1;cam.panX=cam.panY=cam.targetPanX=cam.targetPanY=0;cam.follow=false;syncZoomUI();startAnim()}
 cv.addEventListener('wheel',e=>{
  if(!trace)return
  e.preventDefault()
  const [cx,cy]=cvPoint(e)
  setZoom(cam.zoom*(e.deltaY<0?1.25:0.8),cx,cy)
 },{passive:false})
 let panDrag=null
 cv.onpointerdown=e=>{
  if(!trace||e.button!==0)return
  const [cx,cy,s]=cvPoint(e)
  panDrag={id:e.pointerId,cx,cy,s,panX:cam.panX,panY:cam.panY}
  cv.setPointerCapture(e.pointerId)
  cv.classList.add('dragging')
 }
 cv.onpointermove=e=>{
  if(!panDrag||panDrag.id!==e.pointerId)return
  const [cx,cy]=cvPoint(e)
  cam.follow=false
  cam.panX=cam.targetPanX=panDrag.panX+(cx-panDrag.cx)
  cam.panY=cam.targetPanY=panDrag.panY+(cy-panDrag.cy)
  clampPan();syncZoomUI();startAnim()
 }
 cv.onlostpointercapture=cv.onpointercancel=cv.onpointerup=e=>{
  if(panDrag?.id===e.pointerId){panDrag=null;cv.classList.remove('dragging')}
 }
 let speedDragging=false
 const liveSpeedRange=$('#liveSpeedRange'),liveSpeedVal=$('#liveSpeedVal')
 liveSpeedRange.onpointerdown=()=>{speedDragging=true}
 liveSpeedRange.onpointerup=liveSpeedRange.onpointercancel=()=>{speedDragging=false}
 liveSpeedRange.oninput=e=>{liveSpeedVal.textContent=e.target.value}
 liveSpeedRange.onchange=async e=>{
  speedDragging=false
  const v=Number(e.target.value)
  try{
   await tool('changer_vitesse',{vitesse:v})
   toast('Vitesse '+v+' demandée pour le prochain trait.')
  }catch(err){
   toast(err.message||'Changement de vitesse indisponible sur le travail en cours.')
  }
 }
 const canPoll=()=>root.isConnected&&canPollMedia()&&!busy&&!submitted
 async function plot(d){
  if(!d.id||!root.isConnected)return
  if(d.id!==seen){
   const id=seen=d.id;trace=null;etaTracker=null;lastCount=-1;lastFrame='';$('#plot').hidden=true
   cam.zoom=1;cam.panX=cam.panY=cam.targetPanX=cam.targetPanY=0;cam.follow=false;syncZoomUI()
   anim.cur=anim.target=null;anim.pathIdx=-1;anim.ptIdx=anim.targetPtIdx=-1
   try{const r=await fetch('/api/trace?id='+encodeURIComponent(id))
    const next=await r.json();if(!root.isConnected||id!==seen)return
    if(!next){seen='';return}
    trace=next
    etaTracker=createEtaTracker(trace,d.vitesse||1)
   }catch{seen='';return}
  }
  const frame=[d.id,d.completed,d.position_pas,d.status,d.parked].join(':')
  if(!trace||lastFrame===frame)return
  lastFrame=frame
  lastCount=d.completed
  lastLiveData=d
  $('#plot').hidden=false
  const target=d.position_pas||(d.parked?[0,0,10]:trace.paths[Math.max(0,(d.completed||0)-1)]?.at(-1))
  let tIdx=-1
  if(target?.[2]===11&&trace.paths[d.completed||0]?.length>1){
   tIdx=trace.paths[d.completed||0].findIndex(([u,v],i)=>i>0&&u===target[0]&&v===target[1])
  }
  if(anim.pathIdx!==(d.completed||0)){
   anim.pathIdx=d.completed||0
   anim.ptIdx=tIdx>=0?0:-1
  }
  anim.targetPtIdx=tIdx
  anim.target=target?target.slice():null
  startAnim()
 }
 function paint(){
  if(!root.isConnected)return
  const d=live||{}, status=connected&&!d.stale?d.status:'stale', total=d.total||0, pct=total?Math.min(100,(d.completed||0)*100/total):0
  const active=!['idle','complete','stopped','error','stale'].includes(status)
  if(submitted&&d.id!==initialId&&!active&&!d.motionPending)submitted=false
  const show=(!!d.id&&status!=='idle'&&(active||d.stale||(submitted&&d.id!==initialId)||!ready))||(d.stale&&!d.id)
  $('#runInfo').hidden=!show
  $('#runPlan').hidden=active||submitted
  if(submitted&&!active&&d.id!==initialId){
    $('#runPlan').hidden=false
    $('#chosen').textContent='Parcours terminé ou interrompu. Revérifie le plan avant un nouveau départ.'
    $('#setupChecks').hidden=true
  }
  if(status==='complete'&&d.released===true&&d.id&&d.id!==lastReleasedId){
    lastReleasedId=d.id
    media.reset({newMount:false})
    submitted=false
  }
  $('#stop').hidden=!active
  $('#resumeRun').hidden=!(connected&&!!d.resumable&&!active)
  $('#resumeRun').textContent=`Reprendre au trait ${(d.completed||0)+1} / ${d.total||0}`
  $('#resumeRun').disabled=busy||!!d.motionPending
  syncReleaseButtons()
  $('#recoverRun').hidden=!(connected&&d.stale&&d.id)
  $('#recoverRun').disabled=busy||!!d.motionPending
  $('#incident').hidden=!show&&connected
  const showPlot=show&&(active||!!d.resumable)
  $('#sheetPreview').hidden=showPlot
  $('#visualTitle').textContent=showPlot?(active?'Parcours en direct':'Dernier parcours (interrompu)'):'Planche'
  if(showPlot)plot(d)
  else{lastFrame='';$('#plot').hidden=true}
  $('#runEstimate').hidden=!currentEstimate||!(canLaunch||isGravure&&ready)||submitted
  const checking=!!media.checking?.()
  const showMountActions=ready&&!(submitted&&status!=='stale')
  $('#mountActions').hidden=!showMountActions
  $('#refreshMount').hidden=!showMountActions||!!setupOk()
  $('#refreshMount').disabled=busy||checking
  $('#refreshMount').textContent=checking?(isGravure?'Mesure en cours…':'Vérification…'):(isGravure?'Vérifier le montage (mesure hauteur)':'Vérifier le montage')
  $('#recheckMount').hidden=!showMountActions
  $('#recheckMount').disabled=busy||checking
  $('#recheckMount').textContent=checking?(isGravure?'Mesure en cours…':'Vérification…'):(isGravure?'Revérifier (nouvelle mesure)':'Revérifier')
  $('#gravSettings').hidden=!(isGravure&&ready&&!(submitted&&status!=='stale'))
  $('#adaptiveSpeedBox').hidden=!(ready&&!(submitted&&status!=='stale'))
  for(const n of root.querySelectorAll('[data-op],#consent')){
   if(n.dataset?.op==='perimetre')n.hidden=!canPerimeter||submitted&&status!=='stale'
   else if(n.dataset?.op==='travail'||n.dataset?.op==='essai')n.hidden=!(canLaunch||canGravure||isGravure&&ready)||submitted&&status!=='stale'
   else n.hidden=!(canLaunch||canGravure)||submitted&&status!=='stale'
  }
  $('.launch').textContent=isGravure?'Démarrer la gravure':'Démarrer le dessin'
  $('#stage').textContent=stages[status]||'En attente'
  $('#liveTime').textContent=connected?'Flux local connecté'+(d.updated_local?' · dernier signal du panneau '+new Date(d.updated_local).toLocaleString('fr-FR'):''):'Flux local indisponible'
  const opBase=d.profil==='plexi_scotch'&&d.operation==='travail'?'Gravure':(op[d.operation]||'')
  const opParams=d.profil==='plexi_scotch'&&d.operation==='travail'
   ?` · V${d.vitesse||1} · P${d.pression||1} · ${d.passes||1}p`+(d.profondeur>0?` · Prof.${d.profondeur}`:'')
   :(d.vitesse?' · Vitesse '+d.vitesse:'')
  $('#op').textContent=opBase+opParams
  $('#fileName').textContent=(d.source||'').split(/[\\/]/).pop()
  $('#percent').textContent=total?pct.toLocaleString('fr-FR',{maximumFractionDigits:1})+' %':'—'
  $('#bar').value=pct;$('#count').textContent=total?(d.completed??0)+' / '+total:'—'
  $('#unit').textContent=d.operation==='perimetre'?'Étapes confirmées':'Traits confirmés'
  const showSpeed=connected&&active&&d.operation==='travail'
  $('#liveSpeed').hidden=!showSpeed
  if(showSpeed&&!speedDragging){const sp=String(d.vitesse||1);liveSpeedRange.value=sp;liveSpeedVal.textContent=sp}
  const smartEta=etaTracker&&d.operation==='travail'?etaTracker.update(d.completed,d.elapsed_s,status,d.vitesse).eta_s:null
  $('#elapsed').textContent=duration(d.elapsed_s);$('#eta').textContent=status==='stale'?'—':duration(smartEta??d.eta_s)
  $('#parked').textContent=d.parked===true?'Confirmé':'Non confirmé'
  $('#incident').textContent=d.reason||(status==='waiting'?'Fenêtre « Dot • Curio 2 » ouverte sur le bureau : coche les confirmations dans cette fenêtre pour démarrer.':status==='confirming'?'Contour terminé : confirme le départ du tracé dans la fenêtre « Dot • Curio 2 ».':['stale','error','stopped'].includes(status)?'Position à contrôler avant tout nouvel essai. Aucune reprise automatique.':'')
  const blocked=submitted?'Départ déjà envoyé.'
    :!connected?'Flux local déconnecté. Attends la reconnexion ou recharge la fenêtre.'
    :d.stale?'Départ bloqué : un suivi précédent a été interrompu. Contrôle la machine puis clique sur « Vérifier après l’interruption ».'
    :!['idle','complete','stopped','error'].includes(status)?'Un travail est déjà en cours.'
    :!setupOk()?(isGravure?'Calibrage de hauteur requis : clique sur « Mesurer la hauteur » ci-dessus avant de lancer le périmètre à blanc.':(media.reason()||'Vérifie le montage.'))
    :isGravure&&!canGravure?'Revalide le plan dans Création avec la Curio connectée en USB.'
    :''
  const lb=$('#launchBlocked')
  lb.hidden=!ready||active||submitted||!blocked
  lb.textContent=blocked
  root.querySelectorAll('[data-op]').forEach(b=>{
   const isPerim=b.dataset.op==='perimetre'
   b.disabled=isPerim
    ?submitted||busy||!connected||!canPerimeter||!setupOk()||!['idle','complete','stopped','error'].includes(status)
    :submitted||busy||!connected||!setupOk()||!(isGravure?canGravure:canLaunch)||!['idle','complete','stopped','error'].includes(status)
  })
  const canPause=connected&&active&&d.operation!=='perimetre'&&status!=='stopping'
  $('#pauseRun').hidden=!canPause
  $('#pauseRun').disabled=busy||!canPause
  const isPaused=status==='paused'
  $('#pauseRun').textContent=isPaused?(d.profil==='plexi_scotch'?'Reprendre la gravure':'Reprendre le tracé'):'Mettre en pause (entre deux traits)'
  $('#pauseRun').classList.toggle('primary',isPaused)
  $('#stop').disabled=['idle','complete','stopped','error'].includes(status)
  if(!canPoll())autoChecked=false
  else if(ready&&!media.ready()&&!autoChecked){autoChecked=true;queueMicrotask(()=>{if(root.isConnected&&canPoll()&&!media.ready())media.prepare()})}
 }
 if(ready)media.bind($('#setupChecks'),state.creation,paint,{canPoll})
 repaint=paint;paint()
 $('#resumeRun').onclick=async()=>{
  const d=live||{}
  if(busy||!connected||!d.resumable||!d.id||d.motionPending)return
  if(!confirm(`Reprendre le dessin au trait ${(d.completed||0)+1} / ${d.total} ?\n\nVérifie que la feuille n’a pas bougé et que la Curio n’a pas été éteinte. La pointe sera d’abord relevée sur place avant tout déplacement.`))return
  busy=true;media.stopWaiting();paint()
  try{
   await tool('reprendre_en_cours',{id:d.id,depuis_trait:d.completed||0})
   submitted=true;toast('Reprise du dessin lancée.')
  }catch(err){toast(err.message)}
  finally{busy=false;paint()}
 }
 $('#recoverRun').onclick=async()=>{
  if(busy||!connected||!live?.stale||!live.id||live.motionPending)return
  if(!confirm('Vérifie sur la Curio que le chariot est immobile, au zéro, et que la pointe est relevée. Confirmer ce contrôle pour clôturer le suivi ?'))return
  busy=true;paint()
  try{
   await tool('clore_suivi_interrompu',{id:live.id,controle_physique:true})
   submitted=false;state.plan=null;state.validation=null;media.reset({newMount:false})
   navigate('creation')
   toast('Suivi clôturé. Vérifie le plan et le montage avant un nouveau départ.')
  }catch(err){toast(err.message)}
  finally{busy=false;paint()}
 }
 $('#pauseRun').onclick=async()=>{
  if(busy||!connected)return
  const isPaused=live?.status==='paused'
  try{
   await tool(isPaused?'reprendre_pause':'mettre_en_pause')
   toast(isPaused?'Reprise demandée.':'Pause demandée (outil relevé entre deux traits).')
  }catch(err){toast(err.message)}
 }
 $('#stop').onclick=async()=>{
  try{
   await tool('annuler',{evenement:crypto.randomUUID()})
   media.reset({newMount:false});submitted=false;state.plan=null;state.validation=null
   navigate('creation');toast('Arrêt demandé. Vérifie la machine avant un nouveau départ.')
  }catch(err){toast(err.message)}
 }
 for(const b of root.querySelectorAll('[data-op]'))b.onclick=async()=>{
  const action=b.dataset.op
  if(action==='perimetre'&&isGravure){
   if(!canPerimeter||!connected||busy||!setupOk())return
   busy=true;media.stopWaiting();paint()
   try{
    const fresh=await tool('valider_travail',plan)
    if(!root.isConnected||state.plan!==plan||!fresh.perimetre_disponible||!fresh.empreinte_plan||fresh.empreinte_plan!==state.validation.empreinte_plan||!connected||!['idle','complete','stopped','error'].includes(live.status))throw Error('État ou plan modifié. Revalide dans Création.')
    await tool('executer_perimetre',{profil:'plexi_scotch',vitesse:1,pression:1,passes:1,profondeur:0,direct:true})
    submitted=true;toast('Périmètre à blanc gravure lancé.')
   }catch(err){toast(err.message||'Erreur lors du lancement du périmètre.')}
   finally{busy=false;paint()}
   return
  }
  if(isGravure){
   if(busy)return
   if(!connected){toast('Flux local déconnecté. Attends la reconnexion.');return}
   if(!setupOk()){toast('Calibrage de hauteur requis avant de lancer la gravure.');return}
   if(!canGravure){toast('Revalide le plan dans Création avec la Curio connectée en USB.');return}
   const gr=readGrav()
   if(action==='essai'){
    const depthLabel=gr.profondeur>0?`Cran ${gr.profondeur} (AutoBlade)`:'Manuelle (réglage sur l’outil)'
    if(!confirm(`Lancer l’essai gravure (carré 3 mm sur chute) ?\n\n• Vitesse : ${gr.vitesse}\n• Pression : ${gr.pression}\n• Passes : ${gr.passes}\n• Profondeur : ${depthLabel}`))return
   }
   busy=true;media.stopWaiting();paint()
   try{
    const fresh=await tool('valider_travail',plan)
    if(!root.isConnected||!setupOk()||state.plan!==plan||!fresh.gravure_disponible||!fresh.empreinte_plan||fresh.empreinte_plan!==state.validation.empreinte_plan||!connected||!['idle','complete','stopped','error'].includes(live.status))throw Error('État ou plan modifié. Revalide dans Création.')
    await tool('executer_'+action,{profil:'plexi_scotch',vitesse:gr.vitesse,pression:gr.pression,passes:gr.passes,profondeur:gr.profondeur,vitesse_adaptative:!!gs.adaptiveSpeed,direct:true})
    submitted=true;autoChecked=false;media.reset({newMount:false})
    toast(action==='essai'?'Essai gravure 3 mm lancé en direct.':'Gravure lancée en direct.')
   }catch(err){toast(err.message||'Erreur lors du lancement de la gravure.')}
   finally{busy=false;paint()}
   return
  }
  if(!canLaunch||busy||!setupOk())return
  if(action!=='essai'&&media.restored()&&!confirm('La feuille est-elle restée fixée au même endroit depuis la dernière mesure ? Sinon, choisis Nouveau montage.'))return
  if(action==='essai'&&!confirm('Chute du même format installée et mesurée ?'))return
  busy=true;media.stopWaiting();paint()
  try{
   const wasRestored=media.restored(),wasRaw=media.raw?.()??''
   if(!await media.check()||(media.restored()&&!wasRestored)||(media.raw?.()??'')!==wasRaw||!setupOk())throw Error(media.reason()||'Vérifie le montage.')
   const fresh=await tool('valider_travail',plan)
   if(!root.isConnected||!setupOk()||state.plan!==plan||fresh.points_isoles!==state.validation.points_isoles||!fresh.vitesses_feutre?.includes(state.validation.speed)||!fresh.panneau_disponible||!fresh.empreinte_plan||fresh.empreinte_plan!==state.validation.empreinte_plan||fresh.traits!==state.validation.traits||String(fresh.bornes_mm)!==String(state.validation.bornes_mm)||!state.plan||!connected||!['idle','complete','stopped','error'].includes(live.status))throw Error('État ou plan modifié. Revalide dans Création.')
   await tool('executer_'+action,{profil:'papier_feutre',vitesse:state.validation.speed,pression:1,passes:1,vitesse_adaptative:!!gs.adaptiveSpeed,direct:true})
   submitted=true;autoChecked=false;media.reset({newMount:false});toast(action==='perimetre'?'Contour à blanc lancé.':'Dessin lancé en direct.')
  }catch(err){toast(err.message||'Erreur lors du lancement.')}
  finally{busy=false;paint()}
 }
 const runMountCheck=async()=>{
  if(busy||media.checking?.())return
  // Vrai check : relecture USB + nouvelle mesure de hauteur (gravure : toujours ; A4 : si logements vides).
  const r=await media.measure()
  if(!root.isConnected)return
  const head=r.measured?'Hauteur mesurée':'Check effectué'
  toast(media.ready()?head+' · montage prêt.':head+' · '+(media.reason()||'vérifie le montage.'))
 }
 $('#refreshMount').onclick=runMountCheck
 $('#recheckMount').onclick=runMountCheck
 return ()=>{if(anim.raf)cancelAnimationFrame(anim.raf);anim.raf=0}
}
// L'ancien service termine naturellement sa session 45 s après la fermeture du flux.
const updating=!$('meta[name="atelier-lock"]')
if(updating){
 const notice=document.createElement('p')
 notice.setAttribute('role','status')
 notice.textContent='Mise à jour du pilote en cours (environ une minute). Garde cette fenêtre ouverte. Le brouillon sera restauré.'
 $('#head').after(notice)
 for(const region of [view,actions,$('nav'),$('#legacy')])region.inert=true
 const start=Date.now()
 const poll=setInterval(async()=>{
  if(Date.now()-start<58000)return
  try{
   const response=await fetch('/',{cache:'no-store'})
   if((await response.text()).includes('name="atelier-lock"')){
    clearInterval(poll)
    if(saveWorkspace())location.reload()
    return
   }
  }catch{}
  if(Date.now()-start>90000){
   clearInterval(poll)
   notice.textContent='Mise à jour en attente. Garde cette fenêtre ouverte et relance le raccourci Atelier Curio 2.'
  }
 },2000)
}
const stream=updating?{}:new EventSource('/api/live')
let releasing=false
function syncReleaseButtons(){
 const d=live||{},status=connected&&!d.stale?d.status:'stale'
 const active=!['idle','complete','stopped','error','stale'].includes(status)
 const canRelease=connected&&!active&&['idle','complete','stopped','error','stale'].includes(status)
 const isGravure=state.plan?.profil==='plexi_scotch'||state.creation?.type==='gravure'
 const disabled=!canRelease||releasing||updating||!!d.motionPending
 const reason=!connected?'Flux local déconnecté.':'Remonte les outils 1 et 2, ramène en (0,0) et coupe l’électrostatique.'
 const rail=$('#railRelease')
 if(rail){
  rail.hidden=active
  rail.disabled=disabled
  rail.textContent=releasing?'Libération…':'Libérer · outils 1 & 2'
  rail.title=reason
 }
 const btn=$('#releaseMachine')
 if(btn){
  const baseReleaseLabel=isGravure?'Libérer la machine (remonter outils 1 & 2 · 0,0 · mode libre)':'Libérer la machine (remonter outils 1 & 2 · 0,0 · électrostatique OFF)'
  btn.hidden=active
  btn.disabled=disabled
  btn.textContent=releasing?'Libération en cours…':baseReleaseLabel
  btn.title=reason
 }
}
async function runReleaseMachine(){
 if(releasing||!connected||live?.motionPending)return
 const isGravure=state.plan?.profil==='plexi_scotch'||state.creation?.type==='gravure'
 releasing=true;media.stopWaiting();syncReleaseButtons();repaint()
 try{
  await tool('liberer_machine')
  media.reset({newMount:false})
  toast(isGravure?'Outils 1 et 2 remontés en (0, 0) — mode libre.':'Outils 1 et 2 remontés en (0, 0), électrostatique désactivée — mode libre.')
 }catch(err){toast(err.message)}
 finally{releasing=false;syncReleaseButtons();repaint()}
}
$('#railRelease').onclick=runReleaseMachine
syncReleaseButtons()
stream.onmessage=e=>{live=JSON.parse(e.data);connected=true;lastLive=Date.now();syncReleaseButtons();repaint()}
stream.onerror=()=>{media.disconnect();connected=false;syncReleaseButtons();repaint()}
setInterval(()=>{if(connected&&Date.now()-lastLive>9000){connected=false;repaint()}},2000)
async function device(){
 try{
  const x=await tool('diagnostic_machine')
  if(!x.windows.usb_present){usbPresent=false;media.disconnect();$('#device').innerHTML='<span class="dot"></span>USB non détecté';repaint()}
  else{const wasDown=usbPresent===false;usbPresent=true;$('#device').innerHTML='<span class="dot on"></span>USB détecté';if(wasDown)repaint()}
 }catch{usbPresent=false;media.disconnect();$('#device').textContent='Atelier hors ligne';repaint()}
}
if(!updating){device();setInterval(device,30000)}

// Brouillon propre à cette fenêtre. Aucun plan validé ni accord machine.
const draftKey='atelier-curio:v1'
let pendingSave, lastSave, warned=false
function saveWorkspace(){
 if(!hydrated||!current)return false
 try{
  const {creation,source,letterNames,opened}=state
  const {avant,apres,hauteur_declaree,...settings}=draft
  const form=document.querySelector('dialog[open] form')
  const fields=form && Object.fromEntries(new FormData(form))
  const payload={page:current,creation,source,letterNames,opened,
    day,filter,query,includeImports,settings,fields,scroll:window.scrollY,
    details:[...view.querySelectorAll('details')].map(d=>d.open),
    witness:['cw','ch','cx','cy'].map(id=>$('#'+id)?.value)}
  const core=JSON.stringify(payload)
  const changed=core!==lastSave
  if(changed||!sessionStorage.getItem(draftKey)){
   const data=JSON.stringify({...payload,savedAt:Date.now()})
   sessionStorage.setItem(draftKey,data)
   try{localStorage.setItem(draftKey,data)}catch{}
   if(changed){
    lastSave=core
    lastDraftSync=fetch('/api/draft',{method:'POST',headers:{'Content-Type':'application/json','X-CSRF-Token':token},body:data,keepalive:true}).catch(()=>{})
   }
  }
  return true
 }catch{
  if(!warned)toast('Sauvegarde locale indisponible. Exporte ta planche avant de rafraîchir.')
  warned=true
  return false
 }
}
async function resumeWorkspace(){
 const parseDraft=raw=>{
  try{
   const v=typeof raw==='string'?JSON.parse(raw):raw
   return v&&typeof v==='object'&&Object.hasOwn(pages,v.page)?v:null
  }catch{return null}
 }
 const serverDraft=await fetch('/api/draft',{cache:'no-store'}).then(r=>r.ok?r.json():null).catch(()=>null)
 const candidates=[
  parseDraft(sessionStorage.getItem(draftKey)),
  parseDraft((()=>{try{return localStorage.getItem(draftKey)}catch{return null}})()),
  parseDraft(serverDraft),
 ].filter(Boolean)
 candidates.sort((a,b)=>(Number(b.savedAt)||0)-(Number(a.savedAt)||0))
 const saved=candidates[0]||null
 if(saved){
  const {creation,source,letterNames,opened,settings}=saved
  Object.assign(state,{creation,source,letterNames,opened})
  day=saved.day;filter=saved.filter;query=saved.query;includeImports=saved.includeImports
  for(const key of Object.keys(draft)){
   if(typeof settings?.[key]===typeof draft[key] && !['avant','apres','hauteur_declaree'].includes(key))draft[key]=settings[key]
  }
  history.scrollRestoration='manual'
  let targetPage=saved.page
  if(targetPage==='suivi'){
   const st=await tool('surveiller_travail').catch(()=>null)
   if(!st||(['idle','complete','stopped','error'].includes(st.status)&&!st.resumable))targetPage='creation'
  }
  await navigate(targetPage)
  if(current!==targetPage)return
  view.querySelectorAll('details').forEach((d,i)=>d.open=!!saved.details?.[i])
  if(current==='essais') ['cw','ch','cx','cy'].forEach((id,i)=>{
   if(saved.witness?.[i]!=null)$('#'+id).value=saved.witness[i]
  })
  if(saved.fields){
   if(current==='agenda')$('#newNote').click()
   if(current==='creation')$('[data-action="letter"]').click()
   const form=document.querySelector('dialog[open] form')
   if(form)for(const field of form.elements){
    if(field.type==='checkbox')field.checked=Object.hasOwn(saved.fields,field.name)
    else if(field.name && Object.hasOwn(saved.fields,field.name))field.value=saved.fields[field.name]
   }
  }
  window.scrollTo(0,saved.scroll||0)
  toast('Brouillon restauré.')
 }else await navigate('agenda')
}
function queueSave(){
 clearTimeout(pendingSave)
 pendingSave=setTimeout(saveWorkspace,180)
}
function enableUpdates(){
 const loaded=$('meta[name="ui-version"]')?.content
 if(!loaded||updating)return
 let candidate,stableSince,lastAction=Date.now()
 const pointers=new Set()
 const touch=()=>lastAction=Date.now()
 for(const name of ['keydown','input','change','click','compositionend','scroll'])document.addEventListener(name,touch,true)
 window.addEventListener('pointerdown',e=>{pointers.add(e.pointerId);touch()},true)
 for(const name of ['pointerup','pointercancel'])window.addEventListener(name,e=>{pointers.delete(e.pointerId);touch()},true)
 window.addEventListener('blur',()=>pointers.clear())
 stream.addEventListener('version',event=>{
  const now=Date.now()
  if(candidate!==event.data){candidate=event.data;stableSince=now;return}
  if(reloading||loaded===candidate||now-stableSince<800||now-lastAction<1200)return
  if(pointers.size||requests||!connected)return
  if($('[data-guiding=true]'))return
  if($('dialog[open], [aria-busy="true"]')||document.activeElement?.matches('input:not([type=range]):not([type=checkbox]),textarea,[contenteditable=true]'))return
  reloadIfIdle()
 })
}
resumeWorkspace().finally(()=>{
 hydrated=true
 if(current)queueSave()
 enableUpdates()
 for(const event of ['input','change','click','pointerup','pointercancel','toggle','close','scroll'])
  document.addEventListener(event,queueSave,true)
 window.addEventListener('pagehide',saveWorkspace)
 document.addEventListener('visibilitychange',()=>{if(document.hidden)saveWorkspace()})
})

