import subprocess,sys,json,uuid,tempfile,os
tmp=tempfile.TemporaryDirectory()
env={**os.environ,"LOCALAPPDATA":tmp.name,"CURIO_AGENDA_DIR":tmp.name,"CURIO_USB_OPT_IN":"0"}
p=subprocess.Popen([sys.executable,"mcp_curio.py"],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,encoding="utf-8",env=env)
i=0
def request(method,params={}):
 global i
 i+=1;p.stdin.write(json.dumps(dict(jsonrpc="2.0",id=i,method=method,params=params),ensure_ascii=False)+"\n");p.stdin.flush()
 r=json.loads(p.stdout.readline());return r["result"]
def call(name,args={}):
 r=request("tools/call",dict(name=name,arguments=args));assert not r.get("isError"),r
 return json.loads(r["content"][0]["text"])
def event():return str(uuid.uuid4())
try:
 assert request("initialize")["serverInfo"]["name"]=="curio-harnais"
 assert len(request("tools/list")["tools"])>=10
 items=call("catalogue",{"limit":100});assert items
 id=next(x["id"] for x in items if x["nom"].lower().endswith(".png"))
 a=call("plan_atelier",dict(id=id,largeur_mm=25,support_largeur_mm=210,support_hauteur_mm=297,marge_mm=10,x_mm=15,y_mm=15))
 assert "validation" in a
 from pathlib import Path
 f=Path(tmp.name)/"test.svg";f.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="10mm" height="10mm" viewBox="0 0 10 10"><path d="M1 1L9 1L9 9L1 9Z" fill="none" stroke="black"/></svg>')
 assert call("catalogue_importer",{"path":str(f)})["ajoute"]
 sid=call("catalogue_agent",{"query":"test.svg"})[0]["id"]
 assert call("catalogue_favori",{"id":sid})["favori"]
 assert call("catalogue_agent",{"favoris":True,"query":"test.svg"})
 assert Path(call("image_apercu",{"id":sid})["path"]).is_file()
 export=call("preparer_export",dict(id=sid,largeur_mm=25,support_largeur_mm=210,support_hauteur_mm=297,marge_mm=10,mode="axe",rotation=90,miroir=True,ajuster=True,format="svg"))
 assert Path(export["path"]).is_file() and export["validation"]["ok"]
 letter=call("lettrage",dict(texte="A",police="Arial",hauteur_mm=10,angle=0,pochoir=False))
 assert Path(letter["svg"]).is_file()
 assert "manquants" in call("preparer",{"mode":"coupe","evenement":event()})["resultat"]
 for o in ("origine vérifiée","feuille immobilisée","épaisseur vérifiée","lame trois verrouillée"):call("controle",dict(observation=o,evenement=event()))
 r=call("preparer",dict(mode="coupe",evenement=event()))
 code=r["resultat"].split("confirmer ")[-1].rstrip(".")
 assert not call("lancer_simulation",dict(code=code,evenement=event()))["envoi_physique"]
 args=dict(source="répétition test local",observation="Test de déduplication isolé de validation "+event(),categorie="limite")
 good=call("ingerer_observation",args)
 assert not call("ingerer_observation",args)["ajoute"]
 assert good["ajoute"]
 fb=dict(source="test",probleme="erreur simulée",proposition="invalider",critere_regression="test de rejet")
 assert call("feedback_atelier",fb)["ajoute"]
 assert not call("feedback_atelier",fb)["ajoute"]
 assert call("feedback_liste")[0]["critere"]=="test de rejet"
 print("MCP initialise, discovery, catalogue reel, plan atelier reel, preflight, confirmation simulation : OK")
finally:
 p.stdin.close();p.wait();tmp.cleanup()





