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
  let usb=null,auto=false,autoHeight=false,requiresHold=false,needsPen=false,restored=false,supportW=210,supportH=297,gravureBaselineTp=''
  let deadline=0,timer,preparation=0,inFlight=null
  const activePlate=()=>/^0*1$/.test(String(usb?.tr1_brut??''))
  const ready=()=>!pending&&!error&&(!needsPen||!!usb?.feutre_1_et_2_vide)&&['measured','done'].includes(phase)&&usb?.etat_brut==='0'&&atHome(usb.position_brute)&&(!requiresHold||!auto||activePlate())
  const reason=()=>pending?'Contrôle en cours…':error||(!usb?'Vérifie la connexion et le montage.':requiresHold&&auto&&!activePlate()?'Active le plateau électrostatique.':!['measured','done'].includes(phase)?(requiresHold?'Vérifie la hauteur du papier.':'Vérifie la hauteur du support.'):needsPen&&!usb.feutre_1_et_2_vide?'Installe le feutre en logement 1 et laisse le 2 vide, puis vérifie le montage.':'')
  function check({silent=false}={}){
    if(inFlight)return inFlight
    const token=generation
    if(!silent){pending=true;paint();notify()}
    const run=(async()=>{
      try{
        let data
        if(autoHeight){
          try{
            data=await tool('lire_media_v116')
          }catch(err){
            if(!requiresHold&&/V1\.16|TR1 non reconnue|TP1 non reconnue/i.test(String(err?.message||''))){
              data=await tool('identifier_outils')
            }else throw err
          }
        }else{
          data=await tool('identifier_outils')
        }
        if(token!==generation)return false
        if(data.etat_brut!=='0')throw Error(`La Curio n’est pas au repos (état ${data.etat_brut}).`)
        if(!atHome(data.position_brute))throw Error(`Replace le chariot à l’origine relevée (position ${String(data.position_brute)}).`)
        usb=data
        if(phase!=='failed')error=''
        if(autoHeight&&phase!=='failed'&&data.tp1_brut!==undefined){
          const last=data.dernier_cycle
          const clearedAt=Number(sessionStorage.getItem('curioChangedAt')||0)
          const clearedId=sessionStorage.getItem('curioNewMount')
          const tp=String(data.tp1_brut??'')
          const stored=hasStoredHeight(data)
          if(!requiresHold){
            if(!gravureBaselineTp)gravureBaselineTp=tp
            const freshSupportCycle=!!(last&&last.mode==='support'&&last.id!==clearedId&&last.date*1000>clearedAt&&Date.now()>=last.date*1000)
            const changedSinceBaseline=stored&&gravureBaselineTp!==''&&tp!==gravureBaselineTp
            if(freshSupportCycle){
              const sameCurrent=phase==='measured'&&cycle===last.id&&raw===tp&&!restored
              cycle=last.id;raw=tp;phase='measured'
              restored=!sameCurrent
            }else if(changedSinceBaseline){
              const sameCurrent=phase==='measured'&&raw===tp&&!restored
              raw=tp;cycle=last?.id||cycle;phase='measured'
              restored=!sameCurrent
            }else if(phase==='measured'){
              phase='measure';raw='';restored=false
            }
          }else{
            const manualClear=sessionStorage.getItem('curioManualClear')==='1'
            const clearedRaw=sessionStorage.getItem('curioClearedRaw')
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
        }
        return true
      }catch(e){
        if(token===generation){usb=null;error=e.message}
        return false
      }finally{
        if(token===generation){if(!silent)pending=false;inFlight=null;paint();notify()}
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
    const ok=await check({silent:true})
    if(deadline!==end||token!==generation)return
    if(ok){
      errStreak=0
      if(ready()||!autoHeight)return stopWaiting()
    }else{
      if(fatalPollError.test(error))return stopWaiting()
      errStreak++
      if(errStreak>=maxPollErrors)return stopWaiting()
    }
    const left=end-Date.now()
    if(left<=0){
      if(requiresHold&&auto&&!activePlate())error='Plateau non détecté après 8 minutes. Vérifie le voyant et la fixation, puis relance la vérification.'
      else if(autoHeight&&!['measured','done'].includes(phase))error='Hauteur non détectée après 8 minutes. Mesure la hauteur puis relance la vérification.'
      else if(needsPen&&auto&&!usb?.feutre_1_et_2_vide)error='Feutre non détecté en logement 1 après 8 minutes. Installe le feutre puis relance la vérification.'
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
    if(autoHeight){
      if(ready()){stopWaiting();return}
      if(!requiresHold&&phase==='start')phase='measure'
      startPolling(token)
      return
    }
    if(phase==='start')phase=requiresHold?'hold':'measure'
    paint();notify()
  }
  const probePoint=()=>[Math.max(20,Math.min(285,Math.round(supportW/2))),Math.max(20,Math.min(285,Math.round(Math.max(supportH/2,30))))]
  async function probeSupport(token){
    cycle=crypto.randomUUID()
    const [px,py]=probePoint()
    const x=await tool('mesurer_hauteur_support',{evenement:cycle,x_mm:px,y_mm:py,support_pret:true})
    if(token!==generation)return false
    if(!x.mesure_fraiche||x.evenement!==cycle||!atHome(x.position_finale))throw Error('Mesure non confirmée.')
    restored=false
    usb={...usb,...x,position_brute:x.position_finale}
    raw=String(x.tp1_brut)
    gravureBaselineTp=raw
    phase='measured'
    return true
  }
  async function probeA4(token){
    cycle=crypto.randomUUID()
    const x=await tool('mesurer_hauteur_a4',{evenement:cycle,a4_pret:true})
    if(token!==generation)return false
    if(!x.mesure_fraiche||!/^0*1$/.test(String(x.tr1_brut??''))||x.evenement!==cycle||String(x.position_mesure)!=='3000,3000,10'||!atHome(x.position_finale))throw Error('Mesure non confirmée.')
    restored=false
    usb={...x,position_brute:x.position_finale,deux_vides:true,feutre_1_et_2_vide:false}
    raw=String(x.tp1_brut)
    phase='measured'
    sessionStorage.removeItem('curioManualClear')
    sessionStorage.removeItem('curioClearedRaw')
    return true
  }
  /** Vérification explicite : relit l’USB puis relance une VRAIE mesure de hauteur quand c’est possible
   *  (gravure : toujours ; A4 dessin : plateau actif et logements vides). Sinon simple relecture. */
  async function measure(){
    if(pending)return {measured:false}
    if(phase==='failed'){phase='start';cycle=''}
    error=''
    stopWaiting()
    const token=generation
    pending=true;paint();notify()
    let measured=false,canProbe=false
    try{
      if(!await check({silent:true})||token!==generation)return {measured:false}
      canProbe=(!requiresHold&&usb?.tp1_brut!==undefined)||(auto&&activePlate()&&!!usb?.deux_vides)
      if(canProbe)measured=!requiresHold?await probeSupport(token):await probeA4(token)
    }catch(err){
      if(token===generation){phase=cycle?'failed':'start';error=err.message+(cycle?' Aucun nouvel envoi automatique.':'')}
      return {measured:false}
    }finally{
      if(token===generation){pending=false;paint();notify()}
    }
    if(token!==generation)return {measured:false}
    if(!canProbe){await prepare();return {measured:false,skipped:true}}
    if(measured&&!ready())startPolling(token)
    return {measured}
  }
  function reset({newMount=false}={}){
    if(newMount){
      if(cycle)sessionStorage.setItem('curioNewMount',cycle)
      sessionStorage.setItem('curioChangedAt',String(Date.now()))
      sessionStorage.setItem('curioManualClear','1')
      if(raw)sessionStorage.setItem('curioClearedRaw',raw)
    }
    usb=null
    generation++;pending=false;inFlight=null;raw='';cycle='';restored=false;gravureBaselineTp=''
    phase='start'
    error=''
    stopWaiting()
  }
  function configure(settings){
    const {type,w,h}=settings
    supportW=Number(w)||210
    supportH=Number(h)||297
    const next=JSON.stringify([type,w,h])
    const isA4=[+w,+h].sort((a,b)=>a-b).join()==='210,297'
    auto=['dessin','decoupe'].includes(type)&&isA4
    requiresHold=type!=='gravure'
    needsPen=type==='dessin'
    autoHeight=auto||type==='gravure'
    if(key&&key!==next)reset({newMount:true})
    key=next
  }
  function bind(node,settings,onChange=()=>{},opts={}){
    const {type}=settings
    configure(settings)
    node.innerHTML=`<div class="mediaBar" role="status">
      <span class="mediaLight" data-hold>Électrostatique <b></b></span>
      <span class="mediaLight" data-height>Hauteur <b></b></span>
      <span class="mediaLight" data-pen>Feutre <b></b></span>
      <button type="button" class="mediaNext"></button></div>
      <div class="mediaStep"><span></span></div>`
    const find=s=>node.querySelector(s)
    const electro=find('[data-hold]'),height=find('[data-height]'),pen=find('[data-pen]'),action=find('.mediaNext')
    electro.hidden=!requiresHold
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
      const gravureProbe=!requiresHold&&phase==='measure'&&!!usb&&usb.tp1_brut!==undefined
      const gravureManualFallback=!requiresHold&&phase==='measure'&&!!usb&&usb.tp1_brut===undefined
      const showManualGravure=gravureProbe||gravureManualFallback
      const px=Math.max(20,Math.min(285,Math.round(supportW/2)))
      const py=Math.max(20,Math.min(285,Math.round(Math.max(supportH/2,30))))
      action.disabled=pending
      action.hidden=phase==='done'||phase==='measured'||phase==='failed'||(auto?!canAutoMeasure:(!showManualGravure&&!!deadline))
      action.textContent=pending?(gravureProbe?'Mesure en cours…':'Lecture USB…'):gravureProbe?`Mesurer la hauteur (${px} × ${py} mm)`:phase==='start'?'Calibrage guidé':phase==='hold'?'Papier maintenu':'Mesure terminée'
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
      }else if(!requiresHold){
        hint=({
          failed:'Vérifie la machine avant un nouvel essai.',
          start:'Mode gravure (bac de récupération, sans électrostatique). Vérifie la hauteur du support.',
          measure:gravureProbe
            ?`Mode gravure (bac de récupération, sans électrostatique). Cliquez sur « Mesurer la hauteur (${px} × ${py} mm) » pour lancer le check d’altitude réel sur le support (ou détectez sur la Curio).`+(deadline?` Détection auto · ${countdown}`:'')
            :'Mode gravure (bac de récupération, sans électrostatique). Sur la Curio, place le capteur au-dessus du support fixé (zone mate hors motif) et lance la détection d’épaisseur, puis attends l’arrêt complet.',
          measured:'Hauteur mesurée sur le support (mode gravure, sans électrostatique).',
          done:'Hauteur confirmée manuellement (mode gravure, sans électrostatique). Réinitialise après tout changement de support.'
        })[phase]
      }else{
        hint=({
          failed:'Vérifie la machine avant un nouvel essai.',
          start:'',hold:'Active le plateau sur la Curio et attends que le papier tienne. Cela peut prendre jusqu’à 8 minutes.',
          measure:'Sur la Curio, place le capteur au-dessus du média fixé, sur une zone plane et mate. Lance la détection d’épaisseur et attends l’arrêt complet.',
          done:'Montage confirmé manuellement. Réinitialise après tout changement de support ou d’outil.'
        })[phase]
      }
      find('.mediaStep span').textContent=error||hint
      find('.mediaStep').hidden=!autoHeight&&phase==='start'&&!error
      node.dataset.guiding=String(pending||(!autoHeight&&(phase==='hold'||phase==='measure')))
    }
    action.onclick=async e=>{
      if(['failed','measured'].includes(phase)||pending||ready()||e.detail>1||!node.isConnected)return
      const gravureProbe=!requiresHold&&phase==='measure'&&!!usb&&usb.tp1_brut!==undefined
      const gravureManualFallback=!requiresHold&&phase==='measure'&&!!usb&&usb.tp1_brut===undefined
      const showManualGravure=gravureProbe||gravureManualFallback
      if(auto&&!(phase==='start'&&activePlate()&&usb?.deux_vides))return
      if(!auto&&!showManualGravure&&deadline)return
      if(phase==='hold'){phase='measure';paint();notify();return}
      const token=generation,initial=phase
      if(auto||showManualGravure)stopWaiting()
      pending=true;error='';paint();notify()
      try{
        if(inFlight){await inFlight;if(token!==generation||!node.isConnected)return}
        if(auto&&initial==='start'){
          if(!await probeA4(token))return
          pending=false
          startPolling(token)
          return
        }
        if(gravureProbe){
          await probeSupport(token)
          return
        }
        const status=await tool('surveiller_travail')
        if(token!==generation||!node.isConnected)return
        if(!['idle','complete','stopped','error'].includes(status.status))throw Error('Attends la fin du travail en cours.')
        const {lecture}=await tool('calibrer_hauteur',{lecture_usb:true})
        if(token!==generation||!node.isConnected)return
        if(!lecture||lecture.etat_brut!=='0'||!atHome(lecture.position_brute))throw Error('La Curio ne signale pas le repos à l’origine relevée. Vérifie son état.')
        if(needsPen&&!lecture.feutre_1_et_2_vide)throw Error('Vérifie le feutre en logement 1 et le logement 2 vide.')
        usb={...usb,...lecture};phase=initial==='start'?(requiresHold?'hold':'measure'):'done'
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
  return {bind,configure,ready,reason,reset,check,prepare,measure,stopWaiting,disconnect,checking:()=>pending,raw:()=>raw,restored:()=>restored&&phase==='measured'}
}
