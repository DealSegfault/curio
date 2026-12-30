import json,sys,subprocess,tempfile,os,uuid
with tempfile.TemporaryDirectory() as tmp:
 env={**os.environ,"LOCALAPPDATA":tmp,"CURIO_USB_OPT_IN":"0","CURIO_AGENDA_DIR":tmp}
 def call(name,args={}):
    m=dict(jsonrpc="2.0",id=1,method="tools/call",params=dict(name=name,arguments=args))
    r=json.loads(subprocess.check_output([sys.executable,"mcp_curio.py","--request"],input=json.dumps(m,ensure_ascii=False)+"\n",encoding="utf-8",env=env))
    return r["result"]
 def event():return uuid.uuid4().hex
 for obs in ["origine vérifiée","feuille immobilisée","épaisseur vérifiée","lame trois verrouillée"]:
    assert not call("controle",dict(observation=obs,evenement=event())).get("isError")
 r=call("preparer",dict(mode="coupe",evenement=event()))
 code=json.loads(r["content"][0]["text"])["resultat"].split("confirmer ")[-1].rstrip(".")
 r=call("lancer_simulation",dict(code=code,evenement=event()))
 assert "calcul" in json.loads(r["content"][0]["text"])["resultat"]
 assert call("identifier_outils")["isError"]
 assert call("essai_releve")["isError"]
 print("CLI inter-processus persistante : confirmation simulation et USB bloqué")
