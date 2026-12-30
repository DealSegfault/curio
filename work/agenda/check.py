import atelier,agenda_curio as ag
from pathlib import Path
from collections import Counter
import tkinter as tk
items=ag.historique()
print(Counter(x["date"] for x in items),Counter(x["type"] for x in items))
print([(x["titre"],Path(x["fichier"]).exists()) for x in items if x["type"]=="Bilan"])
app=atelier.Atelier(seed=False)
app.withdraw()
panel=app.ouvrir_tableau(4);app.update()
print(panel.winfo_reqwidth(),panel.winfo_reqheight(),panel.agenda.winfo_reqwidth(),panel.agenda.winfo_reqheight())
panel.agenda.afficher("suite");app.update()
print(len(panel.agenda.arbre.get_children()))
assert len(ag.consulter("2026-12-27","Notre-Dame"))>=1
assert len(ag.consulter("2026-12-28","Rouen"))>=8
app.basculer_tableau()
app.destroy()
