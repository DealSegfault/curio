"""Fiches opérateur et placement hors ligne. Aucun pilote de mouvement."""
from contextlib import closing
import math,sqlite3,json,time
from pathlib import Path
from atelier_dot import zone
PLAGES={"pression":(1,33),"vitesse":(1,30),"profondeur":(1,10),"passes":(1,10)}
MODES=("dessin","gravure","decoupe")
TESTS={"dessin":"Trait témoin sur chute du même papier","gravure":"Rectangle et triangle sur chute du même matériau","decoupe":"Coupe d’essai, carré extérieur et triangle intérieur sur chute"}
def meuble(mode,largeur_mm,hauteur_mm,nombre,support_largeur_mm,support_hauteur_mm,ecart_mm=5,marge_mm=10,ox_mm=0,oy_mm=0):
    if mode not in MODES or type(nombre)!=int or not 1<=nombre<=100 or not all(math.isfinite(a) and a>0 for a in (largeur_mm,hauteur_mm,ecart_mm)):raise ValueError("Format, espacement ou quantité invalide")
    profil="papier_feutre" if mode=="dessin" else "plexi_scotch"
    if mode=="decoupe":
        from support import placement
        if marge_mm<10:raise ValueError("Marge inférieure à 10 mm")
        placement(support_largeur_mm,support_hauteur_mm,marge_mm,ox_mm,oy_mm)
        l,t,r,b=ox_mm+marge_mm,oy_mm+marge_mm,ox_mm+support_largeur_mm-marge_mm,oy_mm+support_hauteur_mm-marge_mm
    else:l,t,r,b=zone(profil,support_largeur_mm,support_hauteur_mm,ox_mm,oy_mm,marge_mm)["zone_mm"]
    w,h,g=largeur_mm,hauteur_mm,ecart_mm
    choices=[]
    for cols in range(1,nombre+1):
        rows=math.ceil(nombre/cols)
        W,H=cols*w+(cols-1)*g,rows*h+(rows-1)*g
        if W<=r-l and H<=b-t: choices.append((W*H,cols,W,H))
    if not choices:raise ValueError("Objets hors zone. Réduire la quantité ou les dimensions.")
    _,cols,W,H=min(choices)
    x,y=(l+r-W)/2,(t+b-H)/2
    boxes=[]
    for i in range(nombre):
        X,Y=x+(i%cols)*(w+g),y+(i//cols)*(h+g)
        boxes.append([X,Y,X+w,Y+h])
    return dict(mode=mode,zone=[l,t,r,b],perimetre_global=[x,y,x+W,y+H],objets=boxes,essai=TESTS[mode],mouvement=False,qualification_physique=False)
def base(m):
    folder=m.ROOT if m.ROOT.name=="Atelier-Voix-Simulation" else m.DATA
    db=sqlite3.connect(folder/"essais.sqlite")
    db.row_factory=sqlite3.Row
    db.execute("""CREATE TABLE IF NOT EXISTS essais(id INTEGER PRIMARY KEY,date TEXT DEFAULT CURRENT_TIMESTAMP,mode TEXT,matiere TEXT,outil TEXT,fixation TEXT,pression REAL,vitesse REAL,profondeur REAL,passes INTEGER,note INTEGER,conforme INTEGER,hauteur_declaree INTEGER,commentaire TEXT)""")
    return db
def ajouter(m,mode,matiere,outil,fixation,pression,vitesse,passes,note,conforme,hauteur_declaree,commentaire="",profondeur=None):
    if mode not in MODES or not all(x.strip() for x in (matiere,outil,fixation)) or not all(math.isfinite(x) and x>0 for x in (pression,vitesse)) or type(passes)!=int or passes<1 or type(note)!=int or not 1<=note<=5:raise ValueError("Compléter le profil et les réglages, note de 1 à 5")
    for key,value in (("pression",pression),("vitesse",vitesse),("passes",passes),("profondeur",profondeur)):
        if key=="profondeur" and mode!="decoupe":continue
        lo,hi=PLAGES[key]
        if type(value) not in (int,float) or not lo<=value<=hi or value!=int(value):raise ValueError(f"{key} entre {lo} et {hi}, en nombres entiers")
    if mode=="decoupe":
        if profondeur is None or not math.isfinite(profondeur) or profondeur<0:raise ValueError("Indiquer le cran de lame")
    elif profondeur is not None:raise ValueError("Profondeur de lame réservée à la découpe")
    with closing(base(m)) as c, c:
        i=c.execute("INSERT INTO essais(mode,matiere,outil,fixation,pression,vitesse,profondeur,passes,note,conforme,hauteur_declaree,commentaire) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",(mode,matiere.strip(),outil.strip(),fixation.strip(),pression,vitesse,profondeur,passes,note,conforme,hauteur_declaree,commentaire)).lastrowid
    return dict(id=i,envoi=False)
def bilan(m,mode,matiere,outil,fixation):
    with closing(base(m)) as c, c:
        rows=c.execute("""SELECT pression,vitesse,profondeur,passes,count(*) n,sum(conforme) reussis,round(avg(note),2) qualite FROM essais WHERE mode=? AND matiere=? AND outil=? AND fixation=? GROUP BY pression,vitesse,profondeur,passes ORDER BY avg(conforme) DESC,avg(note) DESC,count(*) DESC""",(mode,matiere.strip(),outil.strip(),fixation.strip()))
        return dict(resultats=[dict(r) for r in rows],source="Retours opérateur uniquement. Pas de réglage automatique.")
def installer(m):
    m.tool("observations_hauteur","Dernières observations manuelles du tableau, jamais des autorisations ni des mesures numériques.")(lambda:observations(m))
    S,N,B=m.S,m.N,m.B
    mode={"type":"string","enum":list(MODES)}
    I={"type":"integer"}
    p=dict(mode=mode,largeur_mm=N,hauteur_mm=N,nombre=I,support_largeur_mm=N,support_hauteur_mm=N,ecart_mm=N,marge_mm=N,ox_mm=N,oy_mm=N)
    m.tool("perimetre_gravure","Aperçu XY en mm, objets identiques non tournés. Dessin feutre, gravure plexi scotché ou découpe. Aucun mouvement.",p,list(p)[:6])(meuble)
    a=dict(mode=mode,matiere=S,outil=S,fixation=S)
    m.tool("bilan_reglages","Compare uniquement les essais du même profil. Préciser épaisseur dans matière.",a,list(a))(lambda **k:bilan(m,**k))
    p=dict(a,pression=N,vitesse=N,passes=I,note=I,conforme=B,hauteur_declaree=B,commentaire=S,profondeur=N)
    for k,(lo,hi) in PLAGES.items():p[k]=dict(type="integer",minimum=lo,maximum=hi)
    m.tool("noter_essai","Enregistre un retour opérateur explicite, note 1 à 5, profondeur en crans seulement pour découpe. Aucun envoi.",p,list(p)[:10])(lambda **k:ajouter(m,**k))
def historique_hauteur(m):
    c=base(m)
    c.execute("CREATE TABLE IF NOT EXISTS hauteur(id INTEGER PRIMARY KEY,utc TEXT DEFAULT CURRENT_TIMESTAMP,mode TEXT,matiere TEXT,outil TEXT,fixation TEXT,avant TEXT,apres TEXT,verification_manuelle INTEGER)")
    return c
def observer(m,*args):
    with closing(historique_hauteur(m)) as c, c:
        c.execute("INSERT INTO hauteur(mode,matiere,outil,fixation,avant,apres,verification_manuelle) VALUES(?,?,?,?,?,?,?)",args)
def observations(m):
    with closing(historique_hauteur(m)) as c, c:
        return [dict(r) for r in c.execute("SELECT * FROM hauteur ORDER BY id DESC LIMIT 10")]
