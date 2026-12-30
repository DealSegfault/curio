/** État du montage courant uniquement. Une lecture USB ne prouve ni le maintien ni la mesure. */
const waitLimit=8*60*1000, pollInterval=2000

export function createMediaGuide(tool){
  let key='',phase='start',error='',pending=false,generation=0,paint=()=>{},notify=()=>{}
  let raw='',cycle=''
  let usb=null,auto=false,requiresHold=false,restored=false
  let deadline=0,timer,preparation=0
  const activePlate=()=>usb?.tr1_brut==='1'
  const ready=()=>!deadline&&!pending&&!error&&usb?.feutre_1_et_2_vide&&['measured','done'].includes(phase)&&usb.etat_brut==='0'&&String(usb.position_brute)==='0,0,10'&&(!auto||activePlate())
  const reason=()=>pending?'Contrôle en cours…':error||(!usb?'Vérifie la connexion et le montage.':auto&&!activePlate()?'Active le plateau électrostatique.':!['measured','done'].includes(phase)?'Vérifie la hauteur du papier.':!usb.feutre_1_et_2_vide?'Installe le feutre en logement 1 et laisse le 2 vide, puis vérifie le montage.':'')
  async function check(){
    if(pending)return false
    const token=generation
    pending=true;paint()
    try{
      const data=await tool(auto?'lire_media_v116':'identifier_outils')
      if(token!==generation)return false
      if(data.etat_brut!=='0'||String(data.position_brute)!=='0,0,10')throw Error('Replace le chariot à l’origine relevée.')
      usb=data
      if(phase!=='failed')error=''
      if(auto&&phase!=='failed'){
        const last=data.dernier_cycle
        if(phase==='measured'&&(!last||last.id!==cycle||data.tp1_brut!==raw)){sessionStorage.setItem('curioNewMount',cycle);phase='start';cycle=''}
        if(phase==='start'&&last&&last.id!==sessionStorage.getItem('curioNewMount')&&last.date*1000>Number(sessionStorage.getItem('curioChangedAt')||0)&&Date.now()>=last.date*1000){
          cycle=last.id;raw=data.tp1_brut;phase='measured';restored=true
        }
        if(data.tr1_brut!=='1'&&phase==='done')phase='start'
      }
      return true
    }catch(e){if(token===generation){usb=null;error=e.message}return false}
    finally{pending=false;paint();notify()}
  }
  function stopWaiting(){
    preparation++
    clearTimeout(timer)
    deadline=0
    paint();notify()
  }
  async function pollPlate(token){
    const end=deadline
    if(!end||token!==generation)return
    const ok=await check()
    if(deadline!==end||token!==generation)return
    if(!ok||activePlate())return stopWaiting()
    const left=end-Date.now()
    if(left<=0){
      error='Plateau non détecté après 8 minutes. Vérifie le voyant et la fixation, puis relance la vérification.'
      return stopWaiting()
    }
    timer=setTimeout(()=>pollPlate(token),Math.min(pollInterval,left))
  }
  async function prepare(){
    if(deadline||pending||phase==='failed')return
    const token=generation,attempt=++preparation
    if(!await check()||token!==generation||attempt!==preparation)return
    if(auto&&!activePlate()){
      deadline=Date.now()+waitLimit
      timer=setTimeout(()=>pollPlate(token),pollInterval)
    }else if(!auto&&phase==='start'){
      phase=requiresHold?'hold':'measure'
    }
    paint();notify()
  }
  function reset(){
    if(cycle)sessionStorage.setItem('curioNewMount',cycle)
    sessionStorage.setItem('curioChangedAt',String(Date.now()))
    usb=null
    generation++;raw='';cycle='';restored=false
    phase='start'
    error=''
    stopWaiting()
  }
  function bind(node,settings,onChange=()=>{}){
    const {type,w,h}=settings
    const next=JSON.stringify([type,w,h])
    auto=['dessin','decoupe'].includes(type)&&[+w,+h].sort((a,b)=>a-b).join()==='210,297'
    const hold=requiresHold=type!=='gravure'
    if(key&&key!==next)reset()
    key=next
    node.innerHTML=`<div class="mediaBar" role="status">
      <span class="mediaLight" data-hold>Électrostatique <b></b></span>
      <span class="mediaLight" data-height>Hauteur <b></b></span>
      <button type="button" class="mediaNext"></button>
      <button type="button" class="manualMedia">Guide manuel</button></div>
      <div class="mediaStep"><span></span></div>`
    const find=s=>node.querySelector(s)
    const electro=find('[data-hold]'),height=find('[data-height]'),action=find('.mediaNext')
    const manual=find('.manualMedia')
    manual.onclick=()=>{if(!pending&&phase==='start'){phase='hold';paint()}}
    electro.hidden=!hold
    notify=onChange
    function light(el,ok){
      el.classList.toggle('confirmed',ok)
      el.querySelector('b').textContent=ok?'Confirmée par toi':'À vérifier'
    }
    paint=()=>{
      light(electro,auto?activePlate():['measure','done'].includes(phase))
      if(auto&&activePlate())electro.querySelector('b').textContent='Active'
      light(height,phase==='done')
      height.removeAttribute('title')
      const measured=phase==='measured'&&!!usb
      if(measured){
        light(height,true)
        height.querySelector('b').textContent=restored?'Mesure relue':'Mesurée'
        height.title='Dernière mesure relue · valeur brute '+raw
      }
      manual.hidden=!auto||pending||phase!=='start'||!usb||usb.deux_vides||usb.tr1_brut!=='1'
      action.disabled=pending
      action.hidden=!!deadline||phase==='done'||phase==='measured'||phase==='failed'||(auto&&(!activePlate()||phase==='start'&&!usb?.deux_vides))
      action.textContent=pending?'Lecture USB…':phase==='start'?'Calibrage guidé':phase==='hold'?'Papier maintenu':'Mesure terminée'
      if(auto&&phase==='start')action.textContent=pending?'Mesure en cours…':'A4 prête · Mesurer automatiquement'
      const hint=!usb?'':!activePlate()?'Active le plateau sur la Curio.':usb.deux_vides?'A4 mate fixée à plat sur le plateau protégé, point de mesure couvert, logements vides, trajet libre et mains à distance. Mesure à 150 × 150 mm puis retour.':'Vide les deux logements pour la mesure automatique ou utilise le guide manuel.'
      const remaining=Math.ceil(Math.max(0,deadline-Date.now())/1000)
      const waiting=`Active le plateau sur la Curio. Vérification automatique · ${Math.floor(remaining/60)} min ${String(remaining%60).padStart(2,'0')} s restantes.`
      find('.mediaStep span').textContent=(deadline?waiting:error)||(auto&&phase==='start'?hint:({
        measured:usb?.feutre_1_et_2_vide?'Même feuille uniquement.':usb?.deux_vides?'Installe le feutre en 1, puis vérifie le montage.':'Feutre en 1 requis, logement 2 vide.',
        failed:'Vérifie la machine avant un nouvel essai.',
        start:'',hold:'Active le plateau sur la Curio et attends que le papier tienne. Cela peut prendre jusqu’à 8 minutes.',
        measure:'Sur la Curio, place le capteur au-dessus du média fixé, sur une zone plane et mate. Lance la détection d’épaisseur et attends l’arrêt complet.',
        done:'Montage confirmé manuellement. Réinitialise après tout changement de support ou d’outil.'
      })[phase])
      find('.mediaStep').hidden=!auto&&phase==='start'&&!error
      node.dataset.guiding=String(phase==='hold'||phase==='measure'||pending||!!deadline)
    }
    action.onclick=async e=>{
      if(['failed','measured'].includes(phase)||deadline||pending||ready()||e.detail>1||!node.isConnected)return
      if(phase==='hold'){phase='measure';paint();return}
      const token=generation,initial=phase
      pending=true;error='';paint()
      try{
        if(auto&&initial==='start'){
          cycle ||= crypto.randomUUID()
          const x=await tool('mesurer_hauteur_a4',{evenement:cycle,a4_pret:true})
          if(token!==generation)return
          if(!x.mesure_fraiche||x.tr1_brut!=='1'||x.evenement!==cycle||String(x.position_mesure)!=='3000,3000,10'||String(x.position_finale)!=='0,0,10')throw Error('Mesure non confirmée.')
          restored=false;usb={...x,position_brute:x.position_finale,deux_vides:true};raw=x.tp1_brut;phase='measured';return
        }
        const status=await tool('surveiller_travail')
        if(token!==generation||!node.isConnected)return
        if(!['idle','complete','stopped','error'].includes(status.status))throw Error('Attends la fin du travail en cours.')
        const {lecture}=await tool('calibrer_hauteur',{lecture_usb:true})
        if(token!==generation||!node.isConnected)return
        if(!lecture||lecture.etat_brut!=='0')throw Error('La Curio ne signale pas le repos. Vérifie son état.')
        if(type==='dessin'&&!lecture.feutre_1_et_2_vide)throw Error('Vérifie le feutre en logement 1 et le logement 2 vide.')
        usb={...usb,...lecture};phase=initial==='start'?(hold?'hold':'measure'):'done'
      }catch(err){
        if(token===generation){phase=cycle?'failed':'start';error=err.message+(cycle?' Aucun nouvel envoi automatique.':'')}
      }finally{pending=false;paint();notify()}
    }
    paint()
  }
  function disconnect(){
    generation++;usb=null;error='Connexion interrompue. Vérifie le montage.'
    stopWaiting()
  }
  return {bind,ready,reset,check,prepare,stopWaiting,disconnect,restored:()=>restored&&phase==='measured'}
}
