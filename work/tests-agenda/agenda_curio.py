"""Journal local, lecture des sources existantes et notes de reprise. Aucun pilote."""
from pathlib import Path
from datetime import datetime,date,timedelta
from contextlib import closing
import json,sqlite3,os,time,calendar,logging
ROOT=Path(os.environ.get("CURIO_AGENDA_DIR",r"D:\Curio2-REA-Diagnostic\Atelier-Voix-Simulation"))
PROD=Path(__file__).parent
OUT=PROD.parent/"outputs"
DB=ROOT/"agenda.sqlite"
def connect():
    db=sqlite3.connect(DB,timeout=2)
    db.row_factory=sqlite3.Row
    db.executescript("""CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY,stamp TEXT,kind TEXT,title TEXT,details TEXT,path TEXT,next TEXT);
    CREATE TABLE IF NOT EXISTS closed(ref TEXT PRIMARY KEY,stamp TEXT);""")
    return db
def record(kind,title,details="",path="",suite=""):
    if not str(title).strip():raise ValueError("Indiquer un titre")
    with closing(connect()) as c,c:
        idx=c.execute("INSERT INTO events(stamp,kind,title,details,path,next) VALUES(?,?,?,?,?,?)",(datetime.now().isoformat(timespec="seconds"),kind,str(title).strip(),details,str(path or ""),suite.strip())).lastrowid
    return "note-"+str(idx)
def duration(s):
    h,r=divmod(round(s),3600)
    return f"{h:02d}:{r//60:02d}:{r%60:02d}"
def metrics(stats):
    if not stats:return ""
    a,b=stats["avant"],stats["apres"]
    def estimate(x):return duration((x["encre_mm"]+x["vide_mm"])/50+.35*x["traits"])
    return (f'Traits  {a["traits"]} → {b["traits"]}   •   déplacement à vide  {a["vide_mm"]:.0f} → {b["vide_mm"]:.0f} mm\n'
            f'Estimation  {estimate(a)} → {estimate(b)} (modèle 50 mm/s + 0,35 s/trait, hors temps réel)')
def trace(kind,path,job=None,detail=""):
    try:
        job=job or {}
        lines=[detail,metrics(job.get("mesures"))]
        if job.get("placement"):lines.append(f'Bornes en mm {job["placement"].get("bounds")} • rotation {job.get("rotation",0)}° • miroir {job.get("mirror","inconnu")}')
        record(kind,Path(path).name or "Travail", "\n".join(filter(None,lines)),path if Path(path).is_file() else "")
    except Exception:logging.exception("Échec du journal Atelier")
def historique():
    items=[]
    def add(ref,stamp,kind,title,details,path="",suite=""):
        items.append(dict(id=ref,date=stamp[:10],heure=stamp[11:19],type=kind,titre=title,details=details,fichier=str(path or ""),suite=suite))
    if ROOT.name=="Atelier-Voix-Simulation":
        add("hermite26","2026-12-26","Carnet","L’Hermite • feutre","604 traits • 13,34 × 26 cm • vitesse 1 / pression 1 • 1 passe.\nRéel 00:44:13, retour compris. Parcours à vide 00:10:44, non comparable au dessin.\nSource : carnet Talima.")
        add("rosace26","2026-12-26","Carnet","Rosace","4,5/5 • trait net après réglage du porte-stylo. Carnet Talima.")
        add("ndp27","2026-12-27","Bilan","Notre-Dame • plexiglas 1,2 mm","3 369 → 703 trajectoires (−79,1 %). 16 × 21,3 cm dans le fichier, miroir. Vitesse 1 / pression 1.\nGlissement après 3 traits. Reprise depuis le début, 703 traits en 00:44:33. Une seule passe retenue. Plaque conservée comme échantillon. Source : carnet Talima.",OUT/"NDP-Curio-PMMA-alleger/NDP-Temps-PMMA-miroir-16cm.curio.json","Vérifier le tirage encré et les dimensions physiques.")
        add("barque27","2026-12-27","Bilan","Femme japonaise sur barque • A/B","171 traits par copie. A et B puis B seul, 513 traits en 00:22:34. Pointe sèche, vitesse 1 / pression 1. Source : carnet Talima.",OUT/"Barque-Curio-comparatif/Barque-fragment-90-A+B.curio.json","Comparer une passe et deux passes à l’encrage sur une même feuille.")
        add("rouen28","2026-12-28","Bilan","Rouen • comparaison vitesse / pression","929 traits par version, témoins inclus.\nA   V1 / P2   01:01:17\nB   V2 / P2   01:00:37\nC   V2 / P1   00:59:46\nPas de gagnant visuel établi. Source : carnet Talima et journaux.",suite="Comparer finesse, densité et bavures au tirage, avec le même papier et la même encre.")
        add("hermite28","2026-12-28","Bilan","L’Hermite à lunettes • miroir","804 traits • 96,48 × 180 mm • une passe sur plexiglas. Bonne qualité rapportée. Source : carnet Talima.",OUT/"Hermite-lunettes-20261228/Hermite-lunettes-bas-miroir.curio.json","Faire un essai d’encrage.")
    for p in ROOT.parent.glob("*-progression.json"):
        try:
            d=json.loads(p.read_text("utf-8-sig"))
            name=p.name.split("-progression")[0]
            stamp=d.get("start_local") or d.get("updated_local")
            if not stamp:continue
            rouen=name.startswith("Rouen-")
            v=d.get('speed',1 if name.startswith(('NDP','Barque','Hermite')) else '?')
            force=d.get('pressure',1 if name.startswith(('NDP','Barque','Hermite')) else '?')
            detail=f'{d.get("completed","?")} / {d.get("total","?")} traits • durée journalisée {duration(d.get("elapsed_s") or 0) if d.get("elapsed_s") is not None else "inconnue"}\nVitesse {v} / pression {force}'+(' (carnet)' if 'speed' not in d else '')+'\n'
            if rouen:detail+="Les trois traits témoins sont inclus dans la version terminée. Ne pas additionner.\n"
            if d.get("reason"):detail+=str(d["reason"])+"\n"
            source=""
            if rouen and 'validation' not in name:
                source=OUT/"Hermite-Rouen-ABC"/{"A":"Rouen-A-miroir.curio.json","B":"Rouen-B-bas-gauche-miroir.curio.json","C":"Rouen-C-bas-droite-miroir.curio.json"}.get(name[6],"")
            add(name,stamp,{"complete":"Terminé","stopped":"Interrompu"}.get(d.get("status"),"Journal"),name,detail+p.name,source)
        except (ValueError,OSError,TypeError):continue
    for p in (ROOT.parent/"Archives/2026-12-29/Essais-materiaux").glob("decoupe-*.json"):
        add(p.stem,datetime.fromtimestamp(p.stat().st_mtime).isoformat(),"Découpe",p.stem,"Journal du carré témoin. Heure du fichier, résultat physique non déduit.")
    if (ROOT/"essais.sqlite").exists():
        with closing(sqlite3.connect((ROOT/"essais.sqlite").as_uri()+"?mode=ro",uri=True)) as c:
            c.row_factory=sqlite3.Row
            for table,field in (("essais","date"),("hauteur","utc")):
                if not c.execute("SELECT 1 FROM sqlite_master WHERE name=?",(table,)).fetchone():continue
                for d in c.execute(f"SELECT *,datetime({field},'localtime') stamp FROM {table}"):
                    if table=="essais":
                        text=f'Vitesse {d["vitesse"]:g} / pression {d["pression"]:g} • passes {d["passes"]} • cran {d["profondeur"] if d["profondeur"] is not None else "—"}\nNote {d["note"]}/5 • '+("conforme" if d["conforme"] else "non conforme")+"\n"+d["commentaire"]
                    else:text=d["avant"]+"\n"+d["apres"]+"\nVérification manuelle déclarée : "+("oui" if d["verification_manuelle"] else "non")
                    add(table+str(d["id"]),d["stamp"],"Essai" if table=="essais" else "Épaisseur",d["mode"]+" • "+d["matiere"],d["outil"]+" • "+d["fixation"]+"\n"+text)
    if ROOT.name=="Atelier-Voix-Simulation":
        try:
            catalog=json.loads((PROD/"Donnees/catalogue.json").read_text("utf8"))
            for ix,row in enumerate(catalog):
                path=Path(row["path"])
                if row.get("added"):
                    add(f"import-{ix}",datetime.fromtimestamp(row["added"]).isoformat(),"Bibliothèque",path.name,"Ajout au catalogue, sans preuve de réalisation.",path)
                for i,e in enumerate(row.get("exports",[])):
                    if e.get("date") and e.get("path"):
                        add(f"export-{ix}-{i}",datetime.fromtimestamp(e["date"]).isoformat(),"Export",path.name,e["path"],e["path"])
        except (OSError,ValueError,TypeError,KeyError):pass
    with closing(connect()) as db:
        closed={x[0] for x in db.execute("SELECT ref FROM closed")}
        for x in db.execute("SELECT * FROM events"):add("note-"+str(x["id"]),x["stamp"],x["kind"],x["title"],x["details"],x["path"],x["next"])
    saved={x["fichier"] for x in items if x["type"]=="Fichier exporté"}
    items=[x for x in items if x["type"]!="Export" or x["fichier"] not in saved]
    for x in items:x["termine"]=x["id"] in closed
    return sorted(items,key=lambda x:(x["date"],x["heure"]),reverse=True)
def consulter(jour="",recherche="",en_attente=False,imports=False):
    if jour:date.fromisoformat(jour)
    return [x for x in historique() if (imports or x["type"]!="Bibliothèque") and (not jour or x["date"]==jour) and (not en_attente or x["suite"] and not x["termine"]) and recherche.casefold() in " ".join(str(a) for a in x.values()).casefold()]
def cloture(ref):
    x=next((x for x in historique() if x["id"]==ref and x["suite"]),None)
    if not x:raise ValueError("Suite inconnue")
    if x["termine"]:return dict(id=ref,termine=True)
    with closing(connect()) as db,db:
        stamp=datetime.now().isoformat(timespec="seconds")
        if db.execute("INSERT OR IGNORE INTO closed VALUES(?,?)",(ref,stamp)).rowcount:
            db.execute("INSERT INTO events(stamp,kind,title,details,path,next) VALUES(?,?,?,?,?,?)",(stamp,"Suivi",x["titre"],"Terminé • "+x["suite"],x["fichier"],""))
    return dict(id=ref,termine=True)
def installer(m):
    S=m.S
    m.tool("agenda","Historique de l’Atelier par jour local AAAA-MM-JJ, recherche ou suites ouvertes. Aucun mouvement.",dict(jour=S,recherche=S,en_attente=m.B,imports=m.B))(consulter)
    m.tool("agenda_noter","Ajouter une note et la prochaine étape dictées par l’opérateur.",dict(titre=S,details=S,suite=S),["titre","details"])(lambda titre,details,suite="":dict(id=record("Note",titre,details,suite=suite)))
    m.tool("agenda_terminer","Clore une suite explicitement terminée par l’opérateur, sans lancer de travail.",dict(ref=S),["ref"])(cloture)
def interface(nb,app):
    import tkinter as tk
    from tkinter import ttk,messagebox
    page=ttk.Frame(nb,padding=10)
    nb.add(page,text="5   Agenda")
    page.columnconfigure(1,weight=1);page.rowconfigure(1,weight=1)
    left=ttk.Frame(page);left.grid(row=0,column=0,rowspan=3,sticky="nw",padx=(0,14))
    top=ttk.Frame(page);top.grid(row=0,column=1,sticky="ew",pady=(0,5))
    query=tk.StringVar();heading=tk.StringVar()
    ttk.Label(top,textvariable=heading,font=("Segoe UI Semibold",12)).pack(side="left")
    def button(box,text,cmd):return ttk.Button(box,text=text,command=cmd)
    button(top,"Chercher",lambda:show("tout")).pack(side="right")
    field=ttk.Entry(top,textvariable=query,width=19);field.pack(side="right",padx=4)
    field.bind("<Return>",lambda _:show("tout"))
    dates=ttk.Frame(left);dates.pack()
    tree=ttk.Treeview(page,columns=("date","type","titre"),show="headings",height=5,selectmode="browse")
    for key,label,width in (("date","Date et heure",134),("type","Opération",115),("titre","Dessin ou travail",325)):
        tree.heading(key,text=label);tree.column(key,width=width,stretch=key=="titre")
    tree.grid(row=1,column=1,sticky="nsew")
    sb=ttk.Scrollbar(page,command=tree.yview);sb.grid(row=1,column=2,sticky="ns");tree.configure(yscrollcommand=sb.set)
    lower=ttk.Frame(page);lower.grid(row=2,column=1,sticky="ew")
    detail=tk.Text(lower,height=7,width=52,wrap="word",font=("Segoe UI",10),bg="#fcfaf5",fg="#173b40",relief="flat",padx=9,pady=5)
    detail.pack(fill="x",pady=6)
    actions=ttk.Frame(lower);actions.pack(fill="x")
    day=date.today();view="jour";rows={};imports=tk.BooleanVar(value=False)
    months="Janvier Février Mars Avril Mai Juin Juillet Août Septembre Octobre Novembre Décembre".split()
    def entry():return rows.get(tree.focus(),{})
    def select(*_):
        x=entry()
        text=x.get("details","Aucune entrée. Choisis un jour marqué ou clique sur Dernier jour.")
        if x.get("suite"):text+=("\n✓ Terminé • " if x["termine"] else "\nÀ reprendre • ")+x["suite"]
        if x.get("fichier"):text+="\n"+x["fichier"]
        detail.configure(state="normal");detail.delete("1.0","end");detail.insert("1.0",text);detail.configure(state="disabled")
        reopen.configure(state="normal" if x.get("fichier") and Path(x["fichier"]).is_file() else "disabled")
        done.configure(state="normal" if x.get("suite") and not x["termine"] else "disabled")
    def choose(d):
        nonlocal day
        day=d;query.set("");show("jour")
    def shift(n):
        month=day.year*12+day.month-1+n
        choose(date(month//12,month%12+1,1))
    def show(kind=None):
        nonlocal view,day,rows
        view=kind or view
        data=[x for x in historique() if imports.get() or x["type"]!="Bibliothèque"]
        data.sort(key=lambda x:(x["date"],x["type"]=="Bilan"),reverse=True)
        active={x["date"] for x in data}
        if view=="dernier":
            day=date.fromisoformat(max(active)) if active else date.today()
            view="jour";query.set("")
        if view=="suite":query.set("")
        for w in dates.winfo_children():w.destroy()
        ttk.Button(dates,text="‹",width=4,command=lambda:shift(-1)).grid(row=0,column=0,columnspan=2)
        ttk.Label(dates,text=f"{months[day.month-1]} {day.year}").grid(row=0,column=2,columnspan=3)
        ttk.Button(dates,text="›",width=4,command=lambda:shift(1)).grid(row=0,column=5,columnspan=2)
        for i,k in enumerate("LMMJVSD"):ttk.Label(dates,text=k).grid(row=1,column=i)
        for j,week in enumerate(calendar.monthcalendar(day.year,day.month),2):
            for i,num in enumerate(week):
                if not num:continue
                d=day.replace(day=num);marked=d.isoformat() in active
                tk.Button(dates,text=str(num)+("•" if marked else ""),width=4,bd=0,pady=5,fg="white" if d==day else "#143b41",bg="#126962" if d==day else "#bee7dc" if marked else "#eef3f1",command=lambda d=d:choose(d)).grid(row=j,column=i,padx=1,pady=1,sticky="ew")
        tree.delete(*tree.get_children());rows={}
        for x in data:
            if view=="jour" and x["date"]!=day.isoformat():continue
            if view=="suite" and (not x["suite"] or x["termine"]):continue
            if view=="tout" and query.get().casefold() not in str(x).casefold():continue
            rows[x["id"]]=x
            tree.insert("","end",iid=x["id"],values=(datetime.fromisoformat(x["date"]).strftime("%d/%m/%y")+"  "+x["heure"][:5],x["type"],x["titre"]))
        heading.set((day.strftime("%d/%m/%Y") if view=="jour" else "À reprendre" if view=="suite" else "Historique")+f"  ·  {len(rows)}")
        if rows:
            key=next(iter(rows));tree.focus(key);tree.selection_set(key)
        select()
    def add():
        win=tk.Toplevel(page);win.title("Carnet du jour")
        fields=[]
        for name,value in (("Projet",entry().get("titre","")),("Résultat ou observation",""),("Prochaine étape facultative","")):
            ttk.Label(win,text=name).pack(anchor="w",padx=14,pady=4)
            e=ttk.Entry(win,width=60);e.pack(padx=14);e.insert(0,value);fields.append(e)
        source=entry().get("fichier","")
        def save():
            title,detail,suite=[e.get().strip() for e in fields]
            if not title or not (detail or suite):return messagebox.showinfo("Carnet","Indique le projet et une observation ou une suite.",parent=win)
            record("Note",title,detail,source,suite);win.destroy();choose(date.today())
        button(win,"Enregistrer aujourd’hui",save).pack(pady=12);win.grab_set()
    def finish():
        x=entry()
        if x and messagebox.askyesno("Terminer cette étape ?",x["suite"],parent=page):
            cloture(x["id"]);show()
    def openfile():
        path=entry().get("fichier")
        if not path or not Path(path).is_file():return
        if app.busy or app.machine.busy or app.pen_panel.busy:return
        if not messagebox.askyesno("Recharger la source ?","Remplacer le dessin courant et recalculer la préparation ? Aucun ordre machine.",parent=page):return
        app.basculer_tableau();app.load_source(path)
    for title,fn in [("Aujourd’hui",lambda:choose(date.today())),("Dernier jour",lambda:show("dernier")),("À reprendre",lambda:show("suite")),("Toutes les dates",lambda:(query.set(""),show("tout")))]:
        button(left,title,fn).pack(fill="x",pady=2)
    ttk.Checkbutton(left,text="Voir les imports",variable=imports,command=show).pack(pady=4)
    button(actions,"Ajouter une note",add).pack(side="left")
    reopen=button(actions,"Rouvrir le dessin",openfile);reopen.pack(side="left",padx=4)
    done=button(actions,"Étape terminée",finish);done.pack(side="left")
    button(actions,"Actualiser",show).pack(side="right")
    tree.bind("<<TreeviewSelect>>",select)
    nb.bind("<<NotebookTabChanged>>",lambda _:show() if nb.select()==str(page) else None,add="+")
    page.afficher=show;page.arbre=tree
    return page
