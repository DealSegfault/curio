const $=s=>document.querySelector(s), view=$('#view'), actions=$('#actions')
const esc=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))
const token=$('meta[name=csrf-token]').content
let requests=0
async function post(path,data={}){
 requests++
 try{return await sendRequest(path,data)}finally{requests--}
}
async function sendRequest(path,data={}){
 const r=await fetch('/api/'+path,{method:'POST',headers:{'Content-Type':'application/json','X-CSRF-Token':token},body:JSON.stringify(data)})
 if(r.status===403) throw Error('Accès refusé. Recharge la fenêtre de l’atelier.')
 const res=await r.json();if(!res.ok)throw Error(res.error||'Erreur locale');return res.result
}
const tool=(name,args={})=>post('tool',{name,arguments:args})
let timer
function toast(text){const node=$('#toast');node.textContent=text;node.hidden=false;clearTimeout(timer);timer=setTimeout(()=>node.hidden=true,5500)}
window.addEventListener('unhandledrejection',e=>toast(e.reason?.message||'Connexion locale perdue'))
const state={},ctx={tool,cut:args=>post("cut-preview",args),traces:args=>post("traces",args),toast,navigate,state,importFiles:()=>post('import'),preview:id=>'/api/preview?id='+encodeURIComponent(id)}
const pages={
 agenda:['Agenda','Carnet de bord','M4 5h16v16H4z M4 10h16 M8 3v4 M16 3v4 M8 14h2 M14 14h2 M8 17h2'],
 creation:['Création','Création','M3 21l5-1 13-13-4-4L4 16z M14 6l4 4 M4 16l4 4'],
 essais:['Réglages','Réglages et essais','M3 6h5 M12 6h9 M3 12h11 M18 12h3 M3 18h3 M10 18h11 M8 4h4v4H8z M14 10h4v4h-4z M6 16h4v4H6z'],
 suivi:['Suivi en direct','Suivi en direct','M2 12h5l3-8 4 16 3-8h5']
}
$('nav').innerHTML=Object.entries(pages).map(([k,[label,,path]])=>'<button data-page="'+k+'"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="'+path+'"/></svg>'+label+'</button>').join('')
for(const b of document.querySelectorAll('nav button'))b.onclick=()=>navigate(b.dataset.page)
let current,cleanup,live,connected=false,lastLive=0
async function navigate(k){
 if(!pages[k])return
 cleanup?.();cleanup=null;current=k
 for(const b of document.querySelectorAll('nav button')){if(b.dataset.page===k)b.setAttribute('aria-current','page');else b.removeAttribute('aria-current')}
 $('h1').textContent=pages[k][1];$('#kicker').textContent='Atelier Curio 2   /   '+new Date().toLocaleDateString('fr-FR',{weekday:'long',day:'numeric',month:'long'})
 actions.replaceChildren();let root=document.createElement('div');view.replaceChildren(root);window.scrollTo(0,0)
 if(k==='agenda')await agenda(root)
 if(k==='essais')settings(root)
 if(k==='suivi')monitor(root)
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
  $('#list').innerHTML=list.map((x,i)=>`<details class="event" ${i===0?'open':''}><summary><small>${filter==='day'?esc(x.heure.slice(0,5)||'Bilan'):asDate(x.date).toLocaleDateString('fr-FR',{dateStyle:'short'})}</small><div><span class="tag">${esc(x.type)}</span><b>${esc(x.titre)}</b></div></summary><div class="body"><p>${esc(x.details)}</p>
  ${x.suite?`<p class="next"><b>${x.termine?'Terminé':'À reprendre'}</b><br>${esc(x.suite)}</p>`:''}
  <div class="row" data-i="${i}">${x.fichier?'<button data-act="open">Rouvrir le dessin</button>':''}<button data-act="note">Ajouter une note</button>${x.suite&&!x.termine?'<button data-act="done">Étape terminée</button>':''}</div></div></details>`).join('')||'<div class="sheet empty">Aucune entrée ici.<br>Choisis un jour marqué ou le dernier jour d’activité.</div>'
  $('#list').onclick=async e=>{const b=e.target.closest('button[data-act]');if(!b)return;const x=list[b.parentNode.dataset.i]
   if(b.dataset.act==='open'){state.reopenPath=x.fichier;await navigate('creation')}
   if(b.dataset.act==='note')note(x)
   if(b.dataset.act==='done'&&confirm('Marquer comme terminé ?\n'+x.suite)){await tool('agenda_terminer',{ref:x.id});await refresh()}}
 }
 async function refresh(){all=await tool('agenda',{imports:true});if(!state.opened){day=all.find(x=>x.type!=='Bibliothèque')?.date||today();state.opened=true}render()}
 await refresh()
}

const draft={mode:'dessin',matiere:'',outil:'',fixation:'',pression:1,vitesse:1,passes:1,profondeur:1,note:'',commentaire:'',conforme:'',hauteur_declaree:false,avant:'',apres:''}
function settings(root){
 const d=draft,profile=()=>({mode:d.mode,matiere:d.matiere.trim(),outil:d.outil.trim(),fixation:d.fixation.trim()})
 const fields=[['matiere','Matériau et épaisseur','Papier 180 g/m²'],['outil','Outil','Feutre'],['fixation','Fixation','Adhérence électrostatique']]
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
 function reset(){state.setup=null;d.avant=d.apres='';d.hauteur_declaree=false;invalidate();status()}
 $('#mode').value=d.mode;status()
 $('#mode').onchange=e=>{state.setup=null;Object.assign(d,{mode:e.target.value,pression:1,vitesse:1,profondeur:1,passes:1,note:'',conforme:'',commentaire:'',avant:'',apres:'',hauteur_declaree:false});settings(root)}
 for(const [id] of fields)$('#'+id).oninput=e=>{d[id]=e.target.value;reset();$('#results').textContent='Profil modifié. Actualise la comparaison.'}
 for(const [id] of scales)$('#'+id).oninput=e=>{d[id]=e.target.valueAsNumber;$('#o'+id).textContent=d[id];if(id==='profondeur')reset()}
 $('#checked').onchange=e=>d.hauteur_declaree=e.target.checked;$('#reset').onclick=reset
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
 actions.innerHTML='<button id="recent">Historique des travaux</button>'
 $('#recent').onclick=()=>{filter='all';query='';navigate('agenda')}
 const curves=Array.from({length:34},(_,i)=>'<ellipse cx="200" cy="200" rx="180" ry="78" transform="rotate('+i*5.3+' 200 200)"/>').join('')
 root.innerHTML=`<section class="monitor"><svg class="water" aria-hidden="true" viewBox="0 0 400 400" stroke="#f6ce95" fill="none">${curves}</svg>
 <div class="spread"><small id="liveTime">Connexion au suivi…</small><small id="op"></small></div>
 <div><h2 id="stage" role="status"></h2><p id="fileName" class="wrap"></p></div>
 <div class="row"><strong id="percent">—</strong><progress id="bar" aria-label="Progression du travail" max="100" value="0"></progress></div>
 <div class="stats"><div><small id="unit">Traits confirmés</small><b id="count"></b></div><div><small>Temps écoulé</small><b id="elapsed"></b></div><div><small>Temps restant estimé</small><b id="eta"></b></div><div><small>Retour au zéro</small><b id="parked"></b></div></div></section>
 <section id="plot" class="sheet" hidden><div class="spread"><h2>Parcours du pilote</h2><small>Gris · prévu　 Vert · confirmé　 Cuivre · dernière étape</small></div><canvas id="path" width="1600" height="520" aria-label="Tracé prévu et éléments confirmés"></canvas><small>Schéma du plan, sans télémétrie continue de la pointe.</small></section>
 <div class="spread"><p id="incident" role="status" class="wrap"></p><button class="danger" id="stop">Demander l’arrêt logiciel</button></div>
 <div class="duo"><section class="sheet stack"><h2>Plan à exécuter</h2>
 <div id="chosen"></div><div class="row"><button id="prepare">Ouvrir Création</button></div>
 <p class="muted">Feutre sur papier uniquement. Vitesse choisie dans Création · force 1 · une passe. Les réglages du carnet ne modifient pas le pilote.</p></section>
 <section class="sheet stack"><h2>Contrôles avant tracé</h2>
 <p>Chaque action ouvre le panneau local de confirmation. Le périmètre reste relevé. Pour le carré témoin, utilise une chute du même format. Revérifie le montage après tout changement.</p>
 <div id="setupChecks" class="stack">
 <label><input id="electroOk" type="checkbox"> J’ai vérifié le maintien électrostatique du papier.</label>
 <label><input id="mediaOk" type="checkbox"> J’ai lancé la détection d’épaisseur pour ce montage et vérifié la fin de la mesure.</label>
 <small>Confirmation manuelle. L’Atelier ne reçoit pas la hauteur du média.</small></div>
 <div class="row">${Object.entries(op).map(([id,label])=>'<button disabled data-op="'+id+'">'+label+'</button>').join('')}</div>
 <p class="muted">En cas de danger, utilise l’arrêt physique. L’arrêt logiciel ne peut pas annuler un bloc déjà transmis.</p></section></div>
 <section class="sheet stack"><h2>Derniers parcours enregistrés</h2><div id="historic" class="scroll"></div><p id="reprise" role="status"></p></section>`
 $('#prepare').onclick=()=>navigate('creation')
 $('#electroOk').checked=!!state.setup?.hold
 $('#mediaOk').checked=!!state.setup?.height
 state.setup=null
 const setupOk=()=>$('#electroOk').checked&&$('#mediaOk').checked
 $('#setupChecks').onchange=()=>paint()
 const plan=state.plan,ready=!!(plan&&state.validation?.panneau_disponible)
 $('#setupChecks').hidden=!ready
 $('#chosen').innerHTML=ready?`<b class="wrap">${esc(state.source?.nom||plan.id)}</b><p>Vitesse ${state.validation.speed} · ${state.validation.traits} traits · ${state.validation.points_isoles||0} détail(s) écarté(s) · ${state.validation.objets?.length||1} motif(s) · support ${plan.support_largeur_mm} × ${plan.support_hauteur_mm} mm</p>`:'Valide un plan feutre dans Création avec la Curio connectée en USB.'
 let busy=false,trace=null,seen='',lastCount=-1
 async function plot(d){
  if(!d.id)return
  if(d.id!==seen){
   const id=seen=d.id;trace=null;lastCount=-1;$('#plot').hidden=true
   try{const r=await fetch('/api/trace?id='+encodeURIComponent(id))
    const next=await r.json();if(!root.isConnected||id!==seen||!next)return
    trace=next
   }catch{return}
  }
  if(!trace||lastCount===d.completed)return
  lastCount=d.completed
  const cv=$('#path'),g=cv.getContext('2d'),[x,y,r,b]=trace.box
  $('#plot').hidden=false
  const k=Math.min(1540/Math.max(1,r-x),460/Math.max(1,b-y))
  const X=u=>800+(u-(x+r)/2)*k,Y=v=>260+(v-(y+b)/2)*k
  g.clearRect(0,0,1600,520)
  g.lineJoin='round';g.lineCap='round'
  for(const [a,z,color,width] of [[lastCount,trace.paths.length,'#c7cfc9',2],[0,lastCount,'#11675b',2.2]]){
   g.beginPath();g.strokeStyle=color;g.lineWidth=width
   for(let i=a;i<z;i++){const pts=trace.paths[i];if(!pts?.length)continue;g.moveTo(X(pts[0][0]),Y(pts[0][1]));for(const [u,v] of pts)g.lineTo(X(u),Y(v))}
   g.stroke()
  }
  const end=trace.paths[lastCount-1]?.at(-1)
  if(end){g.beginPath();g.fillStyle='#be5329';g.arc(X(end[0]),Y(end[1]),9,0,2*Math.PI);g.fill()}
 }
 function paint(){
  if(!root.isConnected)return
  const d=live||{}, status=connected&&!d.stale?d.status:'stale', total=d.total||0, pct=total?Math.min(100,(d.completed||0)*100/total):0
  plot(d)
  $('#stage').textContent=stages[status]||'En attente'
  $('#liveTime').textContent=connected?'Flux local connecté'+(d.updated_local?' · dernier signal du panneau '+new Date(d.updated_local).toLocaleString('fr-FR'):''):'Flux local indisponible'
  $('#op').textContent=op[d.operation]||''
  $('#fileName').textContent=(d.source||'').split(/[\\/]/).pop()
  $('#percent').textContent=total?pct.toLocaleString('fr-FR',{maximumFractionDigits:1})+' %':'—'
  $('#bar').value=pct;$('#count').textContent=total?(d.completed??0)+' / '+total:'—'
  $('#unit').textContent=d.operation==='perimetre'?'Étapes confirmées':'Traits confirmés'
  $('#elapsed').textContent=duration(d.elapsed_s);$('#eta').textContent=status==='stale'?'—':duration(d.eta_s)
  $('#parked').textContent=d.parked===true?'Confirmé':'Non confirmé'
  $('#incident').textContent=d.reason||(['stale','error','stopped'].includes(status)?'Position à contrôler avant tout nouvel essai. Aucune reprise automatique.':'')
  root.querySelectorAll('[data-op]').forEach(b=>b.disabled=busy||!setupOk()||!state.plan||!ready||!['idle','complete','stopped','error'].includes(status))
  $('#stop').disabled=['idle','complete','stopped','error'].includes(status)
 }
 repaint=paint;paint()
 $('#stop').onclick=async()=>{state.plan=null;paint();await tool('annuler',{evenement:crypto.randomUUID()});toast('Demande envoyée. Vérifie l’arrêt physique.')}
 for(const b of root.querySelectorAll('[data-op]'))b.onclick=async()=>{
  if(!state.plan||busy||!setupOk())return
  const action=b.dataset.op
  if(!confirm(op[action]+' — ouvrir le panneau de confirmation pour ce plan ?'))return
  busy=true;paint()
  try{
   const fresh=await tool('valider_travail',plan)
   if(!root.isConnected||!setupOk()||state.plan!==plan||fresh.points_isoles!==state.validation.points_isoles||!fresh.vitesses_feutre?.includes(state.validation.speed)||!fresh.panneau_disponible||!fresh.empreinte_plan||fresh.empreinte_plan!==state.validation.empreinte_plan||fresh.traits!==state.validation.traits||String(fresh.bornes_mm)!==String(state.validation.bornes_mm)||!state.plan||!connected||!['idle','complete','stopped','error'].includes(live.status))throw Error('État ou plan modifié. Revalide dans Création.')
   await tool('executer_'+action,{profil:'papier_feutre',vitesse:state.validation.speed,pression:1,passes:1})
   toast('Demande transmise au panneau local. Vérifie les confirmations sur le PC.')
  }finally{state.plan=null;busy=false;paint()}
 }
 tool('rapport_execution').then(r=>{
  if(!root.isConnected)return
  const h=r.historique.sort((a,b)=>String(b.updated_local).localeCompare(String(a.updated_local)))
  $('#historic').innerHTML='<table><thead><tr>'+['Travail','Traits','Vitesse / force','État',''].map(n=>'<th scope="col">'+n+'</th>').join('')+'</tr></thead><tbody>'+h.map((x,i)=>`<tr><td>${esc(x.travail.replace('-progression',''))}</td><td>${x.completed} / ${x.total}</td><td>${x.speed??'—'} / ${x.pressure??'—'}</td><td>${esc(stages[x.status]||x.status)}</td><td><button data-r="${i}">Vérifier la reprise</button></td></tr>`).join('')+'</tbody></table>'
  $('#historic').onclick=async e=>{if(e.target.dataset.r==null)return;const x=await tool('reprendre_travail',{travail:h[e.target.dataset.r].travail});if(root.isConnected){$('#reprise').textContent=x.action;$('#reprise').scrollIntoView({block:'nearest'})}}
 })
}
// L'ancien service termine naturellement sa session 45 s après la fermeture du flux.
const updating=!$('meta[name="atelier-traces"]')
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
   if((await response.text()).includes('name="atelier-traces"')){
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
stream.onmessage=e=>{live=JSON.parse(e.data);connected=true;lastLive=Date.now();repaint()}
stream.onerror=()=>{connected=false;repaint()}
setInterval(()=>{if(connected&&Date.now()-lastLive>9000){connected=false;repaint()}},2000)
async function device(){
 try{const x=await tool('diagnostic_machine');$('#device').innerHTML=x.windows.usb_present?'<span class="dot on"></span>USB détecté':'<span class="dot"></span>USB non détecté'}catch{$('#device').textContent='Atelier hors ligne'}
}
if(!updating){device();setInterval(device,30000)}

// Brouillon propre à cette fenêtre. Aucun plan validé ni accord machine.
const draftKey='atelier-curio:v1'
let pendingSave, lastSave, warned=false
function saveWorkspace(){
 try{
  const {creation,source,letterNames,opened}=state
  const {avant,apres,hauteur_declaree,...settings}=draft
  const form=document.querySelector('dialog[open] form')
  const fields=form && Object.fromEntries(new FormData(form))
  const data=JSON.stringify({page:current,creation,source,letterNames,opened,
    day,filter,query,includeImports,settings,fields,scroll:window.scrollY,
    details:[...view.querySelectorAll('details')].map(d=>d.open),
    witness:['cw','ch','cx','cy'].map(id=>$('#'+id)?.value)})
  if(data!==lastSave||sessionStorage.getItem(draftKey)!==data){
   sessionStorage.setItem(draftKey,data)
   lastSave=data
  }
  return true
 }catch{
  if(!warned)toast('Sauvegarde locale indisponible. Exporte ta planche avant de rafraîchir.')
  warned=true
 }
}
async function resumeWorkspace(){
 let saved
 try{saved=JSON.parse(sessionStorage.getItem(draftKey))}catch{}
 if(saved && Object.hasOwn(pages,saved.page)){
  const {creation,source,letterNames,opened,settings}=saved
  Object.assign(state,{creation,source,letterNames,opened})
  day=saved.day;filter=saved.filter;query=saved.query;includeImports=saved.includeImports
  for(const key of Object.keys(draft)){
   if(typeof settings?.[key]===typeof draft[key] && !['avant','apres','hauteur_declaree'].includes(key))draft[key]=settings[key]
  }
  history.scrollRestoration='manual'
  await navigate(saved.page)
  if(current!==saved.page)return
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
  toast('Brouillon restauré · Les validations machine sont à refaire.')
 }else await navigate('agenda')
}
function queueSave(){
 clearTimeout(pendingSave)
 pendingSave=setTimeout(saveWorkspace,180)
}
function enableUpdates(){
 const loaded=$('meta[name="ui-version"]')?.content
 if(!loaded||updating)return
 let candidate,stableSince,lastAction=Date.now(),reloading=false
 const pointers=new Set()
 const touch=()=>lastAction=Date.now()
 for(const name of ['keydown','input','change','click','compositionend','scroll'])document.addEventListener(name,touch,true)
 window.addEventListener('pointerdown',e=>{pointers.add(e.pointerId);touch()},true)
 for(const name of ['pointerup','pointercancel'])window.addEventListener(name,e=>{pointers.delete(e.pointerId);touch()},true)
 window.addEventListener('blur',()=>pointers.clear())
 stream.addEventListener('version',event=>{
  const now=Date.now()
  if(candidate!==event.data){candidate=event.data;stableSince=now;return}
  if(reloading||loaded===candidate||now-stableSince<1500||now-lastAction<2200)return
  if(pointers.size||requests||!connected||!['idle','complete','stopped','error'].includes(live?.status))return
  if($('dialog[open], [aria-busy="true"]')||document.activeElement?.matches('input:not([type=range]):not([type=checkbox]),textarea,[contenteditable=true]'))return
  if(!saveWorkspace())return
  reloading=true
  location.reload()
 })
}
resumeWorkspace().finally(()=>{
 enableUpdates()
 for(const event of ['input','change','click','pointerup','toggle','close','scroll'])
  document.addEventListener(event,queueSave,true)
 window.addEventListener('pagehide',saveWorkspace)
 document.addEventListener('visibilitychange',()=>{if(document.hidden)saveWorkspace()})
})

