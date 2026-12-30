"""Fiche avant travaux : saisie et lecture d'état d'interface uniquement.
Ne contient ni pilote ni requête machine."""
import math
import tkinter as tk
from tkinter import ttk
from support import placement

def rows(support,thickness,tool,carriage,speed,force,passes,connected=False,reported_state=''):
    """All entries are planned, except a previously verified status and its timestamp."""
    s=placement(*(float(str(v).replace(',','.')) for v in support))
    t=float(str(thickness).replace(',','.'))
    if not math.isfinite(t) or t<=0:raise ValueError('Épaisseur : renseigner une valeur positive en millimètres.')
    numeric = []
    for name,value in [('Vitesse',speed),('Pression',force),('Passes',passes)]:
        value=str(value).strip()
        if not value:numeric.append('Non renseigné');continue
        n=float(value.replace(',','.'))
        if not math.isfinite(n) or n<=0 or (name=='Passes' and not n.is_integer()):raise ValueError(name+' : valeur positive'+(' entière.' if name=='Passes' else '.'))
        numeric.append(value)
    w,h,m=s['width'],s['height'],s['margin']
    return [
        ('Support réel',f'{w:g} × {h:g} × {t:g} mm','Saisi par le graveur'),
        ('Zone utile',f'{w-2*m:g} × {h-2*m:g} mm','Calculée depuis la marge saisie'),
        ('Outil prévu',tool.strip() or 'Non renseigné','Saisi — non détecté'),
        ('Chariot prévu',carriage or 'Non renseigné','Saisi — non détecté'),
        ('Vitesse prévue',numeric[0],'Saisie — non appliquée'),
        ('Pression prévue',numeric[1],'Saisie — non appliquée'),
        ('Nombre de passes prévu',numeric[2],'Saisi — non appliqué'),
        ('État machine',reported_state if connected and reported_state else 'Non confirmé / hors connexion','Dernier état déjà affiché par Machine, pas une nouvelle lecture'),
        ('Hauteur mesurée par capteur','Non accessible','Aucune lecture numérique validée ; ne pas confondre avec l’épaisseur saisie'),
    ]

class PreflightPanel(ttk.Frame):
    def __init__(self,parent,app):
        super().__init__(parent,padding=16);self.app=app
        self.thickness=tk.StringVar(value='1,2');self.tool=tk.StringVar(value='');self.carriage=tk.StringVar(value='');self.speed=tk.StringVar(value='');self.force=tk.StringVar(value='');self.passes=tk.StringVar(value='1')
        self.status=tk.StringVar(value='')
        ttk.Label(self,text='Fiche avant travaux',style='Title.TLabel').pack(anchor='w')
        ttk.Label(self,text='Préparation uniquement. Ne commande pas la Curio. Les valeurs sont à confirmer pour le matériau et l’outil.',wraplength=900).pack(anchor='w',pady=8)
        f=ttk.Frame(self);f.pack(fill='x',pady=8)
        for i,(label,var) in enumerate([('Épaisseur (mm)',self.thickness),('Outil prévu',self.tool),('Chariot',self.carriage),('Vitesse',self.speed),('Pression',self.force),('Passes',self.passes)]):
            ttk.Label(f,text=label).grid(row=0,column=i,sticky='w',padx=4)
            if var==self.carriage:w=ttk.Combobox(f,textvariable=var,values=('', '1','2'),width=8,state='readonly')
            else:w=ttk.Entry(f,textvariable=var,width=20 if var==self.tool else 10)
            w.grid(row=1,column=i,sticky='ew',padx=4)
        self.tree=ttk.Treeview(self,columns=('param','value','kind'),show='headings',height=10)
        for name,title,width in [('param','Paramètre',230),('value','Valeur',260),('kind','Origine / fiabilité',480)]:
            self.tree.heading(name,text=title);self.tree.column(name,width=width,minwidth=130)
        self.tree.pack(fill='both',expand=True,pady=8)
        ttk.Label(self,textvariable=self.status,wraplength=900).pack(anchor='w',pady=6)
        for var in (self.thickness,self.tool,self.carriage,self.speed,self.force,self.passes):
            var.trace_add('write',lambda *_:self.refresh())
        for var in (app.sw,app.sh,app.margin,app.sx,app.sy,app.machine.device_text):
            var.trace_add('write',lambda *_:self.refresh())
        self.refresh()
    def refresh(self):
        self.tree.delete(*self.tree.get_children())
        try:
            a=self.app;m=a.machine
            state=m.device_text.get() if m.connected else ''
            vals=rows([a.sw.get(),a.sh.get(),a.margin.get(),a.sx.get(),a.sy.get()],self.thickness.get(),self.tool.get(),self.carriage.get(),self.speed.get(),self.force.get(),self.passes.get(),m.connected,state)
            for v in vals:self.tree.insert('','end',values=v)
            self.status.set('Une position brute X/Y/Z ou un code outil ne constitue pas une mesure de hauteur. Aucun ordre envoyé.')
        except (ValueError,tk.TclError) as e:self.status.set('À corriger : '+str(e))
