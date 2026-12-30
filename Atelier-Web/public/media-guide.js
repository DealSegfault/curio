/** État du montage courant uniquement. Une lecture USB ne prouve ni le maintien ni la mesure. */
const waitLimit=8*60*1000, pollInterval=2000, maxPollErrors=15
const fatalPollError=/V1\.12|firmware détecté|désarmé|indisponible|non identifié|TP1 non reconnue|TR1 non reconnue|hors ligne|Accès refusé/i
const atHome=p=>{
  const a=Array.isArray(p)?p:String(p??'').split(',')
  return a.length===3&&/^[01]$/.test(String(a[0]))&&/^[01]$/.test(String(a[1]))&&String(a[2])==='10'
}
const hasStoredHeight=data=>/^\d+$/.test(String(data?.tp1_brut??''))&&Number(data.tp1_brut)<200

export function createMediaGuide(tool){
  let key='',phase='start',error='',pending=false,generation=0,paint=()=>{},notify=()=>{}
  let canPoll=()=>true
  let raw='',cycle=''
  let usb=null,auto=false,requiresHold=false,restored=false
  let deadline=0,timer,preparation=0,inFlight=null
  const activePlate=()=>/^0*1$/.test(String(usb?.tr1_brut??''))
  const ready=()=>!pending&&!error&&usb?.feutre_1_et_2_vide&&['measured','done'].includes(phase)&&usb.etat_brut==='0'&&atHome(usb.position_brute)&&(!auto||activePlate())
  const reason=()=>pending?'Contrôle en cours…':error||(!usb?'Vérifie la connexion et le montage.':auto&&!activePlate()?'Active le plateau électrostatique.':!['measured','done'].includes(phase)?'Vérifie la hauteur du papier.':!usb.feutre_1_et_2_vide?'Installe le feutre en logement 1 et laisse le 2 vide, puis vérifie le montage.':'')
  function check(){
    if(inFlight)return inFlight
    const token=generation
    pending=true;paint();notify()
    const run=(async()=>{
      try{
        const data=await tool(auto?'lire_media_v116':'identifier_outils')
        if(token!==generation)return false
        if(data.etat_brut!=='0')throw Error(`La Curio n’est pas au repos (état ${data.etat_brut}).`)
        if(!atHome(data.position_brute))throw Error(`Replace le chariot à l’origine relevée (position ${String(data.position_brute)}).`)
        usb=data
        if(phase!=='failed')error=''
        if(auto&&phase!=='failed'){
          const last=data.dernier_cycle
          const clearedAt=Number(sessionStorage.getItem('curioChangedAt')||0)
          const clearedId=sessionStorage.getItem('curioNewMount')
          const manualClear=sessionStorage.getItem('curioManualClear')==='1'
          const clearedRaw=sessionStorage.getItem('curioClearedRaw')
          const tp=String(data.tp1_brut??'')
          const stored=hasStoredHeight(data)
          const freshCycle=!!(last&&last.id!==clearedId&&last.date*1000>clearedAt&&Date.now()>=last.date*1000)
          const changedAfterClear=stored&&manualClear&&!!clearedRaw&&tp!==clearedRaw
          if(freshCycle){
            const sameCurrent=phase==='measured'&&cycle===last.id&&raw===tp&&!restored
            cycle=last.id;raw=tp;phase='measured'
            restored=!sameCurrent
            sessionStorage.removeItem('curioManualClear')
            sessionStorage.removeItem('curioClearedRaw')
          }else if(stored&&(!manualClear||changedAfterClear)){
            const sameCurrent=phase==='measured'&&raw===tp&&!restored
            raw=tp;cycle=last?.id||cycle;phase='measured'
            restored=!sameCurrent
            if(changedAfterClear){
              sessionStorage.removeItem('curioManualClear')
              sessionStorage.removeItem('curioClearedRaw')
            }
          }else if(phase==='measured'&&(!stored||manualClear)){
            phase='start';raw='';restored=false
          }
        }
        return true
      }catch(e){
        if(token===generation){usb=null;error=e.message}
        return false
      }finally{
        if(token===generation){pending=false;inFlight=null;paint();notify()}
      }
    })()
    inFlight=run
    return run
  }
  function stopWaiting(){
    preparation++
    clearTimeout(timer)
    timer=undefined
    deadline=0
    paint();notify()
  }
  function startPolling(token){
    clearTimeout(timer)
    const end=Date.now()+waitLimit
    deadline=end
    timer=setTimeout(()=>pollStep(token,end,0),pollInterval)
    paint();notify()
  }
  async function pollStep(token,end,errStreak){
    if(deadline!==end||token!==generation)return
    if(!canPoll())return stopWaiting()
    const ok=await check()
    if(deadline!==end||token!==generation)return
    if(ok){
      errStreak=0
      if(ready()||!auto)return stopWaiting()
    }else{
      if(fatalPollError.test(error))return stopWaiting()
      errStreak++
      if(errStreak>=maxPollErrors)return stopWaiting()
    }
    const left=end-Date.now()
    if(left<=0){
      if(auto&&!activePlate())error='Plateau non détecté après 8 minutes. Vérifie le voyant et la fixation, puis relance la vérification.'
      else if(auto&&!['measured','done'].includes(phase))error='Hauteur non détectée après 8 minutes. Mesure la hauteur puis relance la vérification.'
      else if(auto&&!usb?.feutre_1_et_2_vide)error='Feutre non détecté en logement 1 après 8 minutes. Installe le feutre puis relance la vérification.'
      return stopWaiting()
    }
    const delay=ok?pollInterval:Math.min(4000,pollInterval*2)
    timer=setTimeout(()=>pollStep(token,end,errStreak),Math.min(delay,left))
    paint();notify()
  }
  async function prepare({force=false}={}){
    if(force){
      if(phase==='failed'){phase='start';cycle=''}
      error=''
      sessionStorage.removeItem('curioManualClear')
      sessionStorage.removeItem('curioClearedRaw')
      stopWaiting()
    }else if(deadline||phase==='failed'){
      return
    }
    const token=generation,attempt=++preparation
    if(inFlight){
      await inFlight
      if(token!==generation||attempt!==preparation)return
    }
    if(!await check()||token!==generation||attempt!==preparation)return
    if(auto){
      if(ready()){stopWaiting();return}
      startPolling(token)
      return
    }
    if(phase==='start')phase=requiresHold?'hold':'measure'
    paint();notify()
  }
  function reset({newMount=false}={}){
    if(newMount){
      if(cycle)sessionStorage.setItem('curioNewMount',cycle)
      sessionStorage.setItem('curioChangedAt',String(Date.now()))
      sessionStorage.setItem('curioManualClear','1')
      if(raw)sessionStorage.setItem('curioClearedRaw',raw)
    }
    usb=null
    generation++;pending=false;inFlight=null;raw='';cycle='';restored=false
    phase='start'
    error=''
    stopWaiting()
  }
  function bind(node,settings,onChange=()=>{},opts={}){
    const {type,w,h}=settings
    const next=JSON.stringify([type,w,h])
    auto=['dessin','decoupe'].includes(type)&&[+w,+h].sort((a,b)=>a-b).join()==='210,297'
    const hold=requiresHold=type!=='gravure'
    const needsPen=type==='dessin'
    if(key&&key!==next)reset({newMount:true})
    key=next
    node.innerHTML=`<div class="mediaBar" role="status">
      <span class="mediaLight" data-hold>Électrostatique <b></b></span>
      <span class="mediaLight" data-height>Hauteur <b></b></span>
      <span class="mediaLight" data-pen>Feutre <b></b></span>
      <button type="button" class="mediaNext"></button></div>
      <div class="mediaStep"><span></span></div>`
    const find=s=>node.querySelector(s)
    const electro=find('[data-hold]'),height=find('[data-height]'),pen=find('[data-pen]'),action=find('.mediaNext')
    electro.hidden=!hold
    pen.hidden=!needsPen
    notify=onChange
    canPoll=opts.canPoll||(()=>true)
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
        height.title='Hauteur détectée sur la machine · valeur brute '+raw
      }
      const penOk=!!usb?.feutre_1_et_2_vide
      light(pen,penOk)
      pen.querySelector('b').textContent=penOk?'Logement 1':!usb?'À vérifier':usb.deux_vides?'À installer':'Outils '+(usb.outils_bruts||'?')
      const canAutoMeasure=auto&&phase==='start'&&!!usb&&activePlate()&&!!usb.deux_vides
      action.disabled=pending
      action.hidden=phase==='done'||phase==='measured'||phase==='failed'||(auto?!canAutoMeasure:!!deadline)
      action.textContent=pending?'Lecture USB…':phase==='start'?'Calibrage guidé':phase==='hold'?'Papier maintenu':'Mesure terminée'
      if(auto&&phase==='start')action.textContent=pending?'Mesure en cours…':'A4 prête · Mesurer automatiquement'
      const remaining=Math.ceil(Math.max(0,deadline-Date.now())/1000)
      const countdown=`${Math.floor(remaining/60)} min ${String(remaining%60).padStart(2,'0')} s restantes.`
      let hint=''
      if(auto){
        if(!usb)hint=deadline?`Lecture USB en cours… (${countdown})`:''
        else if(!activePlate())hint=deadline?`Active le plateau sur la Curio. Détection automatique · ${countdown}`:'Active le plateau sur la Curio.'
        else if(phase==='measured')hint=usb.feutre_1_et_2_vide?'Montage prêt (même feuille uniquement).':deadline?`Installe le feutre en logement 1 (logement 2 vide). Détection automatique · ${countdown}`:'Installe le feutre en logement 1 (logement 2 vide), puis vérifie le montage.'
        else if(phase==='failed')hint='Vérifie la machine puis clique sur « Vérifier le montage ».'
        else if(usb.deux_vides)hint='A4 mate fixée à plat sur le plateau protégé, point de mesure couvert, logements vides, trajet libre et mains à distance. Mesure à 150 × 150 mm (ou détection sur la Curio).'+(deadline?` Détection auto · ${countdown}`:'')
        else hint='Vide les deux logements pour mesurer automatiquement, ou lance la détection sur la Curio.'+(deadline?` Détection auto · ${countdown}`:'')
      }else{
        hint=({
          failed:'Vérifie la machine avant un nouvel essai.',
          start:'',hold:'Active le plateau sur la Curio et attends que le papier tienne. Cela peut prendre jusqu’à 8 minutes.',
          measure:'Sur la Curio, place le capteur au-dessus du média fixé, sur une zone plane et mate. Lance la détection d’épaisseur et attends l’arrêt complet.',
          done:'Montage confirmé manuellement. Réinitialise après tout changement de support ou d’outil.'
        })[phase]
      }
      find('.mediaStep span').textContent=error||hint
      find('.mediaStep').hidden=!auto&&phase==='start'&&!error
      node.dataset.guiding=String(phase==='hold'||phase==='measure'||pending)
    }
    action.onclick=async e=>{
      if(['failed','measured'].includes(phase)||pending||ready()||e.detail>1||!node.isConnected)return
      if(auto&&!(phase==='start'&&activePlate()&&usb?.deux_vides))return
      if(!auto&&deadline)return
      if(phase==='hold'){phase='measure';paint();notify();return}
      const token=generation,initial=phase
      if(auto)stopWaiting()
      pending=true;error='';paint();notify()
      try{
        if(auto&&initial==='start'){
          cycle ||= crypto.randomUUID()
          const x=await tool('mesurer_hauteur_a4',{evenement:cycle,a4_pret:true})
          if(token!==generation)return
          if(!x.mesure_fraiche||!/^0*1$/.test(String(x.tr1_brut??''))||x.evenement!==cycle||String(x.position_mesure)!=='3000,3000,10'||!atHome(x.position_finale))throw Error('Mesure non confirmée.')
          restored=false
          usb={...x,position_brute:x.position_finale,deux_vides:true,feutre_1_et_2_vide:false}
          raw=String(x.tp1_brut)
          phase='measured'
          sessionStorage.removeItem('curioManualClear')
          sessionStorage.removeItem('curioClearedRaw')
          pending=false
          startPolling(token)
          return
        }
        const status=await tool('surveiller_travail')
        if(token!==generation||!node.isConnected)return
        if(!['idle','complete','stopped','error'].includes(status.status))throw Error('Attends la fin du travail en cours.')
        const {lecture}=await tool('calibrer_hauteur',{lecture_usb:true})
        if(token!==generation||!node.isConnected)return
        if(!lecture||lecture.etat_brut!=='0'||!atHome(lecture.position_brute))throw Error('La Curio ne signale pas le repos à l’origine relevée. Vérifie son état.')
        if(type==='dessin'&&!lecture.feutre_1_et_2_vide)throw Error('Vérifie le feutre en logement 1 et le logement 2 vide.')
        usb={...usb,...lecture};phase=initial==='start'?(hold?'hold':'measure'):'done'
      }catch(err){
        if(token===generation){phase=cycle?'failed':'start';error=err.message+(cycle?' Aucun nouvel envoi automatique.':'')}
      }finally{if(token===generation){pending=false;paint();notify()}}
    }
    paint()
  }
  function disconnect(){
    generation++;pending=false;inFlight=null;usb=null;error='Connexion interrompue. Vérifie le montage.'
    stopWaiting()
  }
  return {bind,ready,reason,reset,check,prepare,stopWaiting,disconnect,checking:()=>pending,raw:()=>raw,restored:()=>restored&&phase==='measured'}
}
