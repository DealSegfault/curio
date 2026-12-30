from pathlib import Path
src=Path("Atelier-Voix-Simulation")
p=src/"atelier_dot.py"
s=p.read_text("utf8").replace('out=dict(**z,geometrie_ok=ok,','out=dict(**z,mesures=job.get("mesures"),geometrie_ok=ok,')
s=s.replace('            out["traits"]=plan.count','''            import hashlib
            out["empreinte_plan"]=hashlib.sha256(repr(plan.paths).encode()).hexdigest()
            out["traits"]=plan.count''')
p.write_text(s,'utf8')
p=src/"mcp_curio.py"
s=p.read_text("utf8").replace('          agenda.trace("Dot • "+p["name"],where,val,json.dumps(detail,ensure_ascii=False,default=str))','''          labels={"valider_travail":"Vérification du plan","preparer_export":"Export","plan_atelier":"Plan de travail","analyser_image":"Analyse","lettrage":"Lettrage","perimetre_gravure":"Périmètre","essai_releve":"Essai relevé","ouvrir_panneau_feutre":"Ouverture feutre","lancer_simulation":"Simulation","catalogue_importer":"Import"}
          if p["name"]!="catalogue_importer" or val.get("ajoute"):
              text=" · ".join(k.replace("_"," ").capitalize()+" "+str(v) for k,v in detail.items() if not isinstance(v,(list,dict)))
              if val.get("validation"):text+="\\nMarges respectées : "+("oui" if val["validation"]["ok"] else "non")
              if val.get("perimetre_global"):text+="\\nPérimètre en mm "+str(val["perimetre_global"])
              agenda.trace(labels[p["name"]],where,val,text)''')
p.write_text(s,"utf8")
p=Path("Atelier-Web/public/app.js")
s=p.read_text('utf8').replace('fresh.traits!==state.validation.traits','!fresh.empreinte_plan||fresh.empreinte_plan!==state.validation.empreinte_plan||fresh.traits!==state.validation.traits')
s=s.replace("$('#fileName').textContent=d.source||''","$('#fileName').textContent=(d.source||'').split(/[\\\\/]/).pop()").replace("if(!root.isConnected)return\n  const d=live","if(!root.isConnected)return\n  const d=live")
p.write_text(s,'utf8')
