from pathlib import Path
p=Path('Atelier-Web/public/creation.js')
s=Path('Atelier-Voix-Simulation/sauvegarde-avant-0.7.0/creation.js').read_text('utf-8-sig')
s=s.replace('>Dessin</button>', '>Planche libre</button>').replace('      <div class="cr-mat">','''      <div class="cr-single cr-tools">
        <select id="which" aria-label="Motif actif"></select>
        <button data-action="copy">Dupliquer</button><button data-action="remove">Retirer</button>
        <div class="cr-xy"><label>X <input type="number" step=".1" id="posx"></label><label>Y <input type="number" step=".1" id="posy"></label><label>Écart <input type="number" step=".1" min="0" id="space"></label> mm</div>
        <button data-action="center">Centrer</button><button data-action="pack">Ranger</button>
      </div>
      <div class="cr-mat">''').replace('<div class="cr-grid"', '<small>Clic pour remplacer · ＋ pour ajouter à la feuille</small><div class="cr-grid"')
s=s.replace("          ${checkbox('adjust','Ajuster à la feuille pour l’export')}","").replace('Export centré sur la feuille avec marge uniforme.','Export aux positions de la planche libre.')
a=s.index('    if(!picture?.naturalWidth)return');b=s.index('  function favoriteUI',a)
s=s[:a]+'    paintSheet(svg,rect)\n  }\n'+Path('work/placement.js').read_text("utf-8-sig")+s[b:]
s=s.replace('function select(item,keep=false){','''function select(item,keep=false,add=false){
    if(add&&sheet.items.length>=40)return toast('40 motifs maximum.')
    if(add&&current()&&!current().ratio)return toast('Attends le chargement du motif.')
    if(!keep||!current()){
      const prev=current()
      if(add&&prev)sheet.index=sheet.items.length
      sheet.items[sheet.index]={item,width:s.width,rotation:s.rotation,mirror:s.mirror,x:!add?prev?.x:null,y:!add?prev?.y:null}
    }''')
s=s.replace('tile.onclick=()=>select(item);grid.append(tile)', '''tile.onclick=()=>select(item)
      const plus=document.createElement('button');plus.className='cr-plus';plus.textContent='+';plus.title='Ajouter '+item.nom;plus.setAttribute('aria-label',plus.title)
      plus.onclick=()=>select(item,false,true)
      const cell=document.createElement('div');cell.className='cr-cell';cell.append(tile,plus);grid.append(cell)''').replace('for(const tile of grid.children)','for(const tile of grid.querySelectorAll("[data-id]"))')
s=s.replace("      if(s.layout==='cards'||s.type==='decoupe'){","""      if(s.type==='decoupe'&&s.layout!=='cards'){
        composition();say('Gabarits dans la zone utile. Aperçu uniquement, sans ordre de découpe.');return
      }
      if(s.layout==='cards'){""")
s=s.replace('const plan={...z,id:source(),largeur_mm:s.width','const plan={...z,composition:composition(),id:source(),largeur_mm:s.width')
s=s.replace("const result=await tool('preparer_export',{...numbers(),id:source(),largeur_mm:s.width,miroir:s.mirror,rotation:s.rotation,mode:s.mode,ajuster:s.adjust,format:action})","""if(s.type==='decoupe')throw Error('Découpe en aperçu uniquement.')
      const result=await tool('valider_travail',{...numbers(),id:source(),largeur_mm:s.width,miroir:s.mirror,rotation:s.rotation,profil:s.type==='dessin'?'papier_feutre':'plexi_scotch',composition:composition(),vectorisation:s.mode,format_sortie:action})""")
s=s.replace('${result.rotation}° · échelle ${fmt(result.facteur*100)} %','${sheet.items.length} motif(s) aux coordonnées choisies')
s=s.replace("    state.source=null\n    try{","    state.source=null;sheet.items=[];sheet.index=0\n    try{")
p.write_text(s,'utf8')
