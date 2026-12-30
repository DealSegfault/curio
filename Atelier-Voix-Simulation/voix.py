"""Comparateur de commandes vocales. Aucun transport machine."""
import datetime, json, os, re, secrets, sys, time, unicodedata, uuid
from pathlib import Path

def norm(s):
    return ' '.join(re.sub(r"[^a-z0-9]+", " ", unicodedata.normalize("NFKD",s.casefold()).encode("ascii","ignore").decode()).split())

class Atelier:
    def __init__(self, journal, clock=time.monotonic):
        self.journal=journal; self.clock=clock; self.checks=set(); self.pending=None
        self.session=str(uuid.uuid4()); self.seen={}; self.last=None
    def accept(self, phrase, event_id=None):
        eid=event_id or str(uuid.uuid4())
        p=norm(phrase)
        if eid in self.seen:
            old=self.seen[eid]
            # A migrated CLI cache in the old format cannot prove command identity.
            if not isinstance(old,dict) or old.get("phrase")!=p:
                self.pending=None;self.checks.clear()
                return "Identifiant d'événement réutilisé pour une autre commande. Contrôles à refaire. Aucun mouvement."
            if old.get("challenge"):
                if not self.pending or self.pending[1]!=old["challenge"] or not 0<=self.clock()-self.pending[2]<=60:
                    return "Ancienne demande locale expirée ou consommée. Préparer un nouvel essai. Rien envoyé."
            return old["result"]
        result=self._handle(p)
        challenge=self.pending[1] if self.pending and "confirmer "+self.pending[1] in result else None
        logged_phrase="confirmer [masqué]" if p.startswith("confirmer") else phrase
        logged_result=result.replace(challenge,"[masqué]") if challenge else result
        item=dict(date=datetime.datetime.now(datetime.timezone.utc).isoformat(),session=self.session,
                  evenement=eid,parole=logged_phrase,reponse=logged_result,source="saisie operateur",transport="aucun",
                  position_machine=None,epaisseur_mm=None,envoi_machine=False,confirmation_en_attente=bool(self.pending))
        try:
            with open(self.journal,'a',encoding='utf-8') as f: f.write(json.dumps(item,ensure_ascii=False)+'\n')
        except OSError:
            self.pending=None;self.checks.clear()
            raise
        self.seen[eid]={"phrase":p,"result":result,"challenge":challenge}
        return result
    def _handle(self,p):
        if p in ("stop","pause","annuler","arreter","arrete","redemarrage","erreur usb","outil retire","lame retiree","feuille deplacee","origine deplacee","profondeur modifiee"):
            self.pending=None; self.checks.clear()
            return "Essai local annulé. Contrôles à refaire. Aucun ordre d’arrêt envoyé à la Curio."
        if p in ("etat","statut"): return "Machine inconnue. Aucun envoi. "+("Demande locale en attente." if self.pending else "Aucune demande en attente.")
        cmds={"origine verifiee","feuille immobilisee","epaisseur verifiee","lame trois verrouillee"}
        if p in cmds:
            self.checks.add(p);self.pending=None
            return "Observation opérateur notée : "+p+"."
        if p in ("carre a vide","tester la coupe"):
            if self.pending and not 0<=self.clock()-self.pending[2]<=60:self.pending=None
            if self.pending: return "Une demande est déjà en attente. Dites annuler pour la remplacer."
            if not cmds.issubset(self.checks): return "Contrôles manquants : "+", ".join(sorted(cmds-self.checks))+"."
            mode="repérage" if p=="carre a vide" else "coupe"
            code=str(secrets.randbelow(9000)+1000);self.pending=(mode,code,self.clock())
            return f"Simulation locale de {mode}. Carré 15 mm, X 45, Y 15 mm depuis le coin supérieur gauche du papier. Profondeur 3, force 1. Pour valider sous une minute : confirmer {code}."
        if p.startswith("confirmer"):
            pending=self.pending;self.pending=None
            if not pending or p!="confirmer "+pending[1] or not 0<=self.clock()-pending[2]<=60: return "Confirmation invalide ou expirée. Rien envoyé."
            self.last=pending[0]
            return f"Parcours de {self.last} calculé localement : (45,15), (60,15), (60,30), (45,30), (45,15) mm. Rien envoyé. Résultat physique inconnu."
        if p in ("coupe traversante","coupe partielle","aucune coupe","decalage deux millimetres"):
            self.pending=None
            if p.startswith("decalage"): self.checks.discard("origine verifiee")
            return "Observation opérateur seulement : "+p+"."
        return "Pas de commande reconnue. Aucun mouvement."

def main():
    directory=Path(os.environ["LOCALAPPDATA"])/"AtelierCurioVoix";directory.mkdir(exist_ok=True)
    a=Atelier(directory/"simulation.jsonl")
    if len(sys.argv)>1 and sys.argv[1]!="--ui-test":
        print(a.accept(" ".join(sys.argv[1:])));return
    import tkinter as tk
    from tkinter import ttk
    r=tk.Tk();r.title("Atelier Curio 2 | Voix | SIMULATION HORS LIGNE")
    ttk.Label(r,text="Aucun accès USB ou Bluetooth. Dictez dans le champ avec Windows + H, puis validez.").pack(padx=10,pady=8)
    ttk.Label(r,text="Contrôles déclarés : origine vérifiée • feuille immobilisée • épaisseur vérifiée • lame trois verrouillée\nEssai fixe : carré à vide / tester la coupe. Autres : état / annuler / outil retiré / feuille déplacée.").pack()
    e=ttk.Entry(r,width=64);e.pack(pady=8);e.focus_set()
    out=tk.StringVar(value="Machine inconnue. Aucun ordre envoyé.")
    def submit(*_):
        s=e.get();e.delete(0,"end")
        try: out.set(a.accept(s))
        except OSError: a.pending=None;a.checks.clear();out.set("Journal indisponible. Essai local annulé.")
    e.bind("<Return>",submit);ttk.Button(r,text="Valider la phrase",command=submit).pack()
    ttk.Label(r,textvariable=out,wraplength=550).pack(padx=10,pady=8)
    if "--ui-test" in sys.argv:
        r.withdraw();e.insert(0,"état");submit()
        assert "Machine inconnue" in out.get()
        r.destroy();return
    r.mainloop()
if __name__=="__main__":main()


