"""Read-only live progress monitor. No machine connection or control."""
from pathlib import Path
import json
from datetime import datetime
import math
import tkinter as tk
from tkinter import ttk

LOG_DIR = Path(r"D:\Curio2-REA-Diagnostic")
ACTIVE = {"engraving", "running", "starting", "parking"}
DONE = {"complete", "completed"}
def duration(seconds):
    if seconds is None or not math.isfinite(seconds): return "-"
    h, rem = divmod(max(0, round(seconds)), 3600)
    m, s = divmod(rem, 60)
    return f"{h:02d}:{m:02d}:{s:02d}"

def latest(folder=LOG_DIR):
    files = sorted(folder.glob("*-progression.json"), key=lambda p:p.stat().st_mtime, reverse=True)
    for p in files:
        try:
            d=json.loads(p.read_text(encoding="utf-8-sig"))
            total=int(d["total"]); n=int(d["completed"]); elapsed=float(d["elapsed_s"])
            updated=datetime.fromisoformat(d["updated_local"])
            if not (total>0 and 0<=n<=total and elapsed>=0 and math.isfinite(elapsed)): continue
            return p,d,total,n,elapsed,updated
        except (OSError,ValueError,TypeError,KeyError): continue
    return None

def snapshot(record, now=None):
    if record is None: return None
    p,d,total,n,elapsed,updated=record
    now=now or datetime.now().astimezone()
    age=max(0,(now-updated).total_seconds())
    status=d.get("status","inconnu")
    stale=status in ACTIVE and age>180
    done=status in DONE and n==total and d.get("parked") is True
    if done: label="TERMINE - retour a zero confirme"
    elif status in DONE: label="Fin signalee - retour a zero non confirme"
    elif stale: label="ATTENTION - donnees anciennes, verifier la machine"
    elif status in ACTIVE: label="GRAVURE EN COURS"
    elif status=="stopped": label="ARRETE - verifier la machine"
    else: label="Etat : "+str(status)
    eta=elapsed*(total-n)/n if status in ACTIVE and not stale and n>0 else None
    return dict(name=p.name.removesuffix("-progression.json"), total=total,n=n,elapsed=elapsed,eta=eta,
                updated=updated.strftime("%H:%M:%S"),label=label,pct=100*n/total,done=done,stale=stale,
                passage=d.get("pass_number","-"))

class LivePanel(ttk.Frame):
    def __init__(self,parent,folder=LOG_DIR):
        super().__init__(parent,padding=22)
        self.folder=folder
        self.last=None
        self.var={k:tk.StringVar(value="-") for k in ("name","label","count","pct","elapsed","eta","updated")}
        ttk.Label(self,text="Suivi de gravure en direct",font=("Segoe UI",22,"bold")).pack(anchor="w")
        ttk.Label(self,textvariable=self.var["name"],wraplength=570,font=("Segoe UI",12)).pack(anchor="w",pady=(5,12))
        ttk.Label(self,textvariable=self.var["label"],wraplength=570,font=("Segoe UI",13,"bold")).pack(anchor="w")
        ttk.Label(self,textvariable=self.var["count"],font=("Segoe UI",32,"bold")).pack(anchor="w",pady=(14,0))
        self.bar=ttk.Progressbar(self,maximum=100,length=480,mode="determinate")
        self.bar.pack(fill="x",pady=8)
        ttk.Label(self,textvariable=self.var["pct"],font=("Segoe UI",14)).pack(anchor="w")
        row=ttk.Frame(self);row.pack(fill="x",pady=20)
        for i,(label,k) in enumerate((("Temps ecoule","elapsed"),("Temps restant estime","eta"))):
            f=ttk.Frame(row);f.pack(side="left",fill="x",expand=True)
            ttk.Label(f,text=label,font=("Segoe UI",12)).pack(anchor="w")
            ttk.Label(f,textvariable=self.var[k],font=("Segoe UI",24,"bold")).pack(anchor="w")
        ttk.Label(self,textvariable=self.var["updated"],wraplength=570).pack(anchor="w")
        ttk.Label(self,text="Lecture seule : ne commande pas la Curio. Estimation variable.\nSurveillance physique indispensable.",wraplength=570).pack(anchor="w",pady=(12,0))
        self.refresh()
    def refresh(self):
        try:
            data=latest(self.folder)
            if data is not None:self.last=data
            s=snapshot(self.last)
            if s:
                self.var["name"].set(s["name"]+"  |  Passage "+str(s["passage"]))
                self.var["label"].set(s["label"] if data else "Journal indisponible - derniere valeur connue")
                self.var["count"].set(f'{s["n"]} / {s["total"]} traits')
                self.var["pct"].set(f'{s["pct"]:.1f} %')
                self.bar["value"]=s["pct"]
                self.var["elapsed"].set(duration(s["elapsed"]))
                self.var["eta"].set("00:00:00" if s["done"] else duration(s["eta"]) if data else "-")
                self.var["updated"].set("Dernier signal : "+s["updated"]+"  |  Lecture toutes les secondes")
            else:self.var["label"].set("Aucun journal de progression disponible")
        except OSError:
            self.var["label"].set("Journal indisponible - verifier la connexion")
        self.after(1000,self.refresh)

def open_live(parent=None):
    w=tk.Toplevel(parent) if parent else tk.Tk()
    w.title("Atelier Curio 2 - Compteur en direct")
    w.geometry("660x430");w.minsize(580,400)
    LivePanel(w).pack(fill="both",expand=True)
    return w

if __name__=="__main__":
    open_live().mainloop()