from pathlib import Path
src=Path("Atelier-Voix-Simulation")
p=src/"panneau_dot.py"
s=p.read_text("utf8").replace('    progress.flush()\n    def log','''    # One immutable geometry snapshot per run, separate from the small live messages.
    a,b,c,d=plan.box
    points=[(a,b),(c,b),(c,d),(a,d),(a,b)]
    paths=([points[:1]]+[points[i-1:i+1] for i in range(1,5)]) if operation=="perimetre" else plan.paths
    trace=m.ROOT/"parcours-dot.json"
    tmp=trace.with_suffix(".tmp")
    tmp.write_text(json.dumps(dict(id=progress.d["id"],box=plan.box,paths=paths),separators=(",",":")),encoding="utf8")
    os.replace(tmp,trace)
    progress.flush()
    def log''')
p.write_text(s,'utf8')
p=src/'atelier_dot.py'
s=p.read_text('utf8').replace('                pending.append(job)','                job["source"]=str(m.source(id))\n                pending.append(job)')
p.write_text(s,'utf8')
p=Path("Atelier-Web/server.cjs")
s=p.read_text("utf-8-sig").replace("  if(route==='/api/live'){", """  if(route==='/api/trace'){
    const id=url.searchParams.get('id')
    if(!/^[a-f0-9]{32}$/.test(id||''))return res.writeHead(400).end()
    const file=path.join(root,'parcours-dot.json')
    if(!fs.existsSync(file))return json(res,null)
    const trace=JSON.parse(await fs.promises.readFile(file,'utf8'))
    return json(res,trace.id===id?trace:null)
  }
  if(route==='/api/live'){""")
p.write_text(s,'utf8')
p=Path("Atelier-Web/public/index.html")
p.write_text(p.read_text("utf-8-sig").replace('<title>', '<link rel="icon" href="/mark.svg"><title>'),'utf8')
p=Path("Atelier-Web/public/app.js")
s=p.read_text("utf-8-sig").replace('<div class="spread"><p id="incident"', '''<section id="plot" class="sheet" hidden><div class="spread"><h2>Parcours du pilote</h2><small>Gris · prévu　 Vert · confirmé　 Cuivre · dernière étape</small></div><canvas id="path" width="1600" height="520" aria-label="Tracé prévu et éléments confirmés"></canvas><small>Schéma du plan, sans télémétrie continue de la pointe.</small></section>
 <div class="spread"><p id="incident"''').replace(" let busy=false\n function paint()", """ let busy=false,trace=null,seen='',lastCount=-1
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
 function paint()""").replace("  $('#stage').textContent=", "  plot(d)\n  $('#stage').textContent=")
p.write_text(s,'utf8')
