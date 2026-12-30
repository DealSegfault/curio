import tkinter as tk
from tkinter import ttk,messagebox
import os,tomllib,sys,math
from pathlib import Path
import fiches as f
import mcp_curio as m

def main(test=False,parent=None):
    root=ttk.Frame(parent) if parent is not None else tk.Tk()
    if test:root.withdraw()
    def title(parent,s):ttk.Label(parent,text=s,style="Title.TLabel").pack(anchor="w",pady=6)
    def label(parent,s):ttk.Label(parent,text=s,wraplength=860,justify="left").pack(anchor="w",pady=2)
    def row(parent):
        r=ttk.Frame(parent);r.pack(fill="x",pady=3);return r
    def field(parent,name,val,choices=None,num=False,width=14):
        box=ttk.Frame(parent);box.pack(side="left",padx=(0,12));ttk.Label(box,text=name).pack(anchor="w")
        v=tk.StringVar(value=val)
        if choices:w=ttk.Combobox(box,values=choices,state="readonly",textvariable=v,width=width)
        elif num:w=ttk.Spinbox(box,from_=0,to=9999,textvariable=v,width=width)
        else:w=ttk.Entry(box,textvariable=v,width=width)
        w.pack();return v,w
    def btn(r,name,fn):
        def run():
            try:fn()
            except Exception as e:messagebox.showerror("Vérification",str(e),parent=root)
        ttk.Button(r,text=name,command=run).pack(side="left",padx=(0,10))
    head=ttk.Frame(root,padding=(18,10));head.pack(fill="x")

    r=row(head);mode,_=field(r,"Opération","dessin",f.MODES);mat,_=field(r,"Matière + épaisseur","",width=23);outil,_=field(r,"Outil installé","",width=20);fix,_=field(r,"Fixation","",width=22)
    nb=ttk.Notebook(root);nb.pack(fill="both",expand=True,padx=16,pady=8)
    a,b,c=[ttk.Frame(nb,padding=14) for _ in range(3)]
    for page,name in zip((a,b,c),("1   Épaisseur","2   Périmètre","3   Réglages et retours")):nb.add(page,text=name)
    from live_progress import LivePanel
    nb.add(LivePanel(nb),text="4   Compteur en direct")
    import agenda_curio
    root.agenda=agenda_curio.interface(nb,parent)
    root.pages=nb;root.mode=mode
    title(a,"Détection de l’épaisseur du média")
    label(a,"1. Fixe le support à plat. Vérifie que le capteur sous le porte-outil 2 est au-dessus de la matière, loin du bord. Sur une surface réfléchissante, utilise une zone de ruban mat hors motif.")
    label(a,"2. Machine immobile et autres pilotes fermés, relève l’état initial si tu veux le comparer.")
    label(a,"3. Sur la Curio, appuie sur le bouton de détection de l’épaisseur. Attends l’arrêt complet avant la deuxième lecture. Ne touche pas au chariot en mouvement.")
    label(a,"4. Vérifie le résultat sur place. Une position identique ou un retour au repos ne confirme pas une mesure.")
    r=row(a);before=tk.StringVar();after=tk.StringVar();obs=tk.BooleanVar()
    def reset(*_):
        before.set("Avant   —");after.set("Après   —");obs.set(False)
    def read(v):
        if v==before:reset()
        v.set("Lecture en cours…");root.update_idletasks()
        try:
            if parent is not None and (parent.machine.busy or parent.machine.connected or parent.pen_panel.busy):raise ValueError("Déconnecte le panneau Machine et termine le travail en cours avant la lecture.")
            cfg=tomllib.loads((Path.home()/".codex/config.toml").read_text("utf8"))
            if cfg["mcp_servers"]["curio_harnais"]["env"].get("CURIO_USB_OPT_IN")!="1" or test:raise ValueError("Lecture USB désactivée")
            from usb_guard import USBGuard
            d=USBGuard(m.USB.dbpath,enabled=True).lire()
            v.set(("Avant" if v==before else "Après")+f'    •    {d["firmware"]}    •    état {d["etat_brut"]}    •    position brute {d["position_brute"]}    •    outils {d["outils_bruts"]}')
        except Exception:
            v.set("Lecture indisponible");obs.set(False);raise
    btn(r,"Lire avant",lambda:read(before));btn(r,"Lire après arrêt",lambda:read(after));btn(r,"Nouveau montage",reset)
    for var in (before,after):ttk.Label(a,textvariable=var).pack(anchor="w",pady=3)
    label(a,"Épaisseur en mm indisponible par USB   •   Bouton non détecté automatiquement")
    ttk.Checkbutton(a,text="J’ai vérifié la mesure sur la machine (observation manuelle)",variable=obs).pack(anchor="w",pady=8)
    def record():
        f.observer(m,*profile(),before.get(),after.get(),obs.get())
        messagebox.showinfo("Carnet","Observation enregistrée, disponible pour Dot.",parent=root)
    btn(row(a),"Enregistrer mon observation pour Dot",record)
    label(a,"Manuel CURIO2-UM-151-fre, p. 14 et 56. Refaire la mesure après tout changement de montage.")
    title(b,"Périmètre global et emplacements   /   mm")
    r=row(b)
    dims=[]
    for name,val,lo,hi in zip(("Support X","Support Y","Objet X","Objet Y","Quantité","Écart","Marge"),("210","297","63","88","3","5","10"),(1,1,1,1,1,0.1,10),(305,305,285,285,100,305,152)):
        var,entry=field(r,name,val,width=10)
        dims.append(var)
        def sync(value,var=var):
            var.set(f"{float(value):g}")
        scale=tk.Scale(entry.master,from_=lo,to=hi,resolution=1 if name=="Quantité" else .1,orient="horizontal",showvalue=False,length=108,width=11,sliderlength=15,highlightthickness=0,bd=0,troughcolor="#c5dbd8",background="#157a70",command=sync)
        scale.pack(pady=3)
        def position(*_,var=var,scale=scale):
            try:value=float(var.get().replace(",","."))
            except ValueError:return
            if math.isfinite(value) and scale["from"]<=value<=scale["to"] and abs(value-scale.get())>.049:
                scale.configure(command="")
                scale.set(value)
                scale.configure(command=lambda x,var=var:var.set(f"{float(x):g}"))
        position()
        var.trace_add("write",position)
    canvas=tk.Canvas(b,width=490,height=320,bg="#faf7ef",highlightthickness=0);canvas.pack(side="left")
    side=ttk.Frame(b);side.pack(side="left",fill="both",expand=True,padx=14)
    msg=tk.StringVar()
    def draw(*_):
        canvas.delete("all")
        try:
            X,Y,w,h,n,g,margin=[float(v.get().replace(",",".")) for v in dims]
            if not n.is_integer():raise ValueError("Quantité entière requise")
            z=f.meuble(mode.get(),w,h,int(n),X,Y,g,margin)
            k=min(455/X,285/Y)
            def rect(box,color,dash=()):
                canvas.create_rectangle(*[16+k*u for u in box],outline=color,width=2,dash=dash)
            rect([0,0,X,Y],"#8e8879");rect(z["zone"],"#237972",(4,3))
            for i,box in enumerate(z["objets"]):
                rect(box,"#173e55");canvas.create_text(16+k*(box[0]+box[2])/2,16+k*(box[1]+box[3])/2,text=i+1)
            rect(z["perimetre_global"],"#ca5b27",(6,4))
            msg.set("Zone utile en vert, périmètre en orange.\nOrigine supposée (0, 0).\n\n"+str(z["perimetre_global"])+" mm\n\n"+z["essai"]+"\n\nEmplacements seuls. Contrôle physique à blanc requis avant travail. Aucun mouvement.")
        except Exception as e:msg.set(str(e))
    ttk.Label(side,textvariable=msg,wraplength=320,justify="left").pack(anchor="w")
    title(c,"Consigner un essai   /   aucun réglage envoyé")
    root.scales={}
    r=row(c)
    def slider(key,name):
        lo,hi=f.PLAGES[key]
        box=ttk.Frame(r);box.pack(side="left",expand=True,fill="x",padx=7)
        val=tk.IntVar(value=lo)
        line=ttk.Frame(box);line.pack(fill="x")
        ttk.Label(line,text=name,font=("Segoe UI Semibold",11)).pack(side="left")
        ttk.Label(line,textvariable=val,foreground="#067364",font=("Segoe UI Semibold",14)).pack(side="right")
        bar=ttk.Frame(box);bar.pack(fill="x")
        ttk.Label(bar,text=str(lo)).pack(side="left")
        ttk.Label(bar,text=str(hi)).pack(side="right")
        scale=tk.Scale(bar,from_=lo,to=hi,resolution=1,variable=val,orient="horizontal",showvalue=False,highlightthickness=0,bd=0,sliderlength=19,troughcolor="#c5dbd8",background="#157a70",activebackground="#09544f",width=15)
        scale.pack(fill="x",expand=True,padx=5,pady=6)
        root.scales[key]=scale
        return val,scale
    p,_=slider("pression","Force")
    v,_=slider("vitesse","Vitesse")
    d,dw=slider("profondeur","Cran AutoBlade")
    pa,_=slider("passes","Passes")
    label(c,"Échelles Studio indicatives selon l’outil. Le cran de lame concerne uniquement la découpe. Le profil USB feutre reste fixe (1 / 1 / 1).")
    r=row(c);q,_=field(r,"Note sur 5","",list("12345"),width=9);ok,_=field(r,"Conforme","",["oui","non"],width=10)
    comment,_=field(r,"Observation du résultat","",width=52)
    r=row(c)
    cols=("Pression","Vitesse","Cran","Passes","Essais","Conformes","Note / 5")
    tree=ttk.Treeview(c,columns=cols,show="headings",height=4)
    for col in cols:tree.heading(col,text=col);tree.column(col,width=104)
    def profile():return [x.get() for x in (mode,mat,outil,fix)]
    def refresh(*_):
        if _:
            reset()
            if _[0]==str(mode):
                for field_var in (p,v,d):field_var.set(1)
                for field_var in (q,ok,comment):field_var.set("")
                pa.set("1")
        draw();dw.configure(state="normal" if mode.get()=="decoupe" else "disabled")
        tree.delete(*tree.get_children())
        for rec in f.bilan(m,*profile())["resultats"]:tree.insert("","end",values=["—" if x is None else x for x in rec.values()])
    def save():
        if not ok.get() or not q.get():raise ValueError("Indique la note et le résultat.")
        f.ajouter(m,*profile(),float(p.get()),float(v.get()),int(pa.get()),int(q.get()),ok.get()=="oui",obs.get(),comment.get(),float(d.get()) if mode.get()=="decoupe" else None)
        q.set("");ok.set("");comment.set("");refresh()
    btn(r,"Enregistrer cet essai",save);btn(r,"Actualiser le tableau",refresh)
    tree.pack(fill="x",pady=3)
    label(c,"Comparaison à profil identique. Les résultats sont triés par taux de conformité puis par note moyenne. Le cran de lame est distinct de l’épaisseur du support. La coupe d’essai est décrite page 49.")
    reset()
    for var in (mode,mat,outil,fix):var.trace_add("write",refresh)
    for var in dims:var.trace_add("write",lambda *_:(reset(),draw()))
    refresh()
    if test:
        for x in f.MODES:mode.set(x);root.update()
        root.destroy()
    elif parent is not None:return root
    else:root.mainloop()
if __name__=="__main__":
    if "--test" in sys.argv:main(True)
    else:
        from atelier import Atelier
        app=Atelier()
        app.ouvrir_tableau()
        app.mainloop()
