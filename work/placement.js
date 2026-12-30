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
      if(a===current()&&picture?.naturalWidth)a.ratio=picture.naturalHeight/picture.naturalWidth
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
    let ok=true
    for(const [i,a] of sheet.items.entries()){
      if(!a.ratio){ok=false;continue}
      const {x,y,w,h}=a,swap=a.rotation%180!==0,W=swap?h:w,H=swap?w:h
      const good=fits(a,sheet.items)
      ok=ok&&good
      svg('image',{href:preview(a.item.id),x:-W/2,y:-H/2,width:W,height:H,transform:'translate('+(x+w/2)+' '+(y+h/2)+') rotate('+a.rotation+') scale('+(a.mirror?-1:1)+' 1)'})
      const box=rect([x,y,x+w,y+h],good?(i===sheet.index?'cr-picked':'cr-outline'):'cr-outside')
      box.setAttribute('data-obj',i);box.style.pointerEvents='all';box.style.cursor='move'
    }
    const a=current()
    for(const k of ['x','y'])if(document.activeElement!==$('#pos'+k))$('#pos'+k).value=a[k]??''
    $('#space').value=sheet.gap
    $('#which').replaceChildren(...sheet.items.map((z,i)=>new Option((i+1)+' · '+short(z.item.nom),i,false,i===sheet.index)))
    if(!busy&&!state.validation)say(ok?'Glisse un motif ou règle X et Y depuis le coin supérieur gauche de la feuille.':'Vérifie les marges, la taille et l’écart entre les motifs.',!ok)
  }
  function composition(){
    if(!current()||sheet.items.some(a=>!a.ratio||!fits(a,sheet.items)))throw Error('Corrige les motifs en rouge avant de continuer.')
    return JSON.stringify({ecart:sheet.gap,objets:sheet.items.map(a=>({id:a.item.id,x:a.x,y:a.y,width:a.width,rotation:a.rotation,mirror:a.mirror}))})
  }
  let drag=null
  const point=e=>new DOMPoint(e.clientX,e.clientY).matrixTransform(board.getScreenCTM().inverse())
  board.onpointerdown=e=>{
    if(e.button!==0||e.target.dataset.obj==null)return
    const i=+e.target.dataset.obj,p=point(e),a=sheet.items[i]
    board.setPointerCapture(e.pointerId)
    if(i!==sheet.index)focusItem(i)
    drag={dx:p.x-a.x,dy:p.y-a.y,a}
  }
  board.onpointermove=e=>{
    if(!drag)return
    const p=point(e);reset();locate(drag.a,p.x-drag.dx,p.y-drag.dy);draw()
  }
  board.onlostpointercapture=board.onpointercancel=board.onpointerup=()=>drag=null
  $('#which').onchange=e=>focusItem(+e.target.value)
  for(const k of ['x','y'])$('#pos'+k).onchange=e=>{
    const a=current();if(!a)return
    reset();locate(a,k==='x'?+e.target.value:a.x,k==='y'?+e.target.value:a.y);e.target.value=a[k];draw()
  }
  $('#space').onchange=e=>{reset();sheet.gap=Math.min(305,Math.max(0,+e.target.value));draw()}
  btn('center').onclick=()=>{const a=current();if(!a?.ratio)return;reset();const [l,t,r,b]=bounds();locate(a,(l+r-a.w)/2,(t+b-a.h)/2);draw()}
  btn('pack').onclick=()=>{reset();const placed=[];for(const a of sheet.items){const copy={...a};if(!arrange(copy,placed)){toast('Placement automatique impossible. Réduis les motifs.');return}placed.push(copy)}sheet.items=placed;draw()}
  btn('copy').onclick=()=>{if(current()?.ratio)select(current().item,false,true)}
  btn('remove').onclick=()=>{
    if(!current())return
    reset();sheet.items.splice(sheet.index,1)
    if(sheet.items.length)focusItem(Math.max(0,sheet.index-1))
    else{state.source=null;picture=null;sheet.index=0;$('#which').replaceChildren();$('#cr-name').textContent='Choisis un dessin';draw()}
  }
