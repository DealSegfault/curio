from pathlib import Path
import sys
src,prod=map(Path,sys.argv[1:])
def put(name,s):
 compile(s,name,"exec")
 (prod if name in ("atelier.py","pen_panel.py","agenda_curio.py") else src).joinpath(name).write_text(s,"utf8")
def get(name):return (src/"sauvegarde-avant-0.5.0"/name).read_text("utf-8-sig")
s=Path("work/agenda/agenda_curio.py").read_text("utf-8-sig")
s=s.replace('button(dates,"‹",lambda:shift(-1))','ttk.Button(dates,text="‹",width=4,command=lambda:shift(-1))').replace('button(dates,"›",lambda:shift(1))','ttk.Button(dates,text="›",width=4,command=lambda:shift(1))')
s=s.replace('    with closing(connect()) as db:\n        closed=', '''    if ROOT.name=="Atelier-Voix-Simulation":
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
        closed=''')
s=s.replace('    def select(*_):','    def select(*_):')
put("agenda_curio.py",s)
s=get("atelier.py").replace("0.11","0.12")
s=s.replace('from live_progress import open_live','from live_progress import open_live\nimport agenda_curio as agenda')
s=s.replace('        self.nav_tableau=','        ttk.Button(top,text="Agenda",command=lambda:self.ouvrir_tableau(4)).pack(side="right",padx=3)\n        self.nav_tableau=')
s=s.replace("        if page is not None:self.tableau_curio.pages.select(page)",'''        if page is not None:self.tableau_curio.pages.select(page)
        if self.tableau_curio.pages.index("current")==4:self.tableau_curio.agenda.afficher()''')
s=s.replace("        self.candidate_choice='auto';self.source.set(str(p))","        agenda.trace('Ouverture',p)\n        self.candidate_choice='auto';self.source.set(str(p))")
s=s.replace("                    self.support_status.set(support_message(base",'''                    agenda.trace("Optimisation" if self.optimized else "Préparation",self.source.get(),self.optimized or base)
                    self.support_status.set(support_message(base''')
s=s.replace('            except OSError:pass\n            self.message.set(\'Exporté', '''            except OSError:agenda.trace("Export",out,job)
            self.message.set('Exporté''')
put("atelier.py",s)
s=get("pen_panel.py").replace("import threading,queue","import threading,queue,time\nimport agenda_curio as agenda")
s=s.replace("        self.plan=plan;",'''        self.start_stamp=time.monotonic()
        self.agenda_source=(self.app.optimized or self.app.original).get("source","Feutre")
        if hasattr(self.app,"source"):self.agenda_source=self.app.source.get() or self.agenda_source
        agenda.trace("Début feutre",self.agenda_source,detail=f"Contour demandé • {plan.count} traits prévus • vitesse 1 / pression 1 • 1 passe")
        self.plan=plan;''')
s=s.replace("                if k=='phase':",'''                if k in ("done","error"):
                    elapsed=agenda.duration(time.monotonic()-self.start_stamp)
                    agenda.trace("Fin feutre" if k=="done" else "Interruption",self.agenda_source,detail=f"Durée réelle avec attente {elapsed} • vitesse 1 / pression 1 • "+(f"{v} traits" if k=="done" else str(v)))
                if k=='phase':''')
put("pen_panel.py",s)
s=get("tableau.py").replace("    root.pages=nb;root.mode=mode","    import agenda_curio\n    root.agenda=agenda_curio.interface(nb,parent)\n    root.pages=nb;root.mode=mode")
put("tableau.py",s)
s=get("mcp_curio.py").replace("0.4.0","0.5.0").replace("0.11","0.12")
s=s.replace('def rpc(m):','''import agenda_curio as agenda
agenda.installer(sys.modules[__name__])
def rpc(m):''')
s=s.replace('      val=fn(**args);out=', '''      val=fn(**args)
      if p["name"] in ("valider_travail","preparer_export","plan_atelier","analyser_image","lettrage","perimetre_gravure","essai_releve","ouvrir_panneau_feutre","lancer_simulation","catalogue_importer"):
          where=val.get("svg") or val.get("path") or args.get("id") or args.get("path") or p["name"]
          detail={k:v for k,v in args.items() if k not in ("code","evenement","id","path")}
          detail.update({k:v for k,v in val.items() if k in ("trajet","geometrie_ok","perimetre_global","traits","blocage","validation")})
          agenda.trace("Dot • "+p["name"],where,val,json.dumps(detail,ensure_ascii=False,default=str))
      out=''')
put("mcp_curio.py",s)
