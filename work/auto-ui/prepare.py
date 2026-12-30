from pathlib import Path
root=Path('work/auto-ui')
p=root/'creation.js'
s=p.read_text('utf8')
s=s.replace('      <div id="penSpeed">','''      <section id="tracePanel" hidden><div class="cr-line"><strong>Tracé</strong><small id="traceInfo" role="status"></small></div><div id="traceOptions"></div></section>
      <div id="penSpeed">''').replace('      <p id="cr-hint">','''      <div id="setupInfo" class="cr-single"></div>
      <p id="cr-hint">''')
s=s.replace('  function reset(){',(root/'methods.txt').read_text('utf8')+'\n  function reset(){')
s=s.replace('    el.dataset.layout=s.layout', '''    el.dataset.layout=s.layout
    $('#setupInfo').textContent='Avant démarrage · '+(s.type==='gravure'?'Plaque fixée · Hauteur du média':'Électrostatique · Hauteur du média')''')
s=s.replace("    board.replaceChildren()", """    board.replaceChildren()
    if(!current()||s.layout==='cards'){panel.hidden=true;btn('validate').disabled=false}""")
s=s.replace('      if(a===current()&&picture?.naturalWidth)a.ratio=picture.naturalHeight/picture.naturalWidth', '''      const info=cache.get(keyOf(a))
      if(info){
        const row=option(a)||info.rows.find(r=>r.key===info.recommended)||info.rows[0]
        a.method=row.key
        a.ratio=row.ratio
      }else if(!a.ratio&&a===current()&&picture?.naturalWidth)a.ratio=picture.naturalHeight/picture.naturalWidth''')
s=s.replace("    let ok=true", "    analyzeSheet()\n    let ok=true")
s=s.replace("href:preview(a.item.id),x:", "href:option(a)?'data:image/png;base64,'+option(a).image:preview(a.item.id),preserveAspectRatio:'none',x:")
s=s.replace("    return JSON.stringify({ecart:", """    if(sheet.items.some(a=>!option(a)))throw Error('Attends la fin de l’analyse des motifs avant de continuer.')
    return JSON.stringify({ecart:""").replace('id:a.item.id,x:a.x','id:a.item.id,methode:a.method,pointe:s.pen,x:a.x')
s=s.replace('      sheet.items[sheet.index]={item,width:', '      sheet.items[sheet.index]={item,method:add&&prev?.item.id===item.id?prev.method:null,width:')
s=s.replace('    if(!keep){reset();', '    if(!keep){reset();')
s=s.replace('      const result=await tool(\'valider_travail\',plan)', '''      say('Optimisation des déplacements et vérification des marges…')
      const result=await tool('valider_travail',plan)''')
s=s.replace('      say((result.points_isoles?', '''      const gain=result.mesures?.gain_vide_pct
      say((Number.isFinite(gain)?'Trajets à vide réduits de '+fmt(gain)+' % · ':'')+(result.points_isoles?''')
s=s.replace('  sync()\n  if(state.reopenPath)',"""  for(const a of sheet.items)if(a.method===undefined)a.method='original'
  sync()
  if(state.reopenPath)""")
s=s.replace('active=false;clearTimeout(timer);','active=false;clearTimeout(delayed);clearTimeout(timer);')
s=s.replace('      if(s.type===\'decoupe\'&&s.layout!==\'cards\'){\n        composition();say(\'Gabarits dans la zone utile. Aperçu uniquement, sans ordre de découpe.\');return\n      }',"""      if(s.type==='decoupe'&&s.layout!=='cards'){
        composition();say('Gabarits dans la zone utile. Électrostatique et hauteur à vérifier avant découpe. Aperçu uniquement.');return
      }""")
s=s.replace("          ${choice('mode','Vectorisation pour export',[['axe','Tracé médian'],['contour','Contours']])}",'').replace('Export aux positions de la planche libre. Le plan feutre est validé séparément, en tracé médian.','Export du tracé choisi pour chaque motif, aux positions de la planche.')
p.write_text(s,'utf8')
p=root/'app.js'
s=p.read_text('utf8').replace('atelier-feutre','atelier-traces').replace('ctx={tool,toast,','ctx={tool,traces:args=>post("traces",args),toast,')
s=s.replace(' <div class="row">${Object.entries(op)', ''' <div id="setupChecks" class="stack">
 <label><input id="electroOk" type="checkbox"> J’ai vérifié le maintien électrostatique du papier.</label>
 <label><input id="mediaOk" type="checkbox"> J’ai lancé la détection d’épaisseur pour ce montage et vérifié la fin de la mesure.</label>
 <small>Confirmation manuelle. L’Atelier ne reçoit pas la hauteur du média.</small></div>
 <div class="row">${Object.entries(op)''')
s=s.replace(' const plan=state.plan,ready=', ''' const setupOk=()=>$('#electroOk').checked&&$('#mediaOk').checked
 $('#setupChecks').onchange=()=>paint()
 const plan=state.plan,ready=''')
s=s.replace('b.disabled=busy||!state.plan','b.disabled=busy||!setupOk()||!state.plan').replace('if(!state.plan||busy)return','if(!state.plan||busy||!setupOk())return').replace('if(!root.isConnected||state.plan!==plan','if(!root.isConnected||!setupOk()||state.plan!==plan')
p.write_text(s,'utf8')
