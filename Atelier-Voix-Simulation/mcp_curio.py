import json,sys,os,time,uuid,sqlite3,hashlib,math
from pathlib import Path
from voix import Atelier,norm
ROOT=Path(__file__).parent
DATA=Path(os.environ["LOCALAPPDATA"])/"AtelierCurioVoix";DATA.mkdir(exist_ok=True)
PROD=Path(r"C:\Users\jemih\Documents\Codex\2026-12-26\new-chat-2\Atelier-Curio-v0.9")
sys.path.insert(0,str(PROD))
A=Atelier(DATA/"simulation.jsonl")
from usb_guard import USBGuard
USB=USBGuard(ROOT/"usb-exclusive.sqlite")
def invalider_panneaux():
 # Production: shared across Windows app containers + legacy marker.
 if not USB.enabled:return
 for base in (ROOT, DATA):
    (base/"annuler-panneau").touch()
TOOLS={}
def tool(name,description,props={},required=()):
 def register(fn):
    TOOLS[name]=({"name":name,"description":description,"inputSchema":{"type":"object","properties":props,"required":list(required),"additionalProperties":False}},fn)
    return fn
 return register
S={"type":"string"};N={"type":"number"};B={"type":"boolean"}
@tool("etat","Etat et presence Windows en un appel. Bluetooth reference ne prouve pas une connexion.")
def etat():
 if A.pending and not 0<=A.clock()-A.pending[2]<=60:A.pending=None
 from detection_curio import presence
 return {"windows":presence(),"connexion_confirmee":False,"hauteur_mesuree_mm":None,"gravure_disponible":False,"mode":"simulation","machine":None,"envoi_physique":False,"confirmation":bool(A.pending),"controles_operateur":sorted(A.checks)}
@tool("controle","Enregistre une observation opérateur, jamais télémétrie.",{"observation":{"type":"string","enum":["origine vérifiée","feuille immobilisée","épaisseur vérifiée","lame trois verrouillée","outil retiré","feuille déplacée","origine déplacée","profondeur modifiée","redémarrage","erreur USB","coupe partielle","coupe traversante","aucune coupe","décalage deux millimètres"]},"evenement":S},["observation","evenement"])
def controle(observation,evenement):
 cut_witness.cancel()
 if observation in ("outil retiré","feuille déplacée","origine déplacée","profondeur modifiée","redémarrage","erreur USB","décalage deux millimètres"):invalider_panneaux()
 invalider_plan();USB.cancel()
 return {"resultat":A.accept(observation,evenement)}
@tool("preparer","Prépare seulement le carré témoin fixe. Ne déplace pas la machine.",{"mode":{"type":"string","enum":["repérage","coupe"]},"evenement":S},["mode","evenement"])
def preparer(mode,evenement):
 if mode not in ("repérage","coupe"):raise ValueError("Mode inconnu")
 return {"resultat":A.accept("carré à vide" if mode=="repérage" else "tester la coupe",evenement)}
@tool("lancer_simulation","Validation exacte par opérateur; calcule localement le trajet. Aucun envoi physique.",{"code":S,"evenement":S},["code","evenement"])
def lancer_simulation(code,evenement):return {"resultat":A.accept("confirmer "+code,evenement),"envoi_physique":False}
@tool("annuler","Annule les confirmations locales, ne remplace jamais l'arrêt physique.",{"evenement":S},["evenement"])
def annuler(evenement):
 cut_witness.cancel()
 invalider_panneaux()
 invalider_plan();USB.cancel();return {"resultat":A.accept("pause",evenement)}
@tool("catalogue","Recherche lecture seule dans le véritable catalogue Atelier v0.9.",{"query":S,"limit":{"type":"integer","minimum":1,"maximum":100},"favoris":B,"recents":B},[])
def catalogue(query="",limit=20,favoris=False,recents=False):
 from catalog import Catalogue
 rows=Catalogue(PROD/"Donnees"/"catalogue.json").search(query,favorites=favoris,recent=recents,order="Derniers imports")
 return [{"id":k,"nom":Path(r["path"]).name,"favori":r.get("favorite",False)} for k,r in rows[:max(1,min(100,limit))]]
def source(id):
 from catalog import Catalogue
 rows=Catalogue(PROD/"Donnees"/"catalogue.json").items; row=rows.get(id) or catalogue_stage().items[id]
 return Path(row["path"])
@tool("plan_atelier","Calcule le plan existant de l'Atelier et valide les marges, hors ligne; aucune exécution.",{"id":S,"largeur_mm":N,"support_largeur_mm":N,"support_hauteur_mm":N,"marge_mm":N,"x_mm":N,"y_mm":N},["id","largeur_mm","support_largeur_mm","support_hauteur_mm","marge_mm","x_mm","y_mm"])
def plan_atelier(id,largeur_mm,support_largeur_mm,support_hauteur_mm,marge_mm,x_mm,y_mm):
 from plan import prepare_job
 from support import placement,validate
 job=prepare_job(source(id),width=largeur_mm,dx=x_mm,dy=y_mm,budget=1)
 support=placement(support_largeur_mm,support_hauteur_mm,marge_mm)
 return {"validation":validate(job,support),"mesures":job["mesures"],"source":job["source"],"mode":"hors ligne"}
@tool("apercu","Aperçu de placement: bornes du plan Atelier, non mouvement; mêmes paramètres que plan_atelier.",TOOLS["plan_atelier"][0]["inputSchema"]["properties"],TOOLS["plan_atelier"][0]["inputSchema"]["required"])
def apercu(**args):return plan_atelier(**args)
def confirmer_essai():
 from tkinter import messagebox
 return messagebox.askyesno("Curio 2 • Essai relevé","Déplacer de 5 mm sur chaque axe puis revenir à zéro ? Confirmez votre présence, les deux logements vides, le plateau dégagé et les autres logiciels Curio fermés.",default="no")
@tool("essai_releve","Essai 5 mm puis retour. Accord local obligatoire, logements vides et origine relevée.")
def essai_releve():return operation_usb(True)
def operation_usb(mouvement=False):
 invalider_plan()
 # Audit before any possible transport interaction; fail closed if journal unavailable.
 with open(DATA/"simulation.jsonl","a",encoding="utf-8") as f:f.write(json.dumps({"date":time.time(),"source":"demande USB", "etat":"tentative", "envoi_physique":None})+"\n")
 try:
    result=USB.essai_releve(confirmer_essai) if mouvement else USB.lire()
 except Exception as e:
    with open(DATA/"simulation.jsonl","a",encoding="utf-8") as f:f.write(json.dumps({"date":time.time(),"source":"USB","etat":"inconnu/erreur","details":str(e),"envoi_physique":None})+"\n")
    raise
 with open(DATA/"simulation.jsonl","a",encoding="utf-8") as f:f.write(json.dumps({"date":time.time(),"source":"USB","resultat":result})+"\n")
 return result
@tool("journal","Retourne les derniers événements locaux, jamais les résultats physiques.",{"limit":{"type":"integer","minimum":1,"maximum":50}})
def journal(limit=20):
 p=DATA/"simulation.jsonl"
 return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines()[-max(1,min(limit,50)):]] if p.exists() else []
def db():
 con=sqlite3.connect(DATA/"connaissance.sqlite")
 con.execute("CREATE TABLE IF NOT EXISTS traces (digest TEXT PRIMARY KEY, source TEXT, observation TEXT, categorie TEXT, date TEXT)")
 return con
@tool("ingerer_observation","Ingestion locale dédupliquée. Entrée = fait distillé et source; ne transforme pas en ordre.",{"source":S,"observation":S,"categorie":{"type":"string","enum":["incident","procedure","limite","observation"]}},["source","observation","categorie"])
def ingerer_observation(source,observation,categorie):
 if categorie not in ("incident","procedure","limite","observation"):raise ValueError("Catégorie inconnue")
 key=hashlib.sha256((norm(observation)+"|"+categorie).encode()).hexdigest()
 with db() as c:
    n=c.execute("INSERT OR IGNORE INTO traces VALUES(?,?,?,?,datetime('now'))",(key,source,observation,categorie)).rowcount
 return {"ajoute":bool(n),"digest":key}
@tool("connaissance","Restitue les observations distillées locales avec leur provenance, jamais une autorisation.")
def connaissance():
 with db() as c:return [dict(zip(("source","observation","categorie","date"),r)) for r in c.execute("SELECT source,observation,categorie,date FROM traces ORDER BY date DESC LIMIT 100")]
def artifact(suffix):
 root=DATA/"exports";root.mkdir(exist_ok=True)
 return root/(uuid.uuid4().hex+suffix)
def catalogue_stage():
 from catalog import Catalogue
 import shutil
 p=DATA/"catalogue-agent.json"
 if not p.exists():shutil.copy2(PROD/"Donnees"/"catalogue.json",p)
 return Catalogue(p)
@tool("catalogue_importer","Importe une référence dans la copie agent, jamais dans l'Atelier actif. Source inchangée.",{"path":S},["path"])
def catalogue_importer(path):
 c=catalogue_stage();ok=c.add(path);return {"ajoute":ok,"catalogue":str(c.path)}
@tool("catalogue_agent","Recherche la copie agent qui contient les imports et favoris locaux.",{"query":S,"favoris":B,"recents":B})
def catalogue_agent(query="",favoris=False,recents=False):
 return [{"id":k,"nom":Path(r["path"]).name,"favori":r.get("favorite",False)} for k,r in catalogue_stage().search(query,favorites=favoris,recent=recents,order="Derniers imports")[:100]]
@tool("catalogue_annoter","Modifie notes et tags uniquement dans la copie agent.",{"id":S,"notes":S,"tags":S},["id","notes","tags"])
def catalogue_annoter(id,notes,tags):
 c=catalogue_stage();c.annotate(id,notes,tags);return {"catalogue":str(c.path)}
@tool("catalogue_favori","Bascule favori uniquement dans la copie agent.",{"id":S},["id"])
def catalogue_favori(id):
 c=catalogue_stage();c.favorite(id);return {"favori":c.items[id]["favorite"]}
@tool("image_apercu","Aperçu bitmap local de la source catalogue.",{"id":S},["id"])
def image_apercu(id):
 from previews import make_preview
 dst=artifact(".png");make_preview(source(id)).save(dst);return {"path":str(dst)}
@tool("analyser_image","Analyse automatique existante, recommandations et métriques, aucun ordre.",{"id":S,"largeur_mm":N,"pointe_mm":N},["id","largeur_mm","pointe_mm"])
def analyser_image(id,largeur_mm,pointe_mm):
 from automatic import quick_analyze
 result=quick_analyze(source(id),largeur_mm,pointe_mm)
 return result
@tool("preparer_export","Préparation existante avec axe/contour, rotation, miroir, ajustement et export SVG/JSON. Pas de machine.",
 {"id":S,"largeur_mm":N,"support_largeur_mm":N,"support_hauteur_mm":N,"marge_mm":N,"mode":{"type":"string","enum":["axe","contour"]},"rotation":{"type":"integer","enum":[0,90,180,270]},"miroir":B,"ajuster":B,"format":{"type":"string","enum":["svg","json"]}},
 ["id","largeur_mm","support_largeur_mm","support_hauteur_mm","marge_mm","mode","rotation","miroir","ajuster","format"])
def preparer_export(id,largeur_mm,support_largeur_mm,support_hauteur_mm,marge_mm,mode,rotation,miroir,ajuster,format):
 from plan import prepare_job,write
 from support import placement,validate,auto_fit
 s=placement(support_largeur_mm,support_hauteur_mm,marge_mm)
 p=source(id);base=prepare_job(p,mode=mode,width=largeur_mm,keep_order=True,budget=1)
 bounds=validate(base,s)["bounds"];rot=rotation;scale=1
 if ajuster:rot,scale=auto_fit(bounds,s,rotation,1)
 center=(support_largeur_mm/2,support_hauteur_mm/2)
 j=prepare_job(p,mode=mode,width=largeur_mm,budget=1,mirror=miroir,rotation=rot,scale_factor=scale,center=center)
 j["support"]=s;j["placement"]=validate(j,s)
 if not j["placement"]["ok"]:raise ValueError("Placement hors marges, export bloqué.")
 dst=artifact("."+format);write(j,dst)
 return {"path":str(dst),"validation":j["placement"],"mesures":j["mesures"],"rotation":rot,"facteur":scale}
@tool("lettrage","Convertit texte en contours fermés SVG par Atelier; PNG aperçu.",{"texte":S,"police":S,"hauteur_mm":N,"angle":N,"pochoir":B},["texte","police","hauteur_mm","angle","pochoir"])
def lettrage(texte,police,hauteur_mm,angle,pochoir):
 from lettering import create,export_svg,FONTS
 FONTS.update({'Vivaldi':'VIVALDII.TTF','French Script MT':'FRSCRIPT.TTF','Gabriola':'Gabriola.ttf'})
 r=create(texte,police,hauteur_mm,angle,pochoir);svg=artifact(".svg");png=artifact(".png");export_svg(r,svg);r["preview"].save(png)
 return {"svg":str(svg),"apercu":str(png),"info":r["info"]}
@tool("feedback_atelier","Enregistre un problème observé et proposition sourcée; aucun déploiement automatique.",{"source":S,"probleme":S,"proposition":S,"critere_regression":S},["source","probleme","proposition","critere_regression"])
def feedback_atelier(source,probleme,proposition,critere_regression):
 with db() as c:
    c.execute("CREATE TABLE IF NOT EXISTS feedback (digest TEXT PRIMARY KEY, source TEXT, probleme TEXT, proposition TEXT, critere TEXT, date TEXT)")
    key=hashlib.sha256(norm(probleme).encode()).hexdigest()
    added=c.execute("INSERT OR IGNORE INTO feedback VALUES(?,?,?,?,?,datetime('now'))",(key,source,probleme,proposition,critere_regression)).rowcount
 return {"ajoute":bool(added),"id":key,"statut":"proposition seulement"}
@tool("feedback_liste","Liste les propositions non automatiquement appliquées.")
def feedback_liste():
 with db() as c:
    c.execute("CREATE TABLE IF NOT EXISTS feedback (digest TEXT PRIMARY KEY, source TEXT, probleme TEXT, proposition TEXT, critere TEXT, date TEXT)")
    return [dict(zip(("id","source","probleme","proposition","critere","date"),row)) for row in c.execute("SELECT * FROM feedback ORDER BY date DESC LIMIT 100")]
import atelier_dot
atelier_dot.installer(sys.modules[__name__])
import studio_media
studio_media.installer(sys.modules[__name__])
@tool("etat_atelier","Versions installées et disponibilité du tableau de bord et du carnet, sans connexion machine.")
def etat_atelier():
 return dict(interface_web=(ROOT.parent/"Atelier-Web/server.cjs").exists(),harnais="0.6.0",atelier="0.12" if "Atelier Curio 2 | 0.12" in (PROD/"atelier.py").read_text("utf8") else "inconnue",tableau=(ROOT/"tableau.py").is_file(),carnet=(ROOT/"essais.sqlite").is_file(),plages_carnet=fiches.PLAGES,outils=len(TOOLS),usb_autorise=USB.enabled)
import fiches
fiches.installer(sys.modules[__name__])
import agenda_curio as agenda
agenda.installer(sys.modules[__name__])
import pilotage
pilotage.installer(sys.modules[__name__])
import temoin_decoupe
temoin_decoupe.installer(sys.modules[__name__])
@tool("enregistrer_hauteur","Consigne deux lectures et la vérification manuelle déclarée. Aucune commande.",dict(mode=S,matiere=S,outil=S,fixation=S,avant=S,apres=S,verification=B),["mode","matiere","outil","fixation","avant","apres","verification"])
def enregistrer_hauteur(mode,matiere,outil,fixation,avant,apres,verification):
 if mode not in fiches.MODES or not matiere.strip():raise ValueError("Préciser le profil et le matériau")
 fiches.observer(sys.modules[__name__],mode,matiere,outil,fixation,avant,apres,verification)
 return dict(enregistre=True,epaisseur_mm=None)

def rpc(m):
 method=m.get("method");p=m.get("params",{});out={}
 if method=="initialize":out={"protocolVersion":"2024-11-05","capabilities":{"tools":{}},"serverInfo":{"name":"curio-harnais","version":"0.6.0"}}
 elif method=="ping":out={}
 elif method=="tools/list":out={"tools":[m for m,f in TOOLS.values()]}
 elif method=="tools/call":
    try:
      schema,fn=TOOLS[p["name"]]; args=p.get("arguments",{})
      if not isinstance(args,dict):raise ValueError("Arguments objet requis")
      for k in schema["inputSchema"]["required"]:
        if k not in args:raise ValueError("Argument manquant: "+k)
      for k,v in args.items():
        if k not in schema["inputSchema"]["properties"]:raise ValueError("Argument inconnu: "+k)
        spec=schema["inputSchema"]["properties"][k]
        types={"string":str,"integer":int,"number":(int,float),"boolean":bool}
        if not isinstance(v,types[spec["type"]]) or ("enum" in spec and v not in spec["enum"]):raise ValueError("Argument invalide: "+k)
        if spec["type"] in ("number","integer"):
          if isinstance(v,bool) or not math.isfinite(v):raise ValueError("Nombre fini requis: "+k)
          if ("minimum" in spec and v<spec["minimum"]) or ("maximum" in spec and v>spec["maximum"]):raise ValueError("Argument hors limites: "+k)
          if k in ("largeur_mm","support_largeur_mm","support_hauteur_mm","pointe_mm","hauteur_mm") and v<=0:raise ValueError("Dimension strictement positive requise: "+k)
          if k=="marge_mm" and v<10:raise ValueError("Minimum atelier 10 mm")
      val=fn(**args)
      if p["name"] in ("valider_travail","preparer_export","plan_atelier","analyser_image","lettrage","perimetre_gravure","essai_releve","ouvrir_panneau_feutre","lancer_simulation","catalogue_importer"):
          where=val.get("svg") or val.get("path") or args.get("id") or args.get("path") or p["name"]
          detail={k:v for k,v in args.items() if k not in ("code","evenement","id","path")}
          detail.update({k:v for k,v in val.items() if k in ("trajet","geometrie_ok","perimetre_global","traits","blocage","validation")})
          labels={"valider_travail":"Vérification du plan","preparer_export":"Export","plan_atelier":"Plan de travail","analyser_image":"Analyse","lettrage":"Lettrage","perimetre_gravure":"Périmètre","essai_releve":"Essai relevé","ouvrir_panneau_feutre":"Ouverture feutre","lancer_simulation":"Simulation","catalogue_importer":"Import"}
          if p["name"]!="catalogue_importer" or val.get("ajoute"):
              text=" · ".join(k.replace("_"," ").capitalize()+" "+str(v) for k,v in detail.items() if not isinstance(v,(list,dict)))
              if val.get("validation"):text+="\nMarges respectées : "+("oui" if val["validation"]["ok"] else "non")
              if val.get("perimetre_global"):text+="\nPérimètre en mm "+str(val["perimetre_global"])
              agenda.trace(labels[p["name"]],where,val,text)
      out={"content":[{"type":"text","text":json.dumps(val,ensure_ascii=False,default=str)}]}
    except Exception as e:out={"isError":True,"content":[{"type":"text","text":str(e)}]}
 else:return {"jsonrpc":"2.0","id":m.get("id"),"error":{"code":-32601,"message":"Unknown method"}}
 return {"jsonrpc":"2.0","id":m.get("id"),"result":out}
def cli_session(message):
 # CLI can persist simulation between agent turns. Physical operations require same MCP process and remain unavailable here.
 c=sqlite3.connect(DATA/"cli-session.sqlite",timeout=10)
 try:
    c.execute("CREATE TABLE IF NOT EXISTS simulation (id INTEGER PRIMARY KEY, payload TEXT)")
    c.execute("BEGIN IMMEDIATE")
    old=c.execute("SELECT payload FROM simulation WHERE id=1").fetchone()
    if old:
       x=json.loads(old[0])
       # Wall deadline, monotonic check and bounded session age. Never restore USB challenge.
       if 0<=time.time()-x["timestamp"]<=300 and time.monotonic()>=x["monotonic"]:
          A.session=x["session"];A.checks=set(x["checks"]);A.pending=x["pending"];A.seen=x["seen"]
    USB.enabled=False
    result=rpc(message)
    payload=dict(timestamp=time.time(),monotonic=time.monotonic(),session=A.session,checks=list(A.checks),pending=A.pending,seen=dict(list(A.seen.items())[-100:]))
    c.execute("INSERT OR REPLACE INTO simulation VALUES(1,?)",(json.dumps(payload),));c.commit();return result
 finally:c.close()
if __name__=="__main__":
 sys.stdin.reconfigure(encoding="utf-8")
 sys.stdout.reconfigure(encoding="utf-8")
 if len(sys.argv)>1:
    name=sys.argv[1]
    if name=="--request":message=json.loads(sys.stdin.readline())
    else:
       args=json.loads(sys.argv[2]) if len(sys.argv)>2 else {}
       message={"id":1,"method":"tools/call","params":{"name":name,"arguments":args}}
    print(json.dumps(cli_session(message),ensure_ascii=True))
 else:
    for line in sys.stdin:
      try:
        m=json.loads(line)
        if "id" in m:print(json.dumps(rpc(m),ensure_ascii=True),flush=True)
      except Exception:print(json.dumps({"jsonrpc":"2.0","id":None,"error":{"code":-32700,"message":"Invalid request"}}),flush=True)


