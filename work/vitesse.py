from pathlib import Path
import shutil
base=Path('Atelier-Voix-Simulation')
prod=Path.home()/'Documents/Codex/2026-12-26/new-chat-2/Atelier-Curio-v0.9'
backup=Path('work/avant-vitesse2')
backup.mkdir(exist_ok=True)
def edit(p,*pairs):
 s=p.read_text('utf8')
 for a,b in pairs:
  assert a in s,a
  s=s.replace(a,b)
 if not (backup/p.name).exists():shutil.copy2(p,backup)
 p.write_text(s,'utf8')
edit(base/'atelier_dot.py',('if plan.skipped_zero: return dict(**out,blocage="Points isolés après arrondi, modifier la taille",points_isoles=plan.skipped_zero)','''if plan.skipped_zero:
                # Reconstruire uniquement les tracés déjà contrôlés, au pas du pilote.
                out["points_isoles"]=job["points_isoles"]=plan.skipped_zero
                clean=[[(x/20,y/20) for x,y in path] for path in plan.paths]
                job["blocs"]=[dict(nom="Tracé feutre",paths=clean)]
                checked=prepare_pen_plan(job)
                if checked.skipped_zero or checked.paths!=plan.paths:
                    raise ValueError("Échec du contrôle après arrondi")
                plan=checked
            out["vitesses_feutre"]=[1,2]'''),
 ('def panneau_operation(operation):','def panneau_operation(operation,vitesse=1):'),
 ('job=pending.pop()','job=pending.pop()\n        job["vitesse_feutre"]=vitesse'))
edit(base/'pilotage.py',('s=job["support"]','''speed=job.get("vitesse_feutre",1)
    if type(speed)!=int or speed not in (1,2):raise ValueError("Vitesse feutre invalide")
    s=job["support"]'''),('support=s,blocs=', 'support=s,vitesse_feutre=speed,blocs='),('borne_pas=plan.box,vitesse=1','borne_pas=plan.box,vitesse=job.get("vitesse_feutre",1)'),('pression=one,vitesse=one','pression=one,vitesse={"type":"integer","enum":[1,2]}'),('Profil papier_feutre 1/1/1.', 'Feutre papier, vitesse 1 ou 2, pression 1, une passe.'),('or any(type(v)!=int or v!=1 for v in (pression,vitesse,passes))','or type(vitesse)!=int or vitesse not in (1,2) or any(type(v)!=int or v!=1 for v in (pression,passes))'),('feutre sur papier 1/1/1 uniquement','feutre papier, vitesse 1 ou 2, pression 1, une passe'),('return m.panneau_operation(op)','return m.panneau_operation(op) if vitesse==1 else m.panneau_operation(op,vitesse)'))
edit(prod/'pen_job.py',('*,perimeter_only=False):','''*,perimeter_only=False,speed=1):
        if type(speed)!=int or speed not in (1,2):raise ValueError("Vitesse feutre invalide")'''),('for c in PROFILE:self.write([c])','for c in PROFILE:self.write(["!2,1" if speed==2 and c=="!1,1" else c])'),("'Tracé au feutre (profil validé vitesse 1", "f'Tracé au feutre (vitesse {speed}"))
edit(prod/'pen_panel.py',('self.app=app;', 'self.app=app;self.speed=getattr(app,"vitesse_feutre",1);'),("value='Profil unique : feutre, chariot 1, vitesse 1", "value=f'Feutre, chariot 1, vitesse {self.speed}"),('vitesse 1 / pression 1','vitesse {self.speed} / pression 1'),('Profil fixe 1/1','Vitesse {self.speed}, pression 1'),('perimeter_only=self.operation=="perimetre")','perimeter_only=self.operation=="perimetre",speed=self.speed)'),('detail+=f"\\nLimites', '''omitted=self.app.original.get("points_isoles",0) if self.app.original else 0
        if omitted:detail+=f"\\n{omitted} détail(s) non traçable(s) écarté(s) au pas de 0,05 mm."
        if self.operation=="perimetre":detail+=f"\\nVitesse {self.speed}."
        detail+=f"\\nLimites'''))
edit(base/'panneau_dot.py',('app=SimpleNamespace(machine=', 'app=SimpleNamespace(vitesse_feutre=job.get("vitesse_feutre",1),machine='))
