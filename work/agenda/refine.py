from pathlib import Path
import sys
src,prod=map(Path,sys.argv[1:])
p=prod/'agenda_curio.py'
s=p.read_text('utf8').replace('def consulter(jour="",recherche="",en_attente=False):','def consulter(jour="",recherche="",en_attente=False,imports=False):').replace('for x in historique() if (not jour','for x in historique() if (imports or x["type"]!="Bibliothèque") and (not jour').replace('en_attente=m.B)','en_attente=m.B,imports=m.B)').replace('    day=date.today();view="jour";rows={}','    day=date.today();view="jour";rows={};imports=tk.BooleanVar(value=False)').replace('        data=historique()','        data=[x for x in historique() if imports.get() or x["type"]!="Bibliothèque"]\n        data.sort(key=lambda x:(x["date"],x["type"]=="Bilan"),reverse=True)').replace('    button(actions,"Ajouter','    ttk.Checkbutton(left,text="Voir les imports",variable=imports,command=show).pack(pady=4)\n    button(actions,"Ajouter')
s=s.replace('    for x in items:x["termine"]','    saved={x["fichier"] for x in items if x["type"]=="Fichier exporté"}\n    items=[x for x in items if x["type"]!="Export" or x["fichier"] not in saved]\n    for x in items:x["termine"]')
s=s.replace('    return dict(id=ref,termine=True)','    return dict(id=ref,termine=True)')
s=s.replace('    if not any(x["id"]==ref and x["suite"] for x in historique()):raise ValueError("Suite inconnue")','    x=next((x for x in historique() if x["id"]==ref and x["suite"]),None)\n    if not x:raise ValueError("Suite inconnue")\n    if x["termine"]:return dict(id=ref,termine=True)')
s=s.replace('        db.execute("INSERT OR REPLACE INTO closed VALUES(?,?)",(ref,datetime.now().isoformat()))','''        stamp=datetime.now().isoformat(timespec="seconds")
        if db.execute("INSERT OR IGNORE INTO closed VALUES(?,?)",(ref,stamp)).rowcount:
            db.execute("INSERT INTO events(stamp,kind,title,details,path,next) VALUES(?,?,?,?,?,?)",(stamp,"Suivi",x["titre"],"Terminé • "+x["suite"],x["fichier"],""))''').replace('cloture(x["id"]);record("Suivi",x["titre"],"Terminé • "+x["suite"],x["fichier"]);show()','cloture(x["id"]);show()')
s=s.replace('    def openfile():','    def openfile():')
p.write_text(s,'utf8')
p=prod/'atelier.py'
s=p.read_text("utf8").replace('except OSError:agenda.trace("Export",out,job)','except OSError:pass\n            agenda.trace("Fichier exporté",out,job,"Source • "+self.source.get())')
s=s.replace('agenda.trace("Optimisation" if self.optimized else "Préparation",self.source.get(),self.optimized or base)','agenda.trace("Optimisation" if result and order==self.keep.get() else "Préparation",self.source.get(),result if result and order==self.keep.get() else base, f"Mode {self.mode.get()} • largeur demandée {self.width.get()} mm • seuil {self.threshold.get()} • pointe {self.pen.get()} mm")')
p.write_text(s,'utf8')
p=src/'mcp_curio.py'
s=p.read_text('utf8').replace('          where=val.get','          where=val.get')
s=s.replace('          agenda.trace("Dot • "+p["name"],where,val,json.dumps(detail,ensure_ascii=False,default=str))','          agenda.trace("Dot • "+p["name"],where,val,json.dumps(detail,ensure_ascii=False,default=str))')
p.write_text(s,'utf8')
