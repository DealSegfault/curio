/** Préparation uniquement. Toute opération USB est séparée de cette vue. */
import { snapPosition } from './board-snap.js'
const fmt = n => Number(n).toLocaleString('fr-FR', {maximumFractionDigits:2})
const baseName = p => p.split(/[\\/]/).pop()
const short = n => n.replace(/(?:\.curio)?\.[^.]+$/i,'').replaceAll('_',' ')
const filesPerPage = 8

function estimateDrawing(plan,passes=1){
  const {encre_mm,vide_mm}=plan.mesures?.apres??{}
  const traits=plan.traits??plan.mesures?.apres?.traits
  if(![encre_mm,vide_mm,traits].every(Number.isFinite))return ''
  // Modèle calibré sur la cadence réelle Curio 2 après optimisation USB.
  const vDraw=18+7*(Math.max(1,Math.min(10,Number(plan.speed)||1))-1)
  const seconds=Math.max(1,Math.round((encre_mm/vDraw+vide_mm/45+1.15*traits)*Math.max(1,passes)))
  return [Math.floor(seconds/3600),Math.floor(seconds/60)%60,seconds%60].map(n=>String(n).padStart(2,'0')).join(':')
}

function control(key,label,min,max,step=1,unit='mm'){
  return `<div class="cr-control"><label for="cr-${key}">${label}</label>
    <input class="cr-numeric" id="cr-${key}" data-k="${key}" type="number" min="${min}" max="${max}" step="${step}">
    <small>${unit}</small><input type="range" min="${min}" max="${max}" step="${step}" data-slider="${key}" aria-label="${label}"></div>`
}
function choice(key,label,options){
  return `<label class="cr-select">${label}<select data-k="${key}">${options.map(([v,t])=>`<option value="${v}">${t}</option>`).join('')}</select></label>`
}
const checkbox=(k,label)=>`<label class="cr-check"><input type="checkbox" data-k="${k}"> ${label}</label>`

export async function mount(root,ctx){
  const {tool,state,toast}=ctx
  const settings=state.creation??={type:'dessin',w:210,h:297,m:10,width:115,rotation:0,mirror:false,mode:'axe',adjust:false,amount:3,cardW:63,cardH:88,gap:5,pen:.35,layout:'single',q:'',page:0,star:false}
  const s=settings
  s.speed??=1
  s.simplify??=0.06
  s.snap??=true
  const preview=ctx.preview??(p=>'/api/preview?id='+encodeURIComponent(p))
  const el=document.createElement('section')
  el.className='cr-work'
  root.replaceChildren(el)
  el.innerHTML=`
    <aside class="cr-library cr-panel">
      <div class="cr-line"><h2>Bibliothèque</h2><button class="cr-import" data-action="import" title="Importer des fichiers" aria-label="Importer des fichiers">＋ Importer</button></div>
      <div class="cr-line"><input id="cr-search" type="search" placeholder="Rechercher…" aria-label="Rechercher dans la bibliothèque"><button class="cr-icon" data-action="favorites" aria-label="Favoris uniquement" title="Favoris">☆</button></div>
      <small>Clic pour remplacer · ＋ pour ajouter</small><div class="cr-grid" aria-live="polite">Lecture de la bibliothèque…</div>
      <div class="cr-line cr-pager"><button data-action="prev" aria-label="Page précédente">‹</button><span></span><button data-action="next" aria-label="Page suivante">›</button></div>
      <button data-action="letter" class="cr-add"><span>Aa</span> Créer un lettrage</button>
    </aside>
    <div class="cr-panel cr-middle">
      <div class="cr-flow">
        <div class="cr-line"><h2 id="cr-name">Aperçu</h2><button class="cr-icon" data-action="star" title="Favori dans la bibliothèque Dot" aria-label="Favori dans la bibliothèque Dot">☆</button></div>
        <div class="cr-line cr-actions">
          <button data-action="validate" class="cr-primary">Vérifier le plan</button>
        </div>
      </div>
      <div class="cr-tabs"><button data-action="single">Planche libre</button><button data-action="cards">Multi-cartes</button></div>
      <div class="cr-single cr-tools">
        <select id="which" aria-label="Motif actif"></select>
        <button data-action="copy">Dupliquer</button><button data-action="remove">Retirer</button>
        <button type="button" data-action="center-x" title="Centrer horizontalement (conserve Y)">Centrer H</button>
        <button type="button" data-action="center-y" title="Centrer verticalement (conserve X)">Centrer V</button>
        <button data-action="pack" title="Ranger les motifs en partant du coin supérieur gauche">Ranger</button>
      </div>
      <div class="cr-zoom" role="toolbar" aria-label="Zoom et alignement sur le plateau">
        <button type="button" data-action="snap" aria-pressed="true" title="Auto-alignement magnétique (demis, quarts, autres motifs · Alt pour désactiver temporairement)">Aimant</button>
        <button type="button" data-bzoom="out" aria-label="Zoom arrière">−</button>
        <span id="cr-zoom-pct">100 %</span>
        <button type="button" data-bzoom="in" aria-label="Zoom avant">+</button>
        <button type="button" data-bzoom="reset">Tout voir</button>
      </div>
      <div class="cr-mat">
        <svg id="cr-board" role="img" aria-label="Placement sur le support en millimètres" xmlns="http://www.w3.org/2000/svg"></svg>
      </div>
      <div class="cr-line cr-caption"><span id="cr-size"></span><span id="cr-caption"></span></div>
      <div id="cr-note" role="status"></div>
      <section id="cr-estimate" class="drawingEstimate" aria-label="Estimation du dessin" hidden>
        <div><strong>Temps estimé du dessin</strong><small>Hors préparation et confirmations</small></div><b></b>
      </section>
      <div class="cr-single">
        <details id="exportPanel"><summary>Analyser ou exporter</summary>
          ${control('pen','Pointe',.05,3,.05)}
          <button data-action="analyse">Analyser la photo</button>


          <p>Export du tracé choisi pour chaque motif, aux positions de la planche.</p>
          <div class="cr-line"><button data-action="svg">Exporter SVG</button><button data-action="json">Exporter JSON</button></div>
          <div id="cr-download"></div>
        </details>
      </div>
    </div>
    <aside class="cr-panel cr-params">
      <h2>Réglages</h2>
      ${choice('type','Opération',[['dessin','Dessin · feutre'],['gravure','Gravure · plexiglas'],['decoupe','Découpe · aperçu']])}
      <section id="tracePanel" hidden><div class="cr-line"><strong>Tracé</strong><small id="traceInfo" role="status"></small></div><div id="traceOptions"></div></section>
      <div id="penSpeed">${control('speed','Vitesse du feutre',1,10,1,'')}${control('simplify','Lissage tracé',0,0.2,0.02,'mm')}<small>Pression 1 · Une passe · Lissage réduit les micro-points en aperçu et en tracé (0 = brut)</small></div>
      <div class="cr-single cr-sub">
        ${control('width','Largeur du motif',1,285,.1)}
        <div class="cr-line">${choice('rotation','Rotation',[0,90,180,270].map(n=>[n,n+'°']))}${checkbox('mirror','Miroir')}</div>
      </div>
      <div class="cr-cards cr-sub">
        ${control('cardW','Largeur carte',1,285,.1)}${control('cardH','Hauteur carte',1,285,.1)}
        ${control('amount','Quantité',1,100,1,'')}${control('gap','Écart',.1,305,.1)}
      </div>
      <details class="cr-single cr-exact"><summary>Position et espacement</summary>
        <div class="cr-xy"><label>X <input type="number" step=".1" id="posx"></label><label>Y <input type="number" step=".1" id="posy"></label><label>Écart <input type="number" step=".1" min="0" id="space"></label> mm</div>
      </details>
      <details class="cr-paper-settings"><summary>Support et marges <span id="paperLabel"></span></summary>
      <div class="cr-line cr-sub"><strong>Support</strong><button data-action="a4">A4</button><button data-action="bed">305 × 305</button></div>
      ${control('w','Largeur',1,305,.1)}${control('h','Hauteur',1,305,.1)}${control('m','Marge',10,152,.1)}
      <p id="cr-hint"></p></details>
        </aside>
    <dialog aria-labelledby="cr-letter-title">
      <form class="cr-letter">
        <div class="cr-line"><h2 id="cr-letter-title">Lettrage en contours</h2><button type="button" class="cr-icon" data-action="close" aria-label="Fermer">×</button></div>
        <label>Texte<input name="texte" value="Talima" required maxlength="80"></label>
        <label>Police<select name="police">${['Vivaldi','French Script MT','Gabriola','Arial','Arial gras','Calibri','Times New Roman','Consolas','Stencil'].map(x=>`<option>${x}</option>`).join('')}</select></label>
        <div id="cr-sample">Talima</div>
        <div class="cr-line"><label>Hauteur (mm)<input type="number" name="hauteur" min="2" max="250" step=".1" value="22" required></label>
        <label>Angle (°)<input type="number" name="angle" min="-360" max="360" value="0" required></label></div>
        <label class="cr-check"><input name="pochoir" type="checkbox"> Pochoir · Stencil en majuscules</label>
        <p>Le SVG sera ajouté à la bibliothèque de Dot. Vérifie les ponts avant une découpe.</p>
        <output></output><button type="submit" class="cr-primary">Créer le SVG</button>
      </form>
    </dialog>`
  const $=q=>el.querySelector(q), all=q=>el.querySelectorAll(q), btn=a=>$('[data-action="'+a+'"]')
  const board=$('#cr-board'), note=$('#cr-note'), grid=$('.cr-grid'), dialog=$('dialog')
  let rows=[],revision=0,request=0,timer,active=true,busy=false,picture=null,gridPlan=null
  const say=(text,error=false)=>{
    if(note.textContent!==text)note.textContent=text
    note.classList.toggle('cr-error',error)
  }
  const panel=$('#tracePanel'), cache=new Map(), failures=new Map()
  const keyOf=a=>JSON.stringify([a.item.id,a.width,s.pen,s.simplify])
  const option=a=>cache.get(keyOf(a))?.rows.find(r=>r.key===a.method)
  let delayed,working=false
  function renderMethods(){
    const a=sheet.items[sheet.index]
    panel.hidden=!a||s.layout!=='single'
    if(panel.hidden)return
    const key=keyOf(a),info=cache.get(key)
    const area=$('#traceOptions'), title=$('#traceInfo')
    area.replaceChildren()
    if(!info){
      title.textContent=failures.get(key)||'Analyse du dessin…'
      if(failures.has(key)){
        const retry=document.createElement('button')
        retry.textContent='Réessayer'
        retry.onclick=()=>{failures.delete(key);draw()}
        area.append(retry)
      }
      return
    }
    title.textContent=info.rows.length===1?'Original':info.category
    title.title='Nombre de traits avant optimisation et arrondi'
    for(const row of info.rows){
      const b=document.createElement('button')
      b.type='button'
      b.setAttribute('aria-pressed',String(row.key===a.method))
      const label=document.createElement('span'),count=document.createElement('strong')
      label.textContent=row.label
      if(row.key===info.recommended&&info.rows.length>1){
        const hint=document.createElement('small')
        hint.textContent='Conseillé'
        label.append(hint)
        b.title=info.reason
      }
      count.textContent=Number.isFinite(row.points)?fmt(row.count)+' traits · '+fmt(row.points)+' pts':fmt(row.count)+' traits'
      if(row.rawPoints>row.points){
        const pct=Math.round((1-row.points/row.rawPoints)*100)
        count.title=`Optimisé : ${fmt(row.rawPoints)} → ${fmt(row.points)} points (−${pct} %)`
      }
      b.append(label,count)
      b.onclick=()=>{
        if(row.key===a.method)return
        reset();a.method=row.key;a.ratio=row.ratio;draw()
      }
      area.append(b)
    }
  }
  function analyzeSheet(){
    if(!sheet.items.length||s.layout!=='single'){panel.hidden=true;return}
    const missing=sheet.items.filter(a=>!cache.has(keyOf(a)))
    btn('validate').disabled=missing.length>0
    renderMethods()
    clearTimeout(delayed)
    if(working||!missing.length)return
    const a=missing.includes(current())&&!failures.has(keyOf(current()))?current():missing.find(z=>!failures.has(keyOf(z)))
    if(!a||failures.has(keyOf(a)))return
    const key=keyOf(a)
    delayed=setTimeout(async()=>{
      if(!active||!el.isConnected||key!==keyOf(a))return
      working=true
      try{
        const data=await ctx.traces({id:a.item.id,width:a.width,pen:s.pen,simplify:s.simplify})
        if(!active)return
        cache.set(key,data)
        while(cache.size>48){
          const old=[...cache.keys()].find(k=>!sheet.items.some(z=>keyOf(z)===k))
          if(!old)break
          cache.delete(old)
        }
      }catch(e){failures.set(key,e.message)}
      finally{
        working=false
        if(active&&el.isConnected)draw()
      }
    },320)
  }

  function showEstimate(){
    const estimate=state.validation?.drawingDuration
    const panel=$('#cr-estimate')
    panel.hidden=!estimate
    const isG=s.type==='gravure'
    panel.querySelector('strong').textContent=isG?'Temps estimé de la gravure':'Temps estimé du dessin'
    const traits=state.validation?.traits??state.validation?.mesures?.apres?.traits
    const gain=state.validation?.mesures?.gain_vide_pct
    if(Number.isFinite(traits)){
      const gainTxt=Number.isFinite(gain)?` · −${Math.round(gain)} % à vide`:''
      panel.querySelector('small').textContent=`${traits} traits${gainTxt} · Hors préparation et confirmations`
    }else{
      panel.querySelector('small').textContent='Hors préparation et confirmations'
    }
    panel.querySelector('b').textContent=estimate||''
  }
  const boardCam={zoom:1,cx:null,cy:null}
  let camSheetKey=''
  function syncBoardZoom(){
    const pct=$('#cr-zoom-pct')
    if(pct)pct.textContent=Math.round(boardCam.zoom*100)+' %'
    $('.cr-mat')?.classList.toggle('zoomed',boardCam.zoom>1)
  }
  function applyViewBox(){
    const pad=Math.max(s.w,s.h)*.04
    const fullW=s.w+pad*2,fullH=s.h+pad*2
    const nextKey=s.w+'x'+s.h
    if(camSheetKey!==nextKey){camSheetKey=nextKey;boardCam.zoom=1;boardCam.cx=s.w/2;boardCam.cy=s.h/2}
    const z=Math.max(1,Math.min(12,boardCam.zoom))
    boardCam.zoom=z
    const vw=fullW/z,vh=fullH/z
    if(boardCam.cx==null||z===1)boardCam.cx=s.w/2
    if(boardCam.cy==null||z===1)boardCam.cy=s.h/2
    if(z>1){
      const minX=-pad+vw/2,maxX=s.w+pad-vw/2
      const minY=-pad+vh/2,maxY=s.h+pad-vh/2
      boardCam.cx=Math.max(minX,Math.min(maxX,boardCam.cx))
      boardCam.cy=Math.max(minY,Math.min(maxY,boardCam.cy))
    }
    board.setAttribute('viewBox',[boardCam.cx-vw/2,boardCam.cy-vh/2,vw,vh].join(' '))
    syncBoardZoom()
  }
  function reset(keepNote=false){
    revision++
    state.validation=null;state.plan=null;gridPlan=null
    ctx.media.stopWaiting()
    showEstimate()
    $('#cr-download').replaceChildren()
    if(!keepNote)say('')
  }
  function sync(){
    el.dataset.layout=s.layout

    $('#penSpeed').hidden=s.type!=='dessin'||s.layout!=='single'
    all('[data-k],[data-slider]').forEach(x=>{
      const key=x.dataset.k||x.dataset.slider
      if(x.type==='checkbox')x.checked=s[key]
      else x.value=s[key]
    })
    for(const k of ['single','cards'])btn(k).setAttribute('aria-pressed',String(k===s.layout))
    btn('favorites').setAttribute('aria-pressed',String(s.star))
    btn('favorites').textContent=s.star?'★':'☆'
    btn('snap').setAttribute('aria-pressed',String(!!s.snap))
    btn('validate').textContent=s.layout==='cards'?'Placer les cartes':s.type==='decoupe'?'Vérifier le gabarit':'Vérifier le plan'
    $('#cr-hint').textContent=(s.type==='gravure'?'20 mm ajoutés en haut pour le ruban. ':s.type==='dessin'?'Feutre limité à X 20–210 et Y 20–285 mm. ':'Découpe physique indisponible. ')+(s.layout==='cards'?'Rectangles seuls, sans tracé. ':'Origine du support (0, 0).')
  }
  function bounds(){
    let l=s.m,t=s.m,r=s.w-s.m,b=s.h-s.m
    if(s.type==='dessin'){l=Math.max(20,l);t=Math.max(t,20);r=Math.min(r,210);b=Math.min(b,285)}
    if(s.type==='gravure')t+=20
    return [l,t,r,b]
  }
  function draw(){
    const photo=state.source && !/\.(svg|json)$/i.test(state.source.id)
    $('#exportPanel').hidden=s.type==='dessin' && !!photo
    board.replaceChildren()
    if(!current()||s.layout==='cards'){panel.hidden=true;btn('validate').disabled=s.layout!=='cards'}
    const svg=(tag,attrs,text)=>{
      const node=document.createElementNS(board.namespaceURI,tag)
      for(const [key,value] of Object.entries(attrs))node.setAttribute(key,value)
      if(text!=null)node.textContent=text
      board.append(node);return node
    }
    const rect=([x,y,r,b],kind)=>svg('rect',{x,y,width:r-x,height:b-y,class:kind})
    const [l,t,r,b]=bounds()
    $('#paperLabel').textContent=(s.w===210&&s.h===297?'A4':fmt(s.w)+' × '+fmt(s.h))+' · '+fmt(s.m)+' mm'
    $('#cr-size').textContent=fmt(s.w)+' × '+fmt(s.h)+' mm'
    $('#cr-caption').textContent='Zone utile '+fmt(Math.max(0,r-l))+' × '+fmt(Math.max(0,b-t))
    if(![l,t,r,b,s.width].every(Number.isFinite)||l>=r||t>=b){say('Zone utile vide. Vérifie les dimensions et la marge.',true);return}
    applyViewBox()
    rect([0,0,s.w,s.h],'cr-paper')
    rect([l,t,r,b],'cr-zone')
    if(s.layout==='cards'){
      if(!gridPlan){say('Clique sur « Placer les cartes » pour calculer les emplacements.');return}
      gridPlan.objets.forEach((box,i)=>{
        rect(box,'cr-box')
        svg('text',{x:(box[0]+box[2])/2,y:(box[1]+box[3])/2,'font-size':Math.min(s.cardW,s.cardH)/5,'text-anchor':'middle','dominant-baseline':'central'},i+1)
      })
      rect(gridPlan.perimetre_global,'cr-perimeter')
      return
    }
    paintSheet(svg,rect)
  }
  const sheet=s.sheet??={items:[],index:0,gap:5}
  const current=()=>sheet.items[sheet.index]
  const round=v=>Math.round(v*10)/10
  function saveItem(){
    const a=current()
    if(a)Object.assign(a,{width:s.width,rotation:s.rotation,mirror:s.mirror})
  }
  function fits(a,others){
    const [l,t,r,b]=bounds()
    return a.x>=l&&a.y>=t&&a.x+a.w<=r+1e-6&&a.y+a.h<=b+1e-6&&others.every(z=>a===z||Math.max(a.x-z.x-z.w,z.x-a.x-a.w,a.y-z.y-z.h,z.y-a.y-a.h)>=sheet.gap-1e-6)
  }
  function arrange(a,others){
    const [l,t,r,b]=bounds()
    const ceil=v=>Math.ceil(v*10)/10
    for(const y of [t,...others.map(z=>ceil(z.y+z.h+sheet.gap))].sort((a,b)=>a-b))
      for(const x of [l,...others.map(z=>ceil(z.x+z.w+sheet.gap))].sort((a,b)=>a-b))
        if(fits({...a,x,y},others)){Object.assign(a,{x,y});return true}
    return false
  }
  function locate(a,x,y){
    const [l,t,r,b]=bounds()
    a.x=Math.max(l,Math.min(Math.floor((r-a.w)*10)/10,round(x)))
    a.y=Math.max(t,Math.min(Math.floor((b-a.h)*10)/10,round(y)))
  }
  function focusItem(i){
    const a=sheet.items[i];if(!a)return
    sheet.index=i;Object.assign(s,{width:a.width,rotation:a.rotation,mirror:a.mirror})
    sync();select(a.item,true)
  }
  function paintSheet(svg,rect){
    const [l,t,r,b]=bounds()
    if(!current())return
    saveItem()
    sheet.items.forEach((a,i)=>{
      const info=cache.get(keyOf(a))
      if(info){
        const row=option(a)||info.rows.find(r=>r.key===info.recommended)||info.rows[0]
        a.method=row.key
        a.ratio=row.ratio
      }else if(!a.ratio&&a===current()&&picture?.naturalWidth)a.ratio=picture.naturalHeight/picture.naturalWidth
      if(!a.ratio)return
      const exact=state.validation?.objets?.[i]
      const swap=a.rotation%180!==0
      a.w=exact?exact[2]-exact[0]:a.width*(swap?a.ratio:1)
      a.h=exact?exact[3]-exact[1]:a.width*(swap?1:a.ratio)
      if(a.x==null){
        const others=sheet.items.filter(z=>z!==a&&z.x!=null)
        if(!arrange(a,others))locate(a,l,t)
      }
    })
    analyzeSheet()
    let ok=true
    for(const [i,a] of sheet.items.entries()){
      if(!a.ratio){ok=false;continue}
      const {x,y,w,h}=a,swap=a.rotation%180!==0,W=swap?h:w,H=swap?w:h
      const good=fits(a,sheet.items)
      ok=ok&&good
      svg('image',{href:option(a)?'data:image/png;base64,'+option(a).image:preview(a.item.id),preserveAspectRatio:'none',x:-W/2,y:-H/2,width:W,height:H,transform:'translate('+(x+w/2)+' '+(y+h/2)+') rotate('+a.rotation+') scale('+(a.mirror?-1:1)+' 1)'})
      const box=rect([x,y,x+w,y+h],good?(i===sheet.index?'cr-picked':'cr-outline'):'cr-outside')
      box.setAttribute('data-obj',i);box.style.pointerEvents='all';box.style.cursor='move'
    }
    const a=current()
    const scale=board.getScreenCTM()?.a||1
    if(drag&&!drag.resize&&s.snap){
      svg('line',{x1:(l+r)/2,y1:t,x2:(l+r)/2,y2:b,class:'cr-midline'})
      svg('line',{x1:l,y1:(t+b)/2,x2:r,y2:(t+b)/2,class:'cr-midline'})
    }
    for(const g of activeGuides){
      if(g.axis==='x')svg('line',{x1:g.pos,y1:g.from,x2:g.pos,y2:g.to,class:`cr-guide cr-guide-${g.kind}`})
      else svg('line',{x1:g.from,y1:g.pos,x2:g.to,y2:g.pos,class:`cr-guide cr-guide-${g.kind}`})
      if(g.label){
        const fs=11/scale
        const tx=g.axis==='x'?g.pos+4/scale:Math.min(g.to,g.from+8/scale)
        const ty=g.axis==='x'?Math.min(g.to,g.from+12/scale):g.pos-4/scale
        svg('text',{x:tx,y:ty,'font-size':fs,class:'cr-guide-label'},g.label)
      }
    }
    if(a.x!=null && a.ratio){
      const size=12/scale
      for(const sx of [-1,1])for(const sy of [-1,1]){
        const x=a.x+(sx>0?a.w:0),y=a.y+(sy>0?a.h:0)
        const grip=svg('rect',{x:x-size/2,y:y-size/2,width:size,height:size,rx:size/4,
          fill:'#11675b',stroke:'white','stroke-width':size/7,'data-obj':sheet.index,
          'data-corner':[sx,sy].join(','),cursor:sx===sy?'nwse-resize':'nesw-resize'})
        grip.style.pointerEvents='all'
      }
    }
    if(a.x!=null)$('#cr-caption').textContent=fmt(a.w)+' × '+fmt(a.h)+' mm · Libre à droite '+fmt(r-a.x-a.w)+' mm · en bas '+fmt(b-a.y-a.h)+' mm'
    for(const k of ['x','y'])if(document.activeElement!==$('#pos'+k))$('#pos'+k).value=a[k]??''
    $('#space').value=sheet.gap
    $('#which').replaceChildren(...sheet.items.map((z,i)=>new Option((i+1)+' · '+short(z.item.nom),i,false,i===sheet.index)))
    if(!busy&&!state.validation){
      const loading=sheet.items.some(z=>!cache.has(keyOf(z)))
      const failed=sheet.items.some(z=>failures.has(keyOf(z)))
      say(failed?'Analyse interrompue. Sélectionne le motif pour réessayer.':loading?'Préparation du tracé…':ok?'':'Motif en rouge. Vérifie la taille, les marges et l’écart.',failed||(!loading&&!ok))
    }
  }
  function composition(){
    if(!current()||sheet.items.some(a=>!a.ratio||!fits(a,sheet.items)))throw Error('Corrige les motifs en rouge avant de continuer.')
    if(sheet.items.some(a=>!option(a)))throw Error('Attends la fin de l’analyse des motifs avant de continuer.')
    return JSON.stringify({ecart:sheet.gap,objets:sheet.items.map(a=>({id:a.item.id,methode:a.method,pointe:s.pen,lissage:s.simplify,x:a.x,y:a.y,width:a.width,rotation:a.rotation,mirror:a.mirror}))})
  }
  let drag=null,pan=null,activeGuides=[]
  const point=(e,inv=board.getScreenCTM().inverse())=>new DOMPoint(e.clientX,e.clientY).matrixTransform(inv)
  const setBoardZoom=(next,anchor=null)=>{
    const prev=boardCam.zoom
    const z=Math.max(1,Math.min(12,next))
    if(anchor&&prev!==z){
      const ratio=prev/z
      boardCam.cx=anchor.x-(anchor.x-(boardCam.cx??s.w/2))*ratio
      boardCam.cy=anchor.y-(anchor.y-(boardCam.cy??s.h/2))*ratio
    }
    boardCam.zoom=z
    if(z===1){boardCam.cx=s.w/2;boardCam.cy=s.h/2}
    applyViewBox()
    draw()
  }
  all('[data-bzoom]').forEach(b=>b.onclick=()=>{
    const act=b.dataset.bzoom
    if(act==='in')setBoardZoom(boardCam.zoom*1.4)
    else if(act==='out')setBoardZoom(boardCam.zoom/1.4)
    else setBoardZoom(1)
  })
  board.addEventListener('wheel',e=>{
    e.preventDefault()
    const p=point(e)
    setBoardZoom(boardCam.zoom*(e.deltaY<0?1.25:0.8),p)
  },{passive:false})
  board.ondblclick=e=>{if(e.target.dataset.obj==null)setBoardZoom(1)}
  board.onpointerdown=e=>{
    if(busy||drag||pan||e.button!==0)return
    if(e.target.dataset.obj==null){
      if(boardCam.zoom>1||e.shiftKey){
        const inv=board.getScreenCTM().inverse(),p=point(e,inv)
        pan={id:e.pointerId,inv,px:p.x,py:p.y,cx:boardCam.cx??s.w/2,cy:boardCam.cy??s.h/2}
        board.setPointerCapture(e.pointerId)
        $('.cr-mat')?.classList.add('panning')
      }
      return
    }
    const i=+e.target.dataset.obj,inv=board.getScreenCTM().inverse(),p=point(e,inv),a=sheet.items[i]
    board.setPointerCapture(e.pointerId)
    if(i!==sheet.index)focusItem(i)
    drag={dx:p.x-a.x,dy:p.y-a.y,a,id:e.pointerId,inv}
    if(e.target.dataset.corner){
      const [sx,sy]=e.target.dataset.corner.split(',').map(Number)
      const swap=a.rotation%180!==0
      drag.resize={sx,sy,p,width:a.width,u:swap?a.ratio:1,v:swap?1:a.ratio,
        x:a.x+(sx<0?a.w:0),y:a.y+(sy<0?a.h:0)}
    }
  }
  board.onpointermove=e=>{
    if(pan&&pan.id===e.pointerId){
      const p=point(e,pan.inv)
      boardCam.cx=pan.cx-(p.x-pan.px)
      boardCam.cy=pan.cy-(p.y-pan.py)
      applyViewBox()
      return
    }
    if(!drag||drag.id!==e.pointerId||current()!==drag.a)return
    const p=point(e,drag.inv),a=drag.a
    reset(true)
    if(drag.resize){
      activeGuides=[]
      const {sx,sy,p:start,width,u,v,x,y}=drag.resize
      // Projection sur la diagonale du motif, coin opposé fixe.
      const delta=((p.x-start.x)*sx*u+(p.y-start.y)*sy*v)/(u*u+v*v)
      const [l,t,r,b]=bounds()
      const limit=Math.min(285,(sx>0?r-x:x-l)/u,(sy>0?b-y:y-t)/v)
      s.width=Math.max(1,Math.min(round(width+delta),Math.floor(limit*10+1e-6)/10))
      locate(a,x-(sx<0?s.width*u:0),y-(sy<0?s.width*v:0))
      sync()
    }else{
      const rawX=p.x-drag.dx,rawY=p.y-drag.dy
      if(s.snap&&!e.altKey){
        const snapped=snapPosition(rawX,rawY,a,{bounds:bounds(),sheetSize:{w:s.w,h:s.h},others:sheet.items.filter(z=>z!==a&&z.x!=null),gap:sheet.gap,threshold:Math.max(0.8,3.2/boardCam.zoom)})
        activeGuides=snapped.guides
        locate(a,snapped.x,snapped.y)
      }else{
        activeGuides=[]
        locate(a,rawX,rawY)
      }
    }
    draw()
  }
  board.onlostpointercapture=board.onpointercancel=board.onpointerup=e=>{
    if(drag?.id===e.pointerId){
      drag=null
      if(activeGuides.length){activeGuides=[];draw()}
      ctx.save?.()
    }
    if(pan?.id===e.pointerId){pan=null;$('.cr-mat')?.classList.remove('panning')}
  }
  $('#which').onchange=e=>focusItem(+e.target.value)
  for(const k of ['x','y'])$('#pos'+k).onchange=e=>{
    const a=current();if(!a)return
    reset();locate(a,k==='x'?+e.target.value:a.x,k==='y'?+e.target.value:a.y);e.target.value=a[k];draw();ctx.save?.()
  }
  $('#space').onchange=e=>{reset();sheet.gap=Math.min(305,Math.max(0,+e.target.value));draw();ctx.save?.()}
  btn('center-x').onclick=()=>{const a=current();if(!a?.ratio)return;reset();const [l,t,r,b]=bounds();locate(a,(l+r-a.w)/2,a.y);draw();ctx.save?.()}
  btn('center-y').onclick=()=>{const a=current();if(!a?.ratio)return;reset();const [l,t,r,b]=bounds();locate(a,a.x,(t+b-a.h)/2);draw();ctx.save?.()}
  btn('pack').onclick=()=>{reset();const placed=[];for(const a of sheet.items){const copy={...a};if(!arrange(copy,placed)){toast('Placement automatique impossible. Réduis les motifs.');return}placed.push(copy)}sheet.items=placed;draw();ctx.save?.()}
  btn('copy').onclick=()=>{if(current()?.ratio)select(current().item,false,true)}
  btn('remove').onclick=()=>{
    if(!current())return
    reset();sheet.items.splice(sheet.index,1)
    if(sheet.items.length)focusItem(Math.max(0,sheet.index-1))
    else{state.source=null;picture=null;sheet.index=0;$('#which').replaceChildren();$('#cr-name').textContent='Choisis un dessin';draw()}
  }
  function favoriteUI(){
    btn('star').textContent=state.source?.favori?'★':'☆'
    btn('star').disabled=!state.source
    btn('star').setAttribute('aria-pressed',String(!!state.source?.favori))
  }
  function select(item,keep=false,add=false){
    if(add&&sheet.items.length>=40)return toast('40 motifs maximum.')
    if(add&&current()&&!current().ratio)return toast('Attends le chargement du motif.')
    if(!keep||!current()){
      const prev=current()
      if(add&&prev)sheet.index=sheet.items.length
      sheet.items[sheet.index]={item,method:add&&prev?.item.id===item.id?prev.method:null,width:s.width,rotation:s.rotation,mirror:s.mirror,x:!add?prev?.x:null,y:!add?prev?.y:null}
    }
    if(!keep){reset();s.layout='single';sync()}
    state.source=item
    $('#cr-name').textContent=short(item.nom)
    $('#cr-name').title=item.nom
    favoriteUI()
    for(const tile of grid.querySelectorAll("[data-id]"))tile.setAttribute('aria-pressed',String(tile.dataset.id===item.id))
    const image=picture=new Image()
    image.onload=()=>{if(image===picture)draw()}
    image.onerror=()=>{if(image===picture)say('Aperçu indisponible. Vérifie le fichier source.',true)}
    image.src=preview(item.id)
    draw()
  }
  function page(){
    s.page=Math.min(s.page,Math.max(0,Math.ceil(rows.length/filesPerPage)-1))
    grid.replaceChildren()
    for(const item of rows.slice(s.page*filesPerPage,(s.page+1)*filesPerPage)){
      const tile=document.createElement('button'),img=new Image(),label=document.createElement('span')
      if(/\.(svg|json)$/i.test(item.id))img.className='cr-vector'
      img.alt='';img.loading='lazy';img.decoding='async';img.src=preview(item.id)
      img.onerror=()=>{img.alt='Sans aperçu';img.classList.add('cr-missing')}
      tile.type='button';tile.title=item.nom;tile.dataset.id=item.id
      tile.setAttribute('aria-pressed',String(state.source?.id===item.id))
      label.textContent=(item.favori?'★ ':'')+short(item.nom)
      tile.append(img,label);tile.onclick=()=>select(item)
      const plus=document.createElement('button');plus.className='cr-plus';plus.textContent='+';plus.title='Ajouter '+item.nom;plus.setAttribute('aria-label',plus.title)
      plus.onclick=()=>select(item,false,true)
      const cell=document.createElement('div');cell.className='cr-cell';cell.append(tile,plus);grid.append(cell)
    }
    if(!rows.length)grid.textContent='Aucun résultat.'
    $('.cr-pager span').title=rows.length>=100?'Recherche par nom pour retrouver les autres fichiers.':''
    btn('prev').disabled=s.page===0
    btn('next').disabled=(s.page+1)*filesPerPage>=rows.length
    $('.cr-pager span').textContent=rows.length?`${s.page+1} / ${Math.ceil(rows.length/filesPerPage)} · ${rows.length}${rows.length>=100?'+':''}`:'0'
  }
  async function load(){
    const n=++request
    const args={query:s.q,favoris:s.star}
    const [agent,atelier]=await Promise.all([tool('catalogue_agent',args),tool('catalogue',{...args,limit:100})])
    if(!active||n!==request)return
    const known=new Set(agent.map(i=>i.id))
    rows=[...agent,...atelier.filter(x=>!known.has(x.id))]
    for(const entry of rows){
      entry.nom=state.letterNames?.[entry.id]||entry.nom
      if(entry.id===state.source?.id)state.source.favori=entry.favori
    }
    favoriteUI()
    page()
    if(!state.source&&rows.length)select(rows[0],true)
  }
  function numbers(){
    for(const node of all('input[type=number][data-k]')){
      if(node.closest('.cr-cards')&&s.layout!=='cards'||node.closest('.cr-single')&&s.layout==='cards')continue
      if(!node.value||!node.checkValidity())throw Error('Dimension invalide. Vérifie les bornes des champs numériques.')
    }
    return {support_largeur_mm:s.w,support_hauteur_mm:s.h,marge_mm:s.m}
  }
  function source(){
    if(!state.source)throw Error('Choisis un dessin dans la bibliothèque.')
    return state.source.id
  }
  function download(path,label){
    const link=document.createElement('a')
    link.href='/api/download?path='+encodeURIComponent(path)
    link.textContent=label;link.download=''
    $('#cr-download').replaceChildren(link)
    $('#exportPanel').open=true
  }
  async function task(fn){
    if(busy)return
    busy=true;el.setAttribute('aria-busy','true')
    const rev=revision
    say('Calcul en cours…')
    try{await fn(()=>active&&revision===rev)}
    catch(e){if(active){say(e.message,true);toast(e.message)}}
    finally{busy=false;el.removeAttribute('aria-busy')}
  }
  async function validate(){
    await task(async current=>{
      const z=numbers()
      ctx.media.configure(s)
      if(s.type==='decoupe'||s.layout==='cards'){
        await ctx.media.check()
        if(!current())return
      }
      if(s.type==='decoupe'&&s.layout!=='cards'){
        say('Optimisation du gabarit…')
        const result=await ctx.cut({...z,composition:composition()})
        if(!current())return
        state.validation=result
        draw()
        say(fmt(result.mesures.apres.traits)+' traits · Trajets à vide réduits de '+fmt(result.mesures.gain_vide_pct)+' % · Découpe en aperçu uniquement.')
        return
      }
      if(s.layout==='cards'){
        const cards=s.layout==='cards'
        if(!cards&&!picture?.naturalWidth)throw Error('Attends le chargement du motif.')
        const w=s.width,h=cards?0:w*picture.naturalHeight/picture.naturalWidth
        const plan=await tool('perimetre_gravure',{...z,mode:s.type,largeur_mm:cards?s.cardW:s.rotation%180?h:w,hauteur_mm:cards?s.cardH:s.rotation%180?w:h,nombre:cards?s.amount:1,ecart_mm:cards?s.gap:5})
        if(!current())return
        gridPlan=plan;draw();say(`${plan.objets.length} emplacement(s) dans les marges. ${plan.essai}. Aperçu uniquement.`)
        return
      }
      const plan={...z,composition:composition(),id:source(),largeur_mm:s.width,profil:s.type==='dessin'?'papier_feutre':'plexi_scotch',rotation:s.rotation,miroir:s.mirror}
      if(state.plan&&(state.validation?.panneau_disponible||(s.type==='gravure'&&state.validation?.gravure_disponible))&&JSON.stringify(state.plan)===JSON.stringify(plan)&&state.validation.speed===(s.type==='gravure'?(s.gravSpeed??1):s.speed)){
        await ctx.navigate('suivi')
        return
      }
      say('Optimisation des déplacements et vérification des marges…')
      const result=await tool('valider_travail',plan)
      if(!current())return
      if(s.type==='dessin'&&!result.vitesses_feutre?.includes(s.speed))throw Error('Pilote précédent encore chargé. Actualise l’atelier après sa mise à jour.')
      result.speed=s.type==='gravure'?(s.gravSpeed??1):s.speed
      result.traits??=result.mesures?.apres?.traits
      if(result.geometrie_ok&&!result.blocage)result.drawingDuration=estimateDrawing(result,s.type==='gravure'?(s.gravPasses??1):1)
      state.validation=result
      showEstimate()
      draw()
      if(!result.geometrie_ok||result.blocage){say(result.blocage||'Le tracé dépasse la zone utile.',true);return}
      if(s.type==='gravure'){
        state.plan=plan
        state.preview=board.cloneNode(true)
        await ctx.navigate('suivi')
        return
      }
      const ready=result.panneau_disponible&&s.type==='dessin'
      state.plan=ready?plan:null
      if(ready){
        state.preview=board.cloneNode(true)
        await ctx.navigate('suivi')
        return
      }
      const gain=result.mesures?.gain_vide_pct
      const summary=[s.type==='dessin'?'Plan vérifié hors ligne':'Aperçu de gravure uniquement']
      if(result.traits)summary.push(fmt(result.traits)+' traits au total')
      if(Number.isFinite(gain))summary.push('Trajets à vide réduits de '+fmt(gain)+' %')
      if(result.points_isoles)summary.push(fmt(result.points_isoles)+' détails écartés au pas de 0,05 mm')
      if(s.type==='dessin'&&!ready)summary.push('Vérifie la connexion USB puis revérifie le plan')
      say(summary.join(' · '))
    })
  }
  async function run(action){
    if(action==='validate'&&!busy)return validate()
    if(action==='snap'){s.snap=!s.snap;activeGuides=[];sync();draw();ctx.save?.();return}
    if(action==='prev'||action==='next'){s.page+=action==='prev'?-1:1;page();return}
    if(action==='letter'){dialog.showModal();return}
    if(action==='close'){dialog.close();return}
    if(action==='favorites'){s.star=!s.star;s.page=0;sync();return load()}
    if(['single','cards','a4','bed'].includes(action)){
      reset()
      if(action==='single'||action==='cards')s.layout=action
      else {s.w=action==='a4'?210:305;s.h=action==='a4'?297:305}
      sync();draw();return
    }
    if(action==='import'){
      const added=await ctx.importFiles()
      if(added?.length&&active){
        s.q=$('#cr-search').value='';s.star=false;s.page=0
        select(added[0]);await load()
      }
      return
    }
    if(action==='star'){
      const item=state.source
      if(!item)return
      const result=await tool('catalogue_favori',{id:item.id})
      item.favori=result.favori;favoriteUI();await load();return
    }
    if(action==='analyse'){
      if(/\.(svg|json)$/i.test(source()))throw Error('Cette source est déjà vectorielle. Choisis une photo pour l’analyse.')
      await task(async current=>{
        numbers()
        const info=await tool('analyser_image',{id:source(),largeur_mm:s.width,pointe_mm:s.pen})
        if(current())say(`${info.category} · ${fmt(info.width_mm)} × ${fmt(info.height_mm)} mm · densité à risque ${fmt(info.risk_dense_pct)} % · seuil ${info.threshold}`)
      })
      return
    }
    if(action==='svg'||action==='json')await task(async current=>{
      if(s.type==='decoupe')throw Error('Découpe en aperçu uniquement.')
      const result=await tool('valider_travail',{...numbers(),id:source(),largeur_mm:s.width,miroir:s.mirror,rotation:s.rotation,profil:s.type==='dessin'?'papier_feutre':'plexi_scotch',composition:composition(),vectorisation:s.mode,format_sortie:action})
      if(!current())return
      download(result.path,'Télécharger le fichier '+action.toUpperCase())
      const metrics=result.mesures
      say(`Export · ${fmt(metrics.avant.traits)} → ${fmt(metrics.apres.traits)} traits · ${sheet.items.length} motif(s) aux coordonnées choisies`)
    })
  }
  el.addEventListener('click',event=>{
    const action=event.target.closest('button')?.dataset.action
    if(action)run(action).catch(e=>{say(e.message,true);toast(e.message)})
  })
  el.addEventListener('input',event=>{
    const x=event.target,key=x.dataset.k||x.dataset.slider
    if(!key)return
    reset()
    s[key]=x.type==='checkbox'?x.checked:(['number','range'].includes(x.type)||['rotation','speed'].includes(key)?Number(x.value):x.value)
    if(x.dataset.slider)$('[data-k="'+key+'"]').value=x.value
    if(x.type==='number')$('[data-slider="'+key+'"]').value=x.value

    if(key==='type')sync()
    draw()
  })
  $('#cr-search').value=s.q
  $('#cr-search').oninput=e=>{
    s.q=e.target.value;s.page=0;request++;clearTimeout(timer)
    timer=setTimeout(()=>load().catch(e=>toast(e.message)),270)
  }
  const form=$('form'),fields=form.elements
  form.oninput=()=>{
    const stencil=fields.pochoir.checked
    fields.police.disabled=stencil
    const sample=$('#cr-sample')
    sample.textContent=stencil?fields.texte.value.toUpperCase():fields.texte.value
    sample.style.fontFamily=stencil?'Stencil':fields.police.value
  }
  form.oninput()
  form.onsubmit=async event=>{
    event.preventDefault()
    const submit=form.querySelector('button[type="submit"]')
    submit.disabled=true;$('output').textContent='Préparation des contours…'
    try{
      const data=await tool('lettrage',{texte:fields.texte.value,police:fields.police.value,hauteur_mm:Number(fields.hauteur.value),angle:Number(fields.angle.value),pochoir:fields.pochoir.checked})
      await tool('catalogue_importer',{path:data.svg})
      if(!active)return
      s.star=false;s.page=0;s.q=$('#cr-search').value=''
      const id=data.svg.toLowerCase(),nom=fields.texte.value+' · '+data.info.font+'.svg'
      await tool('catalogue_annoter',{id,notes:nom,tags:'lettrage'})
      state.letterNames??={}
      state.letterNames[id]=nom
      s.width=Math.max(1,Math.min(285,Math.round(data.info.width*10)/10))
      s.rotation=0;s.mirror=false
      select({id,nom});dialog.close()
      $('output').textContent=''
      download(data.svg,'Télécharger le lettrage SVG')
      await load()
    }catch(e){$('output').textContent=e.message}
    finally{submit.disabled=false}
  }
  showEstimate()
  for(const a of sheet.items)if(a.method===undefined)a.method='original'
  if(sheet.items.length){
    sheet.index=Math.max(0,Math.min(sheet.index||0,sheet.items.length-1))
    const cur=current()
    if(cur){
      if(cur.width!=null)s.width=cur.width
      if(cur.rotation!=null)s.rotation=cur.rotation
      if(cur.mirror!=null)s.mirror=cur.mirror
      if(!state.source&&cur.item)state.source=cur.item
    }
  }
  sync()
  if(state.reopenPath){
    const path=state.reopenPath;delete state.reopenPath
    reset()
    state.source=null;sheet.items=[];sheet.index=0
    try{
      await tool('catalogue_importer',{path})
      if(!active||!el.isConnected)return
      s.q=$('#cr-search').value='';s.star=false;s.page=0
      select({id:path.toLowerCase(),nom:baseName(path)})
    }catch(error){toast(error.message)}
  }else if(state.source)select(state.source,true)
  load().catch(e=>{grid.textContent='Bibliothèque indisponible.';say(e.message,true)})
  return ()=>{active=false;clearTimeout(delayed);clearTimeout(timer);request++;dialog.close()}
}
