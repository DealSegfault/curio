"""Explicit UI for validated USB pen protocol. No hardware activity at initialization."""
import threading,queue,time
import agenda_curio as agenda
import tkinter as tk
from tkinter import ttk,messagebox
from pen_job import PenRun,make_device,prepare_pen_plan,StopRequested

class PenPanel(ttk.Frame):
    def __init__(self,parent,app,factory=make_device):
        super().__init__(parent,padding=16);self.app=app;self.factory=factory;self.busy=False;self.stop=threading.Event();self.pause=threading.Event();self.events=queue.Queue();self.boundary_answer=threading.Event();self.boundary_ok=False;self.plan=None
        self.operation=getattr(app,"operation_dot","travail")
        self.on_event=getattr(app,"on_event",lambda *_:None)
        self.confirm_paper=tk.BooleanVar();self.confirm_clear=tk.BooleanVar();self.confirm_setup=tk.BooleanVar();self.confirm_exclusive=tk.BooleanVar()
        self.status=tk.StringVar(value='Aucune connexion USB. Préparez un dessin dans Création ou Optimisation.');self.detail=tk.StringVar(value='Profil unique : feutre, chariot 1, vitesse 1, pression 1, une passe.')
        ttk.Label(self,text='Dessiner au feutre — USB',style='Title.TLabel').pack(anchor='w')
        ttk.Label(self,textvariable=self.detail,wraplength=950,style='Muted.TLabel').pack(anchor='w',pady=8)
        text='Pour papier uniquement. Pas de lame, gravure, pointe sèche, autre vitesse ou pression. Ce pilote général a été testé en simulation ; le protocole a déjà exécuté la rosace et l’Hermite sur cette Curio.'
        ttk.Label(self,text=text,wraplength=950).pack(anchor='w',pady=(0,8))
        for label,var in [('Papier fixé à plat, hors obstacles et bords libres',self.confirm_paper),('Feutre reconnu dans chariot 1, chariot 2 vide ; mesure de hauteur effectuée',self.confirm_setup),('Origine revenue au zéro, pointe relevée et libre ; mains écartées, arrêt physique à portée',self.confirm_clear),('Autres logiciels / pilotes Curio fermés, aucune connexion Bluetooth',self.confirm_exclusive)]:
            ttk.Checkbutton(self,text=label,variable=var,command=self.refresh).pack(anchor='w',pady=4)
        bar=ttk.Frame(self);bar.pack(fill='x',pady=12)
        self.launch_btn=ttk.Button(bar,text='Vérifier le plan et parcourir le contour',style='Accent.TButton',command=self.start);self.launch_btn.pack(side='left')
        self.pause_btn=ttk.Button(bar,text='Pause entre deux traits',command=self.toggle_pause,state='disabled');self.pause_btn.pack(side='left',padx=8)
        self.stop_btn=ttk.Button(bar,text='ARRÊT logiciel',command=self.request_stop,state='disabled');self.stop_btn.pack(side='left')
        self.progress=ttk.Progressbar(self,maximum=100);self.progress.pack(fill='x',pady=8)
        ttk.Label(self,textvariable=self.status,wraplength=950,style='CardHeading.TLabel').pack(anchor='w',pady=12)
        ttk.Label(self,text='ARRÊT IMMÉDIAT : utiliser la commande physique si un mouvement est dangereux. L’arrêt logiciel empêche les nouveaux blocs, mais ne peut annuler le bloc déjà transmis. Après interruption : pas de reprise automatique ni retour automatique au zéro. Contrôler la machine.',wraplength=950).pack(anchor='w')
        self.after(125,self.poll);self.refresh()
    def refresh(self):
        machine=self.app.machine
        ready=not(self.busy or machine.busy or machine.connected or self.app.busy) and all(v.get() for v in (self.confirm_paper,self.confirm_clear,self.confirm_setup,self.confirm_exclusive)) and bool(self.app.optimized or self.app.original)
        self.launch_btn.configure(state='normal' if ready else 'disabled')
        if not self.busy:
            job=self.app.optimized or self.app.original
            if job:self.detail.set(f"{job['source']} • profil : feutre / chariot 1 / vitesse 1 / pression 1 / une passe.")
    def start(self):
        if self.busy:return
        self.refresh()
        if 'disabled' in self.launch_btn.state():return
        try:
            plan=prepare_pen_plan(self.app.optimized or self.app.original)
            if plan.skipped_zero:raise ValueError(f'{plan.skipped_zero} chemin(s) réduit(s) à un point à la précision machine ; aucune exécution. Ajuster la taille du dessin.')
        except ValueError as e:messagebox.showerror('Tracé refusé',str(e),parent=self);return
        # The following is the first authorization for movement; no USB is opened before it.
        detail=f'{plan.count} traits. Profil fixe 1/1, une passe. {plan.rounded_points} points arrondis au pas de 0,05 mm (écart max 0,036 mm).\nLe feutre restera relevé pour la reconnaissance du contour ; aucun trait ne sera lancé avant une deuxième confirmation.\nLancer la vérification USB et le déplacement du contour ?'
        if self.operation=="perimetre":
            detail="Contour uniquement, feutre relevé puis retour à zéro. Aucun tracé. Continuer ?"
        if self.operation=="essai":
            detail="Témoin de 3 mm sur une chute du même format. Vérifier la chute avant de continuer.\n"+detail
        detail+=f"\nLimites XY (mm) : {tuple(x/20 for x in plan.box)}"
        if not messagebox.askyesno('Confirmer le mouvement',detail,parent=self,default='no'):return
        if self.on_event("start",None) is False:return
        self.start_stamp=time.monotonic()
        self.agenda_source=(self.app.optimized or self.app.original).get("source","Feutre")
        if hasattr(self.app,"source"):self.agenda_source=self.app.source.get() or self.agenda_source
        agenda.trace("Début "+self.operation,self.agenda_source,detail=f"Contour demandé • {plan.count} traits prévus • vitesse 1 / pression 1 • 1 passe")
        self.plan=plan;self.busy=True;self.stop.clear();self.pause.clear();self.boundary_answer.clear();self.boundary_ok=False;self.progress.configure(maximum=5 if self.operation=="perimetre" else plan.count,value=0)
        self.launch_btn.configure(state='disabled');self.stop_btn.configure(state='normal');self.pause_btn.configure(state='disabled');self.app.machine.update_buttons()
        self.status.set('Vérification USB…')
        def confirm():
            while not self.boundary_answer.wait(.1):
                if self.stop.is_set():return False
            return self.boundary_ok and not self.stop.is_set()
        def work():
            try:PenRun(self.factory,lambda *e:self.events.put(e),self.stop,self.pause).run(plan,confirm,perimeter_only=self.operation=="perimetre")
            except Exception as e:self.events.put(('error',str(e)))
            finally:self.events.put(('finished',None))
        threading.Thread(target=work,daemon=True).start()
    def request_stop(self):
        if self.busy:
            self.on_event("stopping",None)
            self.stop.set();self.pause.clear();self.boundary_answer.set();self.status.set('Arrêt demandé. Utiliser l’arrêt physique si nécessaire ; aucun nouveau bloc ne sera lancé.')
            self.stop_btn.configure(state='disabled');self.pause_btn.configure(state='disabled')
    def toggle_pause(self):
        if self.busy and not self.stop.is_set():
            if self.pause.is_set():self.pause.clear();self.pause_btn.configure(text='Pause entre deux traits')
            else:self.pause.set();self.pause_btn.configure(text='Reprendre');self.status.set('Pause demandée après ce trait (feutre relevé).')
    def poll(self):
        try:
            while True:
                k,v=self.events.get_nowait()
                self.on_event(k,v)
                if k in ("done","error"):
                    elapsed=agenda.duration(time.monotonic()-self.start_stamp)
                    agenda.trace("Fin "+self.operation if k=="done" else "Interruption",self.agenda_source,detail=f"Durée réelle avec attente {elapsed} • vitesse 1 / pression 1 • "+(f"{v} traits" if k=="done" else str(v)))
                if k=='phase':
                    self.status.set(v)
                    if 'Tracé au feutre' in v and not self.stop.is_set():self.pause_btn.configure(state='normal')
                elif k=='boundary':
                    self.status.set('Contour terminé, vérifier le papier et la pointe.')
                    if self.stop.is_set():self.boundary_ok=False
                    else:self.boundary_ok=messagebox.askyesno('Confirmer le dessin complet','Le contour a été parcouru, feutre relevé. Est-il bien sur le papier sans aucun frottement ? Si oui, lancer le dessin complet. Sinon, arrêter.',parent=self,default="no")
                    self.boundary_answer.set()
                elif self.operation=="perimetre" and k=="progress":
                    self.progress.configure(value=v[0]);self.status.set(f"Contour relevé • étape {v[0]} / {v[1]}")
                elif self.operation=="perimetre" and k=="done":
                    self.status.set("Contour relevé terminé. Retour à zéro, aucun tracé.")
                elif k=='progress':
                    self.progress.configure(value=v[0]);self.status.set(f'{v[0]} / {v[1]} traits terminés.')
                elif k=='done':self.status.set(f'Tracé terminé : {v} traits. Retour au zéro et feutre relevé confirmés.')
                elif k=='error':self.status.set('ARRÊT : '+v+' Vérifiez physiquement la machine. Pas de reprise automatique.')
                elif k=='finished':
                    self.busy=False;self.pause_btn.configure(state='disabled',text='Pause entre deux traits');self.stop_btn.configure(state='disabled')
                    for var in (self.confirm_paper,self.confirm_clear,self.confirm_setup,self.confirm_exclusive):var.set(False)
                    self.app.machine.update_buttons()
        except queue.Empty:pass
        self.refresh();self.after(125,self.poll)
