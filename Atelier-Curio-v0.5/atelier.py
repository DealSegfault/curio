"""Atelier Curio 0.5 – préparation locale. Aucun import de pilote."""
import tkinter as tk
from tkinter import ttk,filedialog,messagebox
from pathlib import Path
from queue import Queue,Empty
import sys,threading
from plan import prepare_job,write

class Atelier(tk.Tk):
    def __init__(self):
        super().__init__();self.title("Atelier Curio 0.5 | Optimiser un dessin")
        self.geometry("920x680");self.minsize(630,500)
        self.source=tk.StringVar();self.mode=tk.StringVar(value="axe");self.width=tk.StringVar(value="100");self.keep=tk.BooleanVar()
        self.status=tk.StringVar(value="Hors machine • aucun mouvement");self.job=None;self.busy=False;self.q=Queue()
        f=ttk.Frame(self,padding=15);f.pack(fill='both',expand=True)
        ttk.Label(f,text="Trajectoires au feutre",font=('Segoe UI',18,'bold')).pack(anchor='w')
        bar=ttk.Frame(f);bar.pack(fill='x',pady=8)
        ttk.Button(bar,text="1. Choisir le dessin…",command=self.pick).pack(side='left')
        ttk.Label(bar,textvariable=self.source,wraplength=620).pack(side='left',padx=8)
        bar=ttk.Frame(f);bar.pack(fill='x')
        for s,v in [('Image : axe des traits','axe'),('Contours','contour')]:ttk.Radiobutton(bar,text=s,value=v,variable=self.mode).pack(side='left')
        ttk.Label(bar,text="Largeur image (mm)").pack(side='left',padx=(10,2));ttk.Entry(bar,textvariable=self.width,width=7).pack(side='left')
        pos=ttk.Frame(f);pos.pack(fill='x',pady=4);self.x=tk.StringVar(value='0');self.y=tk.StringVar(value='0');self.bloc=tk.StringVar(value='0')
        for lab,var in [('Bloc à exporter (0 = tous)',self.bloc),('Décalage X (mm)',self.x),('Y (mm)',self.y)]:
            ttk.Label(pos,text=lab).pack(side='left',padx=3);ttk.Entry(pos,textvariable=var,width=5).pack(side='left')
        ttk.Checkbutton(f,text="Conserver l’ordre et le sens des traits (ne pas optimiser)",variable=self.keep).pack(anchor='w',pady=5)
        bar=ttk.Frame(f);bar.pack(fill='x')
        self.go=ttk.Button(bar,text="2. Calculer et comparer",command=self.run);self.go.pack(side='left')
        self.savebtn=ttk.Button(bar,text="3. Exporter le résultat…",command=self.save,state='disabled');self.savebtn.pack(side='left',padx=6)
        self.status_label=ttk.Label(f,textvariable=self.status,wraplength=850);self.status_label.pack(anchor='w',pady=8)
        self.canvas=tk.Canvas(f,bg='white',highlightthickness=1,highlightbackground='#b9cac8');self.canvas.pack(fill='both',expand=True);self.canvas.bind('<Configure>',lambda _:self.render())
        ttk.Label(f,text="Aperçu du tracé • dessin uniquement • aucun envoi à la Curio").pack(anchor='w')
        for var in (self.source,self.mode,self.width,self.keep,self.bloc,self.x,self.y):var.trace_add('write',self.invalidate)
        self.after(75,self.poll)
    def invalidate(self,*args):
        self.job=None;self.savebtn.configure(state='disabled');self.canvas.delete('all')
        self.status.set('Paramètres modifiés : recalculer avant export.')
    def config_now(self):
        return self.source.get(),self.mode.get(), self.width.get(),self.keep.get(),self.bloc.get(),self.x.get(),self.y.get()
    def pick(self):
        n=filedialog.askopenfilename(filetypes=[("Dessin","*.svg *.json *.png *.jpg *.jpeg *.bmp *.tif *.tiff *.webp")])
        if n:self.source.set(n)
    def run(self):
        if self.busy:return
        if not self.source.get():self.pick()
        if not self.source.get():return
        cfg=self.config_now();self.invalidate();self.busy=True;self.go.state(['disabled']);self.status.set('Calcul du parcours, sans connecter la machine…')
        def work():
            try:self.q.put((cfg,prepare_job(cfg[0],cfg[1],float(cfg[2].replace(',','.')),cfg[3],bloc=int(cfg[4]),dx=float(cfg[5].replace(',','.')),dy=float(cfg[6].replace(',','.'))),None))
            except Exception as e:self.q.put((cfg,None,str(e)))
        threading.Thread(target=work,daemon=True).start()
    def poll(self):
        try:
            cfg,j,e=self.q.get_nowait();self.busy=False;self.go.state(['!disabled'])
            if cfg==self.config_now():
                if e:self.status.set("Calcul impossible : "+e)
                else:
                    self.job=j;b=j['mesures']['avant'];a=j['mesures']['apres']
                    self.status.set(f"Tracé : {a['encre_mm']:.1f} mm • Hors encre : {b['vide_mm']:.1f} → {a['vide_mm']:.1f} mm • Traits : {b['traits']} → {a['traits']}\nGain sur les déplacements à vide : {j['mesures']['gain_vide_pct']:.1f} % • Plancher théorique XY à 100 mm/s : {j['mesures']['borne_xy_100mm_s']:.1f} s (pas un temps machine).")
                    self.savebtn.state(['!disabled']);self.render()
        except Empty:pass
        self.after(75,self.poll)
    def render(self):
        self.canvas.delete('all')
        if not self.job:return
        paths=[p for b in self.job['blocs'] for p in b['paths']];pts=[q for p in paths for q in p];xs,ys=zip(*pts);w=self.canvas.winfo_width();h=self.canvas.winfo_height()
        s=max(.001,min((w-24)/max(.01,max(xs)-min(xs)),(h-24)/max(.01,max(ys)-min(ys))));dx=(w-(max(xs)+min(xs))*s)/2;dy=(h-(max(ys)+min(ys))*s)/2
        for p in paths:self.canvas.create_line(*[v for x,y in p for v in (dx+s*x,dy+s*y)],fill='#173e42')
    def save(self):
        if not self.job:return
        n=filedialog.asksaveasfilename(defaultextension='.svg',initialfile=Path(self.source.get()).stem+'-optimise.svg',filetypes=[("Tracé SVG","*.svg"),("Plan avec mesures","*.json"),("Plan Curio placé (source compatible)","*.curio.json")])
        if n:
            try:
                if Path(n).resolve()==Path(self.source.get()).resolve():raise ValueError("Choisir un nouveau nom, différent de la source.")
                write(self.job,n);self.status.set("Enregistré : "+n)
            except Exception as e:messagebox.showerror("Export impossible",str(e))
if __name__=='__main__':
    if len(sys.argv)>1 and sys.argv[1]=='--test':
        from verifications import run
        run()
    elif len(sys.argv)>1:
        from plan import main
        main()
    else:Atelier().mainloop()
