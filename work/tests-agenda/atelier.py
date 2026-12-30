"""Atelier Curio 2 — unified local workshop, original implementations."""
from pathlib import Path
import math
import json
import queue
import sys
import threading
import time
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from PIL import Image, ImageOps, ImageTk
from catalog import Catalogue
from previews import cached_preview
from viewport import Viewport
from live_progress import open_live
import agenda_curio as agenda
from preflight import PreflightPanel
from pen_panel import PenPanel
from letter_panel import LetterPanel
from support import placement,validate as validate_support,message as support_message,auto_fit,mirrored_job
from sources import load_file
from tkinter import simpledialog
from automatic import analyze_image,quick_analyze,RASTER,LABELS
from plan import prepare_job, write, selected_copy
from curio import Curio, bluetooth_ports
from test_image import reference_job

HERE=Path(__file__).resolve().parent
DEFAULT_FOLDER=Path.home()/'Pictures'/'Gemini attente'/'Nouveau dossier (3)'/'C Zuber'
BG='#f1f5f4'; WHITE='#ffffff'; INK='#142f37'; MUTED='#536b70'; TEAL='#126b66'; PALE='#e2efed'; LINE='#d1dedc'; GOLD='#8a5b16'
TYPES=[('Dessins et images','*.svg *.json *.png *.jpg *.jpeg *.webp *.bmp *.tif *.tiff'),('Tous les fichiers','*.*')]


def flat_paths(job):return [p for b in job['blocs'] for p in b['paths']] if job else []

def test_units(job):
    """Existing hardware test envelope: closed paths only, no full size or tool commands."""
    paths=flat_paths(job)
    if not paths or any(len(p)<4 or p[0]!=p[-1] for p in paths):raise ValueError('Le test machine exige des contours fermés ; les traits ouverts restent exportables.')
    rings=[p[:-1] for p in paths]
    if sum(map(len,rings))>24:raise ValueError('Le test est limité à 24 sommets. Utilisez le motif de référence.')
    points=[q for p in rings for q in p];xs,ys=zip(*points)
    if not all(math.isfinite(v) for v in (*xs,*ys)):raise ValueError('Coordonnées non finies.')
    span=max(max(xs)-min(xs),max(ys)-min(ys))
    if span<=0:raise ValueError('Motif vide.')
    s=340/span;units=[[(60+round((x-min(xs))*s),60+round((y-min(ys))*s)) for x,y in p] for p in rings]
    if any(len(set(p))<3 or any(a==b for a,b in zip(p,p[1:]+p[:1])) for p in units):raise ValueError('Motif trop fin pour ce test réduit.')
    return units


def render_job(canvas,job,dry=False,physical=False):
    canvas.delete('all');paths=flat_paths(job)
    w=max(canvas.winfo_width(),10);h=max(canvas.winfo_height(),10)
    if not paths:
        canvas.create_text(w/2,h/2,text='Aucun dessin à afficher',fill=MUTED,font=('Segoe UI',13));return
    xs,ys=zip(*(q for p in paths for q in p));support=job.get('support') if physical else None
    if support:
        xs=(*xs,support['ox'],support['ox']+support['width']);ys=(*ys,support['oy'],support['oy']+support['height'])
    s=max(.00001,min((w-52)/max(.01,max(xs)-min(xs)),(h-52)/max(.01,max(ys)-min(ys))))
    dx=(w-(max(xs)+min(xs))*s)/2;dy=(h-(max(ys)+min(ys))*s)/2
    view=getattr(canvas,'viewport',None)
    points=lambda p:[v for x,y in p for v in (view.point(dx+x*s,dy+y*s,w,h) if view else (dx+x*s,dy+y*s))]
    if support:
        x,y=support['ox'],support['oy'];w0,h0=support['width'],support['height'];m=support['margin']
        canvas.create_rectangle(*points([(x,y),(x+w0,y+h0)]),outline='#a0b7b0',fill='white',width=2)
        canvas.create_rectangle(*points([(x+m,y+m),(x+w0-m,y+h0-m)]),outline='#c59442',dash=(5,4))
    if dry:
        for p,q in zip(paths,paths[1:]):canvas.create_line(*points([p[-1],q[0]]),fill='#b5c6c3',dash=(4,4))
    if job.get('duplicate') and physical:
        colours={'A':'#174b4b','B':'#825d24'}
        for block in job['blocs']:
            for p in block['paths']:
                if len(p)>=2:canvas.create_line(*points(p),fill=colours.get(block.get('copy'),'#174b4b'),width=1.2)
        for label,bb in job['duplicate']['bounds'].items():
            px,py=points([(bb[0],bb[1])]);canvas.create_text(px-8,py-5,text=label,fill=colours[label],anchor='se',font=('Segoe UI Semibold',11))
    else:
        for p in paths:
            if len(p)>=2:canvas.create_line(*points(p),fill='#174b4b',width=1.2)


class LibraryPanel(ttk.Frame):
    def __init__(self,parent,app,catalog):
        super().__init__(parent,padding=16);self.app=app;self.catalog=catalog;self.photo=None;self.keys={}
        self.eval_q=queue.Queue();self.eval_busy=False;self.query=tk.StringVar();self.fav=tk.BooleanVar();self.recent=tk.BooleanVar();self.preview_q=queue.Queue();self.preview_token=0;self.preview_pending=None;self.order=tk.StringVar(value='Nom');self.recursive=tk.BooleanVar(value=True);self.info=tk.StringVar();self.detail=tk.StringVar(value='Sélectionnez une image');self.path_label=tk.StringVar()
        self.columnconfigure(0,weight=1);self.columnconfigure(1,weight=1,minsize=360);self.rowconfigure(2,weight=1)
        top=ttk.Frame(self);top.grid(row=0,column=0,columnspan=2,sticky='ew',pady=(0,12))
        ttk.Label(top,text='Bibliothèque de dessins',style='Title.TLabel').pack(side='left')
        ttk.Button(top,text='Ajouter un dossier',style='Accent.TButton',command=self.add_folder).pack(side='right')
        ttk.Button(top,text='Ajouter des fichiers',command=self.add_files).pack(side='right',padx=8);self.eval_btn=ttk.Button(top,text='Évaluer les images',command=self.evaluate_all);self.eval_btn.pack(side='right',padx=8)
        filters=ttk.Frame(self);filters.grid(row=1,column=0,columnspan=2,sticky='ew',pady=(0,10));ttk.Label(filters,text='Rechercher').pack(side='left');ttk.Entry(filters,textvariable=self.query,width=33).pack(side='left',padx=7)
        ttk.Checkbutton(filters,text='Favoris',variable=self.fav,command=self.refresh).pack(side='left',padx=7);ttk.Checkbutton(filters,text='Récents',variable=self.recent,command=self.refresh).pack(side='left')
        ttk.Label(filters,text='Trier par').pack(side='left',padx=(10,0));ttk.Combobox(filters,textvariable=self.order,values=('Nom','Récemment utilisés','Importés récemment','Densité (faible → forte)'),state='readonly',width=20).pack(side='left',padx=7)
        ttk.Checkbutton(filters,text='Inclure les sous-dossiers',variable=self.recursive).pack(side='right')
        left=ttk.Frame(self,style='Card.TFrame',padding=8);left.grid(row=2,column=0,sticky='nsew',padx=(0,12));left.rowconfigure(0,weight=1);left.columnconfigure(0,weight=1)
        self.tree=ttk.Treeview(left,columns=('type','risk','folder'),show='tree headings',selectmode='extended');self.tree.heading('#0',text='Nom du dessin');self.tree.heading('type',text='Type');self.tree.heading('risk',text='Évaluation');self.tree.heading('folder',text='Dossier');self.tree.column('#0',width=220,minwidth=125);self.tree.column('type',width=50,stretch=False);self.tree.column('risk',width=125,minwidth=100);self.tree.column('folder',width=95,minwidth=60)
        self.tree.grid(row=0,column=0,sticky='nsew');sb=ttk.Scrollbar(left,orient='vertical',command=self.tree.yview);self.tree.configure(yscrollcommand=sb.set);sb.grid(row=0,column=1,sticky='ns');self.tree.bind('<<TreeviewSelect>>',self.select);self.tree.bind('<Double-1>',lambda e:self.use());self.tree.bind('<Control-a>',self.select_all);self.tree.bind('<Control-A>',self.select_all)
        right=ttk.Frame(self,style='Card.TFrame',padding=16);right.grid(row=2,column=1,sticky='nsew');right.columnconfigure(0,weight=1);right.rowconfigure(1,weight=1)
        head=ttk.Frame(right,style='Card.TFrame');head.grid(row=0,column=0,sticky='ew',pady=(0,5));ttk.Label(head,textvariable=self.detail,style='CardHeading.TLabel',wraplength=390).pack(anchor='w');tools=ttk.Frame(head,style='Card.TFrame');tools.pack(anchor='w',pady=2);self.preview=tk.Canvas(right,bg='#e9efee',highlightthickness=0);self.preview.grid(row=1,column=0,sticky='nsew');self.preview.bind('<Configure>',lambda _:self.draw_preview());self.preview_view=Viewport(self.preview,self.draw_preview,tools)
        ttk.Label(right,textvariable=self.path_label,style='CardMuted.TLabel',wraplength=380).grid(row=2,column=0,sticky='w',pady=8)
        bar=ttk.Frame(right,style='Card.TFrame');bar.grid(row=3,column=0,sticky='ew');self.use_btn=ttk.Button(bar,text='Utiliser ce dessin',style='Accent.TButton',command=self.use,state='disabled');self.use_btn.pack(side='left',fill='x',expand=True)
        self.star_btn=ttk.Button(bar,text='Favori',command=self.star,state='disabled');self.star_btn.pack(side='left',padx=6);self.remove_btn=ttk.Button(bar,text='Retirer',command=self.remove,state='disabled');self.remove_btn.pack(side='left');self.notes_btn=ttk.Button(bar,text='Notes',command=self.notes,state='disabled');self.notes_btn.pack(side='left',padx=5);self.relink_btn=ttk.Button(right,text='Retrouver le fichier déplacé',command=self.relink,state='disabled');self.relink_btn.grid(row=4,column=0,sticky='w',pady=4);self.history_btn=ttk.Button(right,text='Exports précédents',command=self.history,state='disabled');self.history_btn.grid(row=4,column=0,sticky='e',pady=4)
        ttk.Label(self,textvariable=self.info,style='Muted.TLabel').grid(row=3,column=0,columnspan=2,sticky='w',pady=(10,0))
        for v in (self.query,self.order):v.trace_add('write',lambda *_:self.refresh())
        self._selected=None;self._preview_image=None;self.preview_worker=False;self.refresh();self.after(150,self.poll_evaluations);self.after(100,self.poll_previews)
    def selected_keys(self):
        return [self.keys[iid] for iid in self.tree.selection() if iid in self.keys and self.keys[iid] in self.catalog.items]
    def single_key(self):
        keys=self.selected_keys()
        return keys[0] if len(keys)==1 else None
    def select_all(self,_=None):
        self.tree.selection_set(self.tree.get_children());self.select();return 'break'
    def refresh(self):
        current=set(self.selected_keys())
        if getattr(self,'_selected',None) and not current:current={self._selected}
        self.tree.delete(*self.tree.get_children());self.keys={};rows=self.catalog.search(self.query.get(),self.fav.get(),self.order.get(),self.recent.get());selection=[]
        for i,(key,row) in enumerate(rows):
            p=Path(row['path']);iid=str(i);self.keys[iid]=key;self.tree.insert('','end',iid=iid,text=('★  ' if row.get('favorite') else '')+p.name,values=(p.suffix[1:].upper(),row.get('evaluation',{}).get('category','Non évalué'),p.parent.name))
            if key in current:selection.append(iid)
        self.info.set(f'{len(rows)} dessin(s) affiché(s) sur {len(self.catalog.items)}. Ctrl = plusieurs, Maj = plage, Ctrl+A = tous les dessins affichés. Les originaux restent intacts.')
        self.tree.selection_set(selection)
        if selection:self.tree.see(selection[0])
        self.select()
    def select(self,_=None):
        keys=self.selected_keys();count=len(keys)
        if count!=1 or keys[0]!=self._selected:self.preview_view.reset(redraw=False)
        self._selected=keys[0] if count==1 else None;row=self.catalog.items.get(self._selected,{})
        self._preview_image=None;self.preview_token+=1;self.preview_pending=None
        p=Path(row['path']) if row else None
        self.detail.set(p.name if p else f'{count} dessins sélectionnés' if count else 'Sélectionnez une image')
        self.path_label.set('')
        for b in (self.use_btn,self.star_btn,self.notes_btn,self.relink_btn,self.history_btn):b.configure(state='normal' if p else 'disabled')
        self.remove_btn.configure(state='normal' if count else 'disabled',text=f'Retirer ({count})' if count>1 else 'Retirer')
        if count>1:
            self.path_label.set('Ctrl ou Maj pour modifier la sélection. Retirer enlève uniquement les références de la bibliothèque.')
        if p:
            ev=row.get('evaluation',{});self.path_label.set(str(p.parent)+(f"\nPré-analyse : {ev['category']} · {ev['risk_dense_pct']} % de zone à risque · {ev['width_mm']} mm / feutre {ev['pen_mm']} mm." if ev and 'risk_dense_pct' in ev else ''))
            self.star_btn.configure(text='★ Favori' if row.get('favorite') else '☆ Favori')
            if not p.is_file():self.detail.set(p.name+' (introuvable)');self.use_btn.configure(state='disabled')
            else:
                self.preview_pending=(self.preview_token,p);self.relink_btn.configure(state='disabled')
            if row.get('notes') or row.get('tags'):
                self.path_label.set(self.path_label.get()+'\n'+row.get('tags','')+' • '+row.get('notes','')[:250])
        self.launch_preview();self.draw_preview()
    def launch_preview(self):
        if self.preview_worker or self.preview_pending is None:return
        token,p=self.preview_pending;self.preview_pending=None;self.preview_worker=True
        def work():
            try:self.preview_q.put((token,cached_preview(p,self.catalog.path.parent/'Apercus')))
            except Exception:self.preview_q.put((token,None))
        threading.Thread(target=work,daemon=True).start()
    def poll_previews(self):
        try:
            token,im=self.preview_q.get_nowait();self.preview_worker=False
            if token==self.preview_token:self._preview_image=im;self.draw_preview()
        except queue.Empty:pass
        self.launch_preview();self.after(100,self.poll_previews)
    def history(self):
        if not self.single_key():return
        self._selected=self.single_key()
        items=self.catalog.items[self._selected].get('exports',[])
        if not items:messagebox.showinfo('Exports','Aucun export enregistré pour ce dessin.',parent=self);return
        top=tk.Toplevel(self);top.title('Exports précédents');top.geometry('630x360');box=tk.Listbox(top,font=('Segoe UI',11));box.pack(fill='both',expand=True,padx=10,pady=10)
        for item in items:box.insert('end',time.strftime('%d/%m/%Y %H:%M',time.localtime(item['date']))+'  '+Path(item['path']).name)
        def use():
            sel=box.curselection()
            if sel:
                p=items[sel[0]]['path']
                if Path(p).is_file():top.destroy();self.app.load_source(p)
                else:messagebox.showwarning('Fichier introuvable',p,parent=top)
        ttk.Button(top,text='Ouvrir comme nouveau dessin',command=use).pack(pady=5)
    def notes(self):
        if not self.single_key():return
        self._selected=self.single_key()
        row=self.catalog.items[self._selected];tags=simpledialog.askstring('Étiquettes','Mots-clés (ex. tarot, zinc, 2026)',initialvalue=row.get('tags',''),parent=self)
        if tags is None:return
        notes=simpledialog.askstring('Notes du graveur','Outil, support, réglages ou commentaire',initialvalue=row.get('notes',''),parent=self)
        if notes is not None:self.catalog.annotate(self._selected,notes,tags);self.refresh()
    def relink(self):
        if not self.single_key():return
        self._selected=self.single_key()
        p=filedialog.askopenfilename(parent=self,filetypes=TYPES)
        if p:
            try:self._selected=self.catalog.relink(self._selected,p);self.refresh()
            except Exception as e:messagebox.showerror('Bibliothèque',str(e),parent=self)
    def draw_preview(self):
        self.preview.delete('all');w=self.preview.winfo_width();h=self.preview.winfo_height()
        if self._preview_image is None:self.preview.create_text(w/2,h/2,text='Aperçu du fichier\n(SVG et plans : ouvrir dans Création)' if self._selected else 'Plusieurs dessins sélectionnés' if len(self.selected_keys())>1 else 'Choisissez un dessin',fill=MUTED,justify='center',font=('Segoe UI',11));return
        self.photo=self.preview_view.image(self._preview_image)
    def evaluate_all(self):
        if self.eval_busy:return
        try:width=float(self.app.width.get().replace(',','.'));pen=float(self.app.pen.get().replace(',','.'))
        except ValueError:messagebox.showerror('Évaluation','Réglages de largeur/feutre invalides.',parent=self);return
        if not(1<=width<=305 and .05<=pen<=3):messagebox.showerror('Évaluation','Largeur 1 à 305 mm, feutre 0,05 à 3 mm.',parent=self);return
        items=[(k,r['path']) for k,r in self.catalog.items.items() if Path(r['path']).suffix.lower() in RASTER]
        if not items:self.info.set('Aucune image bitmap à évaluer.');return
        self.eval_busy=True;self.eval_btn.configure(state='disabled');self.info.set(f'Pré-analyse automatique de {len(items)} images…')
        def work():
            good=0
            for i,(k,p) in enumerate(items,1):
                try:
                    ev=quick_analyze(p,width,pen);ev['mtime']=Path(p).stat().st_mtime;self.eval_q.put(('item',k,ev));good+=1
                except Exception:self.eval_q.put(('item',k,{'category':'Illisible'}))
                if i%10==0:self.eval_q.put(('progress',i,len(items)))
            self.eval_q.put(('done',good,len(items)))
        threading.Thread(target=work,daemon=True).start()
    def poll_evaluations(self):
        try:
            while True:
                msg=self.eval_q.get_nowait()
                if msg[0]=='item' and msg[1] in self.catalog.items:self.catalog.items[msg[1]]['evaluation']=msg[2]
                elif msg[0]=='progress':self.info.set(f'Pré-analyse en cours : {msg[1]} / {msg[2]}')
                elif msg[0]=='done':
                    self.eval_busy=False;self.eval_btn.configure(state='normal');self.catalog.save();self.refresh();self.info.set(f'{msg[1]} / {msg[2]} images évaluées. Les résultats sont estimatifs ; ouvrir une image pour une vectorisation complète.')
        except queue.Empty:pass
        self.after(150,self.poll_evaluations)
    def focus_import(self,key):
        if not key or key not in self.catalog.items:return
        # The imported selection must be visible even when earlier filters hide it.
        self.query.set('');self.fav.set(False);self.recent.set(False);self.order.set('Importés récemment');self.refresh()
        iid=next((i for i,k in self.keys.items() if k==key),None)
        if iid is not None:
            self.tree.selection_set(iid);self.tree.focus(iid);self.tree.see(iid);self.select()
    def add_files(self):
        names=filedialog.askopenfilenames(parent=self,filetypes=TYPES)
        if not names:return
        try:
            n=0;last=None
            for name in names:
                n+=self.catalog.add(name,save=False)
                key=str(Path(name).resolve()).casefold()
                if key in self.catalog.items:last=key
            self.catalog.save();self.refresh();self.focus_import(last);self.info.set(f'{n} nouveau(x) fichier(s) ajouté(s), sans copie. Dernier fichier sélectionné.')
        except Exception as e:messagebox.showerror('Bibliothèque',str(e),parent=self)
    def add_folder(self):
        folder=filedialog.askdirectory(parent=self,initialdir=str(DEFAULT_FOLDER if DEFAULT_FOLDER.exists() else Path.home()))
        if not folder:return
        try:
            before=set(self.catalog.items);n=self.catalog.add_folder(folder,self.recursive.get());new=[k for k in self.catalog.items if k not in before]
            self.refresh()
            if new:self.focus_import(new[-1])
            self.info.set(f'{n} nouveau(x) fichier(s) ajouté(s) du dossier. '+('Dernier fichier ajouté sélectionné. ' if new else 'Aucun nouveau fichier. ')+'Les originaux ne sont pas modifiés.')
        except Exception as e:messagebox.showerror('Bibliothèque',str(e),parent=self)
    def use(self):
        key=self.single_key()
        if key:
            p=self.catalog.items[key]['path']
            if Path(p).is_file():self.app.load_source(p,center_if_fits=True)
    def star(self):
        key=self.single_key()
        if key:self.catalog.favorite(key);self.refresh()
    def remove(self):
        keys=self.selected_keys()
        if not keys:return
        n=len(keys)
        if not messagebox.askyesno('Retirer de la bibliothèque',f'Retirer {n} référence(s) sélectionnée(s) ? Les fichiers originaux ne seront jamais supprimés.',parent=self):return
        try:
            actual=self.catalog.remove_many(keys);self._selected=None;self.refresh();self.info.set(f'{actual} référence(s) retirée(s). Aucun fichier original supprimé.')
        except Exception as e:messagebox.showerror('Bibliothèque',str(e),parent=self)


class MachinePanel(ttk.Frame):
    def __init__(self,parent,app,device=None):
        super().__init__(parent,padding=16);self.app=app;self.dev=device or Curio();self.connected=False;self.busy=False;self.tracing=False;self.events=queue.Queue();self.cancel=threading.Event()
        self.port=tk.StringVar();self.device_text=tk.StringVar(value='Hors connexion');self.state=tk.StringVar(value='Connectez la Curio pour lire son état.');self.clear_plate=tk.BooleanVar();self.job_label=tk.StringVar(value='Aucun dessin préparé.');self.test_label=tk.StringVar(value='');self.selected_job=None;self.units=None
        self.columnconfigure(1,weight=1);self.rowconfigure(1,weight=1)
        ttk.Label(self,text='Pilotage de la Curio 2',style='Title.TLabel').grid(row=0,column=0,columnspan=2,sticky='w',pady=(0,12))
        rail=ttk.Frame(self,style='Card.TFrame',padding=17);rail.grid(row=1,column=0,sticky='nsew',padx=(0,12));right=ttk.Frame(self,style='Card.TFrame',padding=16);right.grid(row=1,column=1,sticky='nsew');right.rowconfigure(2,weight=1);right.columnconfigure(0,weight=1)
        ttk.Label(rail,text='Connexion Bluetooth',style='CardHeading.TLabel').pack(anchor='w');self.port_box=ttk.Combobox(rail,textvariable=self.port,state='readonly',width=27);self.port_box.pack(fill='x',pady=(8,5));self.port_box.bind('<<ComboboxSelected>>',lambda _:self.update_buttons())
        bar=ttk.Frame(rail,style='Card.TFrame');bar.pack(fill='x');self.connect_btn=ttk.Button(bar,text='Connecter',style='Accent.TButton',command=self.connect);self.connect_btn.pack(side='left',fill='x',expand=True);self.refresh_btn=ttk.Button(bar,text='Actualiser',command=self.refresh_ports);self.refresh_btn.pack(side='left',padx=(6,0))
        ttk.Label(rail,textvariable=self.device_text,style='CardHeading.TLabel',wraplength=280).pack(anchor='w',pady=(12,3));ttk.Label(rail,textvariable=self.state,style='CardMuted.TLabel',wraplength=270).pack(anchor='w',pady=(0,8));self.read_btn=ttk.Button(rail,text='Lire état et position',command=self.read_state);self.read_btn.pack(fill='x')
        ttk.Separator(rail).pack(fill='x',pady=13);ttk.Label(rail,text='Tests mécaniques à vide',style='CardHeading.TLabel').pack(anchor='w');ttk.Label(rail,text='Retirez les deux outils et dégagez le plateau. Aucun tracé réel au feutre ou à la lame ici.',style='CardMuted.TLabel',wraplength=270).pack(anchor='w',pady=(6,5));ttk.Checkbutton(rail,text='Les deux outils sont retirés',variable=self.clear_plate,command=self.update_buttons,style='Card.TCheckbutton').pack(anchor='w',pady=4)
        self.move_btn=ttk.Button(rail,text='Déplacement 5 mm',command=self.move_test);self.move_btn.pack(fill='x',pady=3);self.ref_btn=ttk.Button(rail,text='Motif de référence à vide',command=self.reference_test);self.ref_btn.pack(fill='x',pady=3);self.trace_btn=ttk.Button(rail,text='Essai réduit du dessin à vide',command=self.trace_test);self.trace_btn.pack(fill='x',pady=3);self.stop_btn=ttk.Button(rail,text='Interrompre après le segment',command=self.stop_test);self.stop_btn.pack(fill='x',pady=3)
        ttk.Label(rail,textvariable=self.test_label,style='CardMuted.TLabel',wraplength=270).pack(anchor='w',pady=5)
        ttk.Label(right,text='Dessin préparé',style='CardHeading.TLabel').grid(row=0,column=0,sticky='w');ttk.Label(right,textvariable=self.job_label,style='CardMuted.TLabel',wraplength=600).grid(row=1,column=0,sticky='w',pady=(3,8));self.canvas=tk.Canvas(right,bg='#f9fbfa',highlightthickness=1,highlightbackground=LINE);self.canvas.grid(row=2,column=0,sticky='nsew');self.canvas.bind('<Configure>',lambda _:render_job(self.canvas,self.selected_job));ttk.Label(right,text='Journal de communication',style='CardHeading.TLabel').grid(row=3,column=0,sticky='w',pady=(10,4));self.log=tk.Text(right,height=6,wrap='word',font=('Consolas',9),bg='#eef4f3',fg=INK,relief='flat',padx=8,pady=6,state='disabled');self.log.grid(row=4,column=0,sticky='ew')
        self.refresh_ports();self.set_job(None);self.after(80,self.pump);self.after(5000,self.poll_health)
    def set_job(self,job):
        self.selected_job=job;self.units=None
        if job:
            self.job_label.set(f"{job['source']} · {job['mesures']['apres']['traits']} traits. Aperçu uniquement ; le test est réduit et ne respecte pas le placement réel.")
            try:self.units=test_units(job);self.test_label.set('Motif compatible avec un test réduit de 17 mm, sans outils.')
            except ValueError as e:self.test_label.set(str(e))
        else:self.job_label.set('Aucun dessin préparé.');self.test_label.set('Le motif de référence reste disponible.')
        render_job(self.canvas,job);self.update_buttons()
    def log_line(self,m):self.log.configure(state='normal');self.log.insert('end',str(m)+'\n');self.log.see('end');self.log.configure(state='disabled')
    def refresh_ports(self):
        try:ports=bluetooth_ports();names=[p.device for p in ports]
        except OSError as e:self.log_line(e);ports=[];names=[]
        self.port_box.configure(values=names)
        if self.port.get() not in names:self.port.set(next((p.device for p in ports if '001B41CC01ED' in p.hwid.upper()),names[0] if len(names)==1 else ''))
        self.log_line(f'{len(names)} port(s) Bluetooth sortant(s).');self.update_buttons()
    def update_buttons(self):
        def st(b,ok):b.configure(state='normal' if ok else 'disabled')
        if getattr(getattr(self.app,'pen_panel',None),'busy',False):
            for b in (self.connect_btn,self.refresh_btn,self.read_btn,self.move_btn,self.ref_btn,self.trace_btn,self.stop_btn):st(b,False)
            self.port_box.configure(state='disabled');self.app.connection_label.set('Tracé USB en cours');return
        st(self.connect_btn,not self.busy and (self.connected or bool(self.port.get())));self.connect_btn.configure(text='Déconnecter' if self.connected else 'Connecter');self.port_box.configure(state='disabled' if self.connected or self.busy else 'readonly');st(self.refresh_btn,not self.busy and not self.connected);st(self.read_btn,self.connected and not self.busy)
        ok=self.connected and not self.busy and self.clear_plate.get();st(self.move_btn,ok);st(self.ref_btn,ok);st(self.trace_btn,ok and self.units is not None);st(self.stop_btn,self.busy and self.tracing)
        self.app.connection_label.set('Curio connectée' if self.connected else 'Curio hors connexion')
    def run(self,fn,done,tracing=False):
        if self.busy or getattr(getattr(self.app,'pen_panel',None),'busy',False):return
        self.busy=True;self.tracing=tracing;self.cancel.clear();self.update_buttons()
        def work():
            try:self.events.put(('done',done,fn()))
            except Exception as e:self.events.put(('error',str(e)))
        threading.Thread(target=work,daemon=True).start()
    def pump(self):
        try:
            while True:
                event=self.events.get_nowait()
                if event[0]=='log':self.log_line(event[1]);continue
                self.busy=False;self.tracing=False
                if event[0]=='done':event[1](event[2])
                else:
                    self.log_line('Échec : '+event[1]);self.state.set(event[1]);self.connected=bool(self.dev.firmware)
                    if not self.connected:self.device_text.set('Liaison perdue ; position inconnue')
                self.update_buttons()
        except queue.Empty:pass
        self.after(80,self.pump)
    def connect(self):
        if self.connected:self.run(self.dev.close,lambda _:self.disconnected());return
        port=self.port.get()
        if not port:return
        self.state.set('Connexion en cours…')
        def ok(fw):self.connected=True;self.device_text.set(fw+' | RFCOMM');self.state.set('Machine identifiée.');self.log_line(fw)
        self.run(lambda:self.dev.connect(port),ok)
    def disconnected(self):self.connected=False;self.clear_plate.set(False);self.device_text.set('Hors connexion');self.state.set('Liaison fermée.')
    def poll_health(self):
        if self.connected and not self.busy:
            def ok(result):self.device_text.set(f'{self.dev.firmware} | {result[1]} · {time.strftime("%H:%M:%S")}')
            self.run(self.dev.status,ok)
        self.after(5000,self.poll_health)
    def read_state(self):
        def ok(result):self.state.set(f'{result[0][1]} · position brute : {result[1]}');self.log_line(self.state.get())
        self.run(lambda:(self.dev.status(),self.dev.position()),ok)
    def report(self,m):self.events.put(('log',m))
    def move_test(self):
        if self.connected and not self.busy and self.clear_plate.get() and messagebox.askyesno('Déplacement à vide','Confirmez que les deux chariots sont vides et que le plateau est dégagé. Déplacer de 5 mm puis revenir ?',parent=self):
            self.state.set('Test 5 mm en cours…');self.run(lambda:self.dev.small_move_test(self.report),lambda _:self.state.set('Déplacement et retour confirmés.'))
    def reference_test(self):self.start_trace(reference_job()[2],'motif de référence')
    def trace_test(self):
        if self.units:self.start_trace(self.units,'dessin réduit (17 mm)')
    def start_trace(self,units,name):
        if not(self.connected and not self.busy and self.clear_plate.get()):return
        if not messagebox.askyesno('Test mécanique à vide',f'Lancer le {name} SANS aucun outil, plateau vide ? Aucun tracé réel ne sera effectué.',parent=self):return
        snapshot=[list(p) for p in units];self.state.set('Test à vide en cours…');self.run(lambda:self.dev.trace_empty(snapshot,self.report,self.cancel.is_set),lambda _:self.state.set('Tracé à vide et retour confirmés.'),tracing=True)
    def stop_test(self):self.cancel.set();self.log_line('Arrêt demandé entre les segments. Pour un arrêt immédiat, utiliser la commande physique.')

class AnalysisPanel(ttk.Frame):
    def __init__(self,parent,app):
        super().__init__(parent,padding=16);self.app=app;self.result=None;self.photos=[];self.info=tk.StringVar(value='Importez une image bitmap dans Création.');self.detail=tk.StringVar(value='');self.columnconfigure(0,weight=1);self.rowconfigure(3,weight=1)
        top=ttk.Frame(self);top.grid(row=0,column=0,sticky='ew',pady=(0,8));ttk.Label(top,text='Analyse de la qualité du dessin',style='Title.TLabel').pack(side='left');ttk.Button(top,text='Analyser automatiquement',style='Accent.TButton',command=self.analyze).pack(side='right')
        ttk.Label(self,textvariable=self.info,style='Muted.TLabel',wraplength=1050).grid(row=1,column=0,sticky='w',pady=(0,8))
        self.tree=ttk.Treeview(self,columns=('traits','length','density','fidelity','dots'),show='tree headings',height=5,selectmode='browse');self.tree.heading('#0',text='Méthode');self.tree.column('#0',width=220,minwidth=140)
        for k,name,width in [('traits','Traits',105),('length','Tracé (m)',115),('density','Zone chargée (%)',140),('fidelity','Source couverte (%)',150),('dots','Points / micro-traits',150)]:self.tree.heading(k,text=name);self.tree.column(k,width=width,anchor='e')
        self.tree.grid(row=2,column=0,sticky='ew',pady=(0,9));self.tree.bind('<<TreeviewSelect>>',lambda _:self.render())
        row=ttk.Frame(self);row.grid(row=3,column=0,sticky='nsew');row.columnconfigure(0,weight=1);row.columnconfigure(1,weight=1);row.rowconfigure(0,weight=1);self.canvases=[]
        for i,label in enumerate(('Image source','Simulation du feutre')):
            card=ttk.Frame(row,style='Card.TFrame',padding=10);card.grid(row=0,column=i,sticky='nsew',padx=(0,8) if i==0 else (8,0));ttk.Label(card,text=label,style='CardHeading.TLabel').pack(anchor='w',pady=(0,2));tools=ttk.Frame(card,style='Card.TFrame');tools.pack(anchor='w',pady=(0,3));canvas=tk.Canvas(card,bg='#e9efee',highlightthickness=0);canvas.pack(fill='both',expand=True);canvas.bind('<Configure>',lambda _:self.render());Viewport(canvas,self.render,tools);self.canvases.append(canvas)
        ttk.Label(self,textvariable=self.detail,style='Muted.TLabel',wraplength=1000).grid(row=4,column=0,sticky='w',pady=(7,3));self.apply=ttk.Button(self,text='Utiliser cette méthode',style='Accent.TButton',command=self.use,state='disabled');self.apply.grid(row=5,column=0,sticky='e')
    def analyze(self):
        if not self.app.source.get() or Path(self.app.source.get()).suffix.lower() not in RASTER:self.info.set('Sélectionnez une image PNG, JPG, WebP, BMP ou TIFF.');return
        self.app.mode.set('auto');self.app.candidate_choice='auto';self.app.compute(False)
    def show(self,result,selected=None):
        self.result=result;self.tree.delete(*self.tree.get_children())
        if not result:self.info.set('Importez une image bitmap ou lancez l’analyse.');self.detail.set('');self.apply.configure(state='disabled');self.render();return
        i=result['info'];self.info.set(f"{i['category']} · {i['width_mm']:.0f} × {i['height_mm']:.1f} mm · feutre {i['pen_mm']:.2f} mm · seuil auto {i['threshold']} · {i['source_dense_pct']} % de zones denses dans la source. "+('Attention : hors plateau !' if not i['height_fits'] else ''))
        for c in result['candidates']:
            m=c['metrics'];key=c['method'];self.tree.insert('','end',iid=key,text=('★ ' if key==i['recommendation'] else '')+m['label'],values=(m['traits'],f"{m['length_mm']/1000:.2f}",m['dense_pct'],m['coverage_pct'],m['short']))
        chosen=selected if selected and self.tree.exists(selected) else i['recommendation'];self.tree.selection_set(chosen);self.tree.see(chosen);self.render()
    def render(self):
        self.photos=[];sel=self.tree.selection();c=next((x for x in self.result['candidates'] if sel and x['method']==sel[0]),None) if self.result else None
        self.apply.configure(state='normal' if c and not self.app.busy else 'disabled')
        for index,canvas in enumerate(self.canvases):
            canvas.delete('all');w=max(20,canvas.winfo_width());h=max(20,canvas.winfo_height());im=(self.result['original'] if index==0 else c['preview'] if c else None) if self.result else None
            if im is None:canvas.create_text(w/2,h/2,text='En attente d’analyse',fill=MUTED);continue
            self.photos.append(canvas.viewport.image(im))
        if c:
            m=c['metrics'];self.detail.set(f"{m['label']} : {m['traits']} traits, {m['segments']} segments, {m['closed']} fermés, {m['open']} ouverts. "+('Détails volontairement retirés : vérifier le visage et les mains. ' if c['method'] in ('equilibre','clair') else '')+self.result['info']['reason']+' Mesures simulées, pas une note artistique. '+(' '.join(self.result['info'].get('omissions',[]))))
    def use(self):
        sel=self.tree.selection()
        if sel and self.result and not self.app.busy:self.app.apply_candidate(sel[0])

class Atelier(tk.Tk):
    def __init__(self,catalog_path=None,seed=True,device=None):
        super().__init__();self.title('Atelier Curio 2 | 0.12');self.geometry('1200x790');self.minsize(1000,650);self.configure(bg=BG)
        self.connection_label=tk.StringVar(value='Curio hors connexion');self.source=tk.StringVar();self.mode=tk.StringVar(value='auto');self.width=tk.StringVar(value='180');self.pen=tk.StringVar(value='0,35');self.candidate_choice='auto';self.analysis_cache=None;self.analysis=None;self.threshold=tk.IntVar(value=145);self.invert=tk.BooleanVar();self.bloc=tk.StringVar(value='0');self.x=tk.StringVar(value='0');self.y=tk.StringVar(value='0');self.keep=tk.BooleanVar();self.show_dry=tk.BooleanVar(value=True);self.sw=tk.StringVar(value='215');self.sh=tk.StringVar(value='300');self.margin=tk.StringVar(value='10');self.sx=tk.StringVar(value='0');self.sy=tk.StringVar(value='0');self.mirror=tk.BooleanVar();self.rotation=tk.IntVar(value=0);self.fit_scale=tk.StringVar(value='1');self.centered=tk.BooleanVar(value=False);self.duplicate=tk.BooleanVar(value=False);self.gap=tk.StringVar(value='10');self.copy_export=tk.StringVar(value='Tous');self.orientation_label=tk.StringVar(value='0° · taille 100 %');self.support_status=tk.StringVar(value='Marge recommandée : 10 mm sur chaque côté.')
        self.message=tk.StringVar(value='Choisissez un dessin dans la bibliothèque.');self.opt_message=tk.StringVar(value='Préparez un dessin, puis calculez le parcours.');self.summary=tk.StringVar(value='');self.selected_name=tk.StringVar(value='Aucun dessin sélectionné');self.stats_values=[tk.StringVar(value='—') for _ in range(3)]
        self.original=None;self.optimized=None;self.busy=False;self.q=queue.Queue();self.pending=None;self._applying_placement=False;self._closing=False
        self.style();top=tk.Frame(self,bg='#15373d',height=76);top.pack(fill='x');top.pack_propagate(False);tk.Label(top,text='Atelier Curio 2',bg='#15373d',fg=WHITE,font=('Segoe UI Semibold',23)).pack(side='left',padx=(24,12));tk.Label(top,text='v0.12',bg='#15373d',fg='#b7d9d4',font=('Segoe UI',11)).pack(side='left');tk.Label(top,textvariable=self.connection_label,bg='#15373d',fg='#b7d9d4',font=('Segoe UI Semibold',11)).pack(side='right',padx=24)
        ttk.Button(top,text='Suivi en direct',command=lambda:self.ouvrir_tableau(3)).pack(side='right',padx=8)
        ttk.Button(top,text="Agenda",command=lambda:self.ouvrir_tableau(4)).pack(side="right",padx=3)
        self.nav_tableau=ttk.Button(top,text='Tableau de bord',style='Accent.TButton',command=self.basculer_tableau);self.nav_tableau.pack(side='right',padx=6)
        self.tabs=ttk.Notebook(self);self.tabs.pack(fill='both',expand=True,padx=16,pady=12)
        self.catalog=Catalogue(catalog_path or HERE/'Donnees'/'catalogue.json')
        if seed and DEFAULT_FOLDER.is_dir() and not self.catalog.path.exists():self.catalog.add_folder(DEFAULT_FOLDER,True)
        self.library=LibraryPanel(self.tabs,self,self.catalog);self.tabs.add(self.library,text='Bibliothèque')
        self.creation=ttk.Frame(self.tabs,padding=16);self.tabs.add(self.creation,text='Création');self.build_creation()
        self.analysis_panel=AnalysisPanel(self.tabs,self);self.tabs.add(self.analysis_panel,text='Analyse');self.optimization=ttk.Frame(self.tabs,padding=16);self.tabs.add(self.optimization,text='Optimisation');self.build_optimization()
        self.machine=MachinePanel(self.tabs,self,device);self.preflight=PreflightPanel(self.tabs,self);self.tabs.add(self.preflight,text='Avant travaux');self.tabs.add(self.machine,text='Machine');self.pen_panel=PenPanel(self.tabs,self);self.tabs.add(self.pen_panel,text='Dessiner au feutre');self.letter_panel=LetterPanel(self.tabs,self);self.tabs.add(self.letter_panel,text='Lettrage')
        for v in (self.source,self.mode,self.width,self.pen,self.threshold,self.invert,self.bloc,self.x,self.y,self.sw,self.sh,self.margin,self.sx,self.sy,self.rotation,self.fit_scale,self.centered,self.gap):v.trace_add('write',self.invalidate)
        self.mirror.trace_add('write',self.mirror_changed)
        self.keep.trace_add('write',self.invalidate_optimization)
        self.protocol('WM_DELETE_WINDOW',self.on_close);self.after(75,self.poll);self.update_buttons()
    def style(self):
        s=ttk.Style(self);s.theme_use('clam');s.configure('TFrame',background=BG);s.configure('Card.TFrame',background=WHITE);s.configure('TLabel',background=BG,foreground=INK,font=('Segoe UI',10));s.configure('Title.TLabel',background=BG,foreground=INK,font=('Segoe UI Semibold',19));s.configure('Muted.TLabel',background=BG,foreground=MUTED,font=('Segoe UI',10));s.configure('CardHeading.TLabel',background=WHITE,foreground=INK,font=('Segoe UI Semibold',13));s.configure('CardMuted.TLabel',background=WHITE,foreground=MUTED,font=('Segoe UI',10));s.configure('Card.TLabel',background=WHITE,foreground=INK,font=('Segoe UI',10));s.configure('Metric.TLabel',background=WHITE,foreground=TEAL,font=('Segoe UI Semibold',21));s.configure('TButton',padding=(11,8),font=('Segoe UI',10),background='#e8f0ee',foreground=INK,bordercolor=LINE);s.configure('Accent.TButton',padding=(12,9),font=('Segoe UI Semibold',10),background=TEAL,foreground=WHITE,borderwidth=0);s.map('Accent.TButton',background=[('disabled','#a6b8b5'),('active','#075651')],foreground=[('disabled','#f3f6f5')]);s.configure('TCheckbutton',background=BG,foreground=INK,font=('Segoe UI',10));s.configure('Card.TCheckbutton',background=WHITE,foreground=INK,font=('Segoe UI',10));s.configure('TRadiobutton',background=BG,foreground=INK,font=('Segoe UI',10));s.configure('TEntry',padding=5);s.configure('TCombobox',padding=5);s.configure('TNotebook',background=BG,borderwidth=0);s.configure('TNotebook.Tab',padding=(21,11),font=('Segoe UI Semibold',11),background='#e0e9e7',foreground=MUTED);s.map('TNotebook.Tab',background=[('selected',WHITE)],foreground=[('selected',TEAL)]);s.configure('Treeview',background=WHITE,fieldbackground=WHITE,font=('Segoe UI',10),rowheight=30);s.configure('Treeview.Heading',background='#e7efed',foreground=INK,font=('Segoe UI Semibold',10));s.map('Treeview',background=[('selected',PALE)],foreground=[('selected',INK)])
    def basculer_tableau(self):
        if self.tabs.winfo_manager():
            return self.ouvrir_tableau()
        self.tableau_curio.pack_forget()
        self.tabs.pack(fill='both',expand=True,padx=16,pady=12)
        self.nav_tableau.configure(text="Tableau de bord")

    def ouvrir_tableau(self,page=None):
        if self.pen_panel.busy or self.machine.busy:
            messagebox.showinfo("Travail en cours","Gardez les commandes machine accessibles pendant le travail.",parent=self)
            return
        if not hasattr(self,'tableau_curio'):
            folder=r'D:\Curio2-REA-Diagnostic\Atelier-Voix-Simulation'
            if folder not in sys.path:sys.path.insert(0,folder)
            import tableau
            self.tableau_curio=tableau.main(parent=self)
        self.tabs.pack_forget()
        self.tableau_curio.pack(fill="both",expand=True)
        self.nav_tableau.configure(text="Retour à l’atelier")
        if page is not None:self.tableau_curio.pages.select(page)
        if self.tableau_curio.pages.index("current")==4:self.tableau_curio.agenda.afficher()
        return self.tableau_curio

    def build_creation(self):
        f=self.creation;f.columnconfigure(1,weight=1);f.rowconfigure(1,weight=1)
        bar=ttk.Frame(f);bar.grid(row=0,column=0,columnspan=2,sticky='ew',pady=(0,12));ttk.Label(bar,text='Préparer le dessin',style='Title.TLabel').pack(side='left');ttk.Button(bar,text='Ouvrir un fichier',style='Accent.TButton',command=self.pick).pack(side='right');ttk.Button(bar,text='Exemple',command=self.load_reference).pack(side='right',padx=8)
        side=ttk.Frame(f,style='Card.TFrame',padding=16);side.grid(row=1,column=0,sticky='nsew',padx=(0,12));ttk.Label(side,textvariable=self.selected_name,style='CardHeading.TLabel',wraplength=275).pack(anchor='w',pady=(0,12))
        ttk.Label(side,text='Vectorisation des images',style='CardHeading.TLabel').pack(anchor='w',pady=(0,8))
        for name,value in [('Automatique (recommandé)','auto'),('Axe des traits (feutre)','axe'),('Contours (bord de la forme)','contour')]:ttk.Radiobutton(side,text=name,variable=self.mode,value=value).pack(anchor='w',pady=3)
        row=ttk.Frame(side,style='Card.TFrame');row.pack(fill='x',pady=(10,3));ttk.Label(row,text='Largeur de l’image (mm)',style='Card.TLabel').pack(side='left');ttk.Entry(row,textvariable=self.width,width=7).pack(side='right')
        row=ttk.Frame(side,style='Card.TFrame');row.pack(fill='x',pady=3);ttk.Label(row,text='Diamètre feutre (mm)',style='Card.TLabel').pack(side='left');ttk.Entry(row,textvariable=self.pen,width=7).pack(side='right')
        row=ttk.Frame(side,style='Card.TFrame');row.pack(fill='x',pady=3);ttk.Label(row,text='Seuil manuel',style='Card.TLabel').pack(side='left');ttk.Spinbox(row,from_=1,to=254,textvariable=self.threshold,width=6).pack(side='right');ttk.Checkbutton(side,text='Inverser le noir et le blanc',variable=self.invert,style='Card.TCheckbutton').pack(anchor='w',pady=4)
        ttk.Label(side,text='Le SVG et le JSON gardent leur échelle et leurs chemins. En automatique, le seuil est détecté. Les versions allégées modifient volontairement les détails.',style='CardMuted.TLabel',wraplength=265).pack(anchor='w',pady=5)
        ttk.Separator(side).pack(fill='x',pady=12);ttk.Label(side,text='Placement du dessin',style='CardHeading.TLabel').pack(anchor='w',pady=(0,5))
        for label,var in [('Bloc (0 = tous)',self.bloc),('Décalage X (mm)',self.x),('Décalage Y (mm)',self.y)]:
            row=ttk.Frame(side,style='Card.TFrame');row.pack(fill='x',pady=3);ttk.Label(row,text=label,style='Card.TLabel').pack(side='left');ttk.Entry(row,textvariable=var,width=7).pack(side='right')
        self.prepare_btn=ttk.Button(side,text='Préparer et afficher',style='Accent.TButton',command=lambda:self.compute(False));self.prepare_btn.pack(fill='x',pady=(12,5));ttk.Button(side,text='Comparer les méthodes',command=lambda:self.tabs.select(self.analysis_panel)).pack(fill='x',pady=3);self.next_btn=ttk.Button(side,text='Optimiser ce dessin',command=lambda:self.tabs.select(self.optimization));self.next_btn.pack(fill='x',pady=4)
        support_bar=ttk.Frame(f);support_bar.grid(row=2,column=0,columnspan=2,sticky='ew',pady=(8,0))
        ttk.Label(support_bar,text='Support réel (mm)',style='CardHeading.TLabel').pack(side='left',padx=5)
        for label,var in [('L',self.sw),('H',self.sh),('Marge',self.margin),('X',self.sx),('Y',self.sy)]:
            ttk.Label(support_bar,text=label).pack(side='left',padx=(8,2));ttk.Entry(support_bar,textvariable=var,width=5).pack(side='left')
        ttk.Button(support_bar,text='Centrer',command=self.center_support).pack(side='right',padx=5);ttk.Checkbutton(support_bar,text='Miroir (impression)',variable=self.mirror).pack(side='right',padx=5)
        controls=ttk.Frame(f);controls.grid(row=3,column=0,columnspan=2,sticky='ew',pady=4)
        self.orientation_status=ttk.Label(controls,textvariable=self.orientation_label);self.orientation_status.pack(side='left',padx=5)
        self.rotate_btn=ttk.Button(controls,text='Tourner 90°',command=self.rotate_drawing);self.rotate_btn.pack(side='left',padx=5)
        self.fit_btn=ttk.Button(controls,text='Ajuster à la zone utile',command=self.fit_support);self.fit_btn.pack(side='left',padx=5)
        self.reset_size_btn=ttk.Button(controls,text='Taille d’origine',command=self.reset_size);self.reset_size_btn.pack(side='left',padx=5)
        duplication=ttk.Frame(f);duplication.grid(row=4,column=0,columnspan=2,sticky='ew',pady=4)
        self.duplicate_btn=ttk.Button(duplication,text='Deux exemplaires (haut/bas)',command=self.toggle_duplicate);self.duplicate_btn.pack(side='left',padx=5)
        ttk.Label(duplication,text='Espacement (mm)').pack(side='left',padx=(8,3));gap_entry=ttk.Entry(duplication,textvariable=self.gap,width=6);gap_entry.pack(side='left');gap_entry.bind('<Return>',lambda _:self.compute(False))
        ttk.Label(duplication,text='Exporter').pack(side='left',padx=(12,3));self.copy_box=ttk.Combobox(duplication,textvariable=self.copy_export,values=('Tous','A (haut)','B (bas)'),width=12,state='disabled');self.copy_box.pack(side='left')
        ttk.Label(f,textvariable=self.support_status,wraplength=950).grid(row=5,column=0,columnspan=2,sticky='w',pady=4)
        right=ttk.Frame(f,style='Card.TFrame',padding=14);right.grid(row=1,column=1,sticky='nsew');right.columnconfigure(0,weight=1);right.rowconfigure(1,weight=1)
        head=ttk.Frame(right,style='Card.TFrame');head.grid(row=0,column=0,sticky='ew',pady=(0,6));ttk.Label(head,text='Loupe — affichage seulement',style='CardHeading.TLabel').pack(anchor='w');tools=ttk.Frame(head,style='Card.TFrame');tools.pack(anchor='w');self.creation_canvas=tk.Canvas(right,bg='#f9fbfa',highlightthickness=1,highlightbackground=LINE);self.creation_canvas.grid(row=1,column=0,sticky='nsew');self.creation_canvas.bind('<Configure>',lambda _:render_job(self.creation_canvas,self.original,physical=True));self.creation_view=Viewport(self.creation_canvas,lambda:render_job(self.creation_canvas,self.original,physical=True),tools)
        ttk.Label(right,textvariable=self.summary,style='CardHeading.TLabel',wraplength=680).grid(row=2,column=0,sticky='w',pady=(10,3));ttk.Label(right,textvariable=self.message,style='CardMuted.TLabel',wraplength=680).grid(row=3,column=0,sticky='w');self.original_export=ttk.Button(right,text='Exporter le tracé',command=lambda:self.export(self.original));self.original_export.grid(row=4,column=0,sticky='e',pady=(8,0))
    def build_optimization(self):
        f=self.optimization;f.columnconfigure(0,weight=1);f.rowconfigure(3,weight=1)
        bar=ttk.Frame(f);bar.grid(row=0,column=0,sticky='ew',pady=(0,10));ttk.Label(bar,text='Optimiser le parcours',style='Title.TLabel').pack(side='left');self.optimize_btn=ttk.Button(bar,text='Calculer et comparer',style='Accent.TButton',command=lambda:self.compute(True));self.optimize_btn.pack(side='right');self.opt_export=ttk.Button(bar,text='Exporter le résultat',command=lambda:self.export(self.optimized));self.opt_export.pack(side='right',padx=7)
        opts=ttk.Frame(f);opts.grid(row=1,column=0,sticky='ew');ttk.Checkbutton(opts,text='Conserver l’ordre et le sens des traits',variable=self.keep).pack(side='left');ttk.Checkbutton(opts,text='Afficher les déplacements hors encre',variable=self.show_dry,command=lambda:render_job(self.opt_canvas,self.optimized,self.show_dry.get(),physical=True)).pack(side='right');
        metrics=ttk.Frame(f);metrics.grid(row=2,column=0,sticky='ew',pady=10)
        for i,label in enumerate(('Trajet hors encre','Gain hors encre','Nombre de traits')):
            metrics.columnconfigure(i,weight=1);card=ttk.Frame(metrics,style='Card.TFrame',padding=12);card.grid(row=0,column=i,sticky='ew',padx=(0,8 if i<2 else 0));ttk.Label(card,text=label,style='CardMuted.TLabel').pack(anchor='w');ttk.Label(card,textvariable=self.stats_values[i],style='Metric.TLabel').pack(anchor='w')
        content=ttk.Frame(f,style='Card.TFrame',padding=12);content.grid(row=3,column=0,sticky='nsew');content.rowconfigure(0,weight=1);content.columnconfigure(0,weight=1);self.opt_canvas=tk.Canvas(content,bg='#f9fbfa',highlightthickness=1,highlightbackground=LINE);self.opt_canvas.grid(row=0,column=0,sticky='nsew');self.opt_canvas.bind('<Configure>',lambda _:render_job(self.opt_canvas,self.optimized,self.show_dry.get(),physical=True));tools=ttk.Frame(opts);tools.pack(side='left',padx=8);self.opt_view=Viewport(self.opt_canvas,lambda:render_job(self.opt_canvas,self.optimized,self.show_dry.get(),physical=True),tools);ttk.Label(content,textvariable=self.opt_message,style='CardMuted.TLabel',wraplength=950).grid(row=1,column=0,sticky='w',pady=(7,0));self.machine_btn=ttk.Button(content,text='Voir dans Machine',command=lambda:self.tabs.select(self.machine));self.machine_btn.grid(row=2,column=0,sticky='e',pady=(7,0))
    def pick(self):
        path=filedialog.askopenfilename(parent=self,filetypes=TYPES)
        if path:self.load_source(path)
    def load_reference(self):self.save_prefs();self.mode.set('contour');self.width.set('12');self.threshold.set(145);self.invert.set(False);self.bloc.set('0');self.x.set('0');self.y.set('0');self.rotation.set(0);self.fit_scale.set('1');self.centered.set(False);self.duplicate.set(False);self.gap.set('10');self.copy_export.set('Tous');self.load_source(HERE/'reference-test.png',remember=False)
    def toggle_duplicate(self):
        if self.busy or not self.source.get():return
        self.duplicate.set(not self.duplicate.get());self.copy_export.set('Tous');self.invalidate();self.compute(False)
    def center_support(self):
        if self.busy or not self.original:messagebox.showinfo('Centrer','Préparez le dessin, puis cliquez sur Centrer.',parent=self);return
        self.centered.set(True);self.x.set('0');self.y.set('0');self.compute(False)
    def rotate_drawing(self):
        if self.busy or not self.source.get():return
        self.rotation.set((self.rotation.get()+90)%360);self.compute(False)
    def fit_support(self):
        if self.busy or not self.original:messagebox.showinfo('Ajuster','Préparez le dessin, puis cliquez sur Ajuster à la zone utile.',parent=self);return
        if self.duplicate.get():self.compute(False);return
        x0,y0,x1,y1=self.original['placement']['bounds'];scale=float(self.fit_scale.get());w=(x1-x0)/scale;h=(y1-y0)/scale
        uw,uh=self.original['placement']['usable'];ratio=min(1.,uw/w if w>0 else 1.,uh/h if h>0 else 1.)
        self.fit_scale.set(repr(ratio));self.centered.set(True);self.x.set('0');self.y.set('0');self.compute(False)
    def reset_size(self):
        if self.busy or not self.source.get():return
        self.fit_scale.set('1');self.compute(False)
    def save_prefs(self):
        if self.source.get():
            vals=dict(zip(('mode','width','threshold','invert','bloc','x','y','pen','candidate','sw','sh','margin','sx','sy','mirror','rotation','fit_scale','centered','duplicate','gap'),self.config()[1:]));vals['keep']=self.keep.get()
            self.catalog.settings(self.source.get(),vals)
    def restore_prefs(self,path):
        data=self.catalog.items.get(str(Path(path).resolve()).casefold(),{}).get('settings',{})
        defaults={'mode':'auto','width':'180','threshold':145,'invert':False,'bloc':'0','x':'0','y':'0','pen':'0,35','keep':False,'mirror':False,'rotation':0,'fit_scale':'1','centered':False,'duplicate':False,'gap':'10'}
        for k,v in defaults.items():getattr(self,k).set(data.get(k,v))
        for k in ('sw','sh','margin','sx','sy'):
            if k in data:getattr(self,k).set(data[k])
        self.candidate_choice=data.get('candidate','auto');return bool(data)
    def load_source(self,path,remember=True,center_if_fits=False):
        p=Path(path).resolve()
        if not p.is_file():messagebox.showerror('Fichier introuvable',str(p),parent=self);return
        if remember:
            try:self.save_prefs();self.catalog.touch(p);self.library.refresh()
            except (OSError,ValueError) as e:messagebox.showwarning('Bibliothèque',str(e),parent=self)
        self.creation_view.reset(redraw=False);self.opt_view.reset(redraw=False)
        for canvas in self.analysis_panel.canvases:canvas.viewport.reset(redraw=False)
        agenda.trace('Ouverture',p)
        self.candidate_choice='auto';self.source.set(str(p));self.selected_name.set(p.name);self.tabs.select(self.creation)
        self.copy_export.set('Tous')
        restored=self.restore_prefs(p) if remember else False
        fixed=False
        if p.suffix.lower()=='.json':
            try:
                data=json.loads(p.read_text(encoding='utf-8-sig'));fixed=data.get('format')=='atelier-route-mm-v1' and bool(data.get('copy_export') or data.get('duplicate'))
            except (OSError,ValueError,TypeError,AttributeError):pass
        if not restored:self.centered.set(not fixed);self.x.set('0');self.y.set('0')
        if not self.busy:self.compute(False,auto_place=not fixed)
        else:self.pending='create' if fixed else 'auto';self.message.set('Le calcul précédent se termine ; préparation à suivre.')
    def config(self):return (self.source.get(),self.mode.get(),self.width.get(),str(self.threshold.get()),self.invert.get(),self.bloc.get(),self.x.get(),self.y.get(),self.pen.get(),self.candidate_choice,self.sw.get(),self.sh.get(),self.margin.get(),self.sx.get(),self.sy.get(),self.mirror.get(),self.rotation.get(),self.fit_scale.get(),self.centered.get(),self.duplicate.get(),self.gap.get())
    def apply_candidate(self,key):
        if self.busy:return
        self.candidate_choice=key;self.original=None;self.optimized=None;self.machine.set_job(None);self.clear_metrics();self.tabs.select(self.creation);self.compute(False)
    def mirror_changed(self,*_):
        if self._applying_placement:return
        if self.busy or not self.original:
            self.invalidate();self.message.set('Miroir modifié avec des réglages en attente : cliquez sur Préparer et afficher.');return
        if bool(self.original.get('mirror'))==self.mirror.get():return
        try:base=mirrored_job(self.original,self.rotation.get())
        except Exception as e:self.invalidate();self.message.set('Miroir à recalculer : '+str(e));return
        self.original=base;self.optimized=None;self.clear_metrics();render_job(self.creation_canvas,base,physical=True);render_job(self.opt_canvas,None);self.support_status.set(support_message(base['placement']));self.message.set('Miroir appliqué au tracé existant, sans nouvelle vectorisation.');self.opt_message.set('Calculez le parcours avec le miroir actuel.');self.machine.set_job(base if base['placement']['ok'] else None);self.update_buttons()
    def invalidate(self,*_):
        if self._applying_placement:return
        self.original=None;self.optimized=None;self.analysis=None;self.analysis_panel.show(None);self.summary.set('');self.support_status.set('Recalculer pour vérifier les marges du support.');self.message.set('Paramètres modifiés : préparez le dessin.');self.opt_message.set('Calculez le parcours avec les paramètres actuels.');self.clear_metrics();render_job(self.creation_canvas,None);render_job(self.opt_canvas,None);self.machine.set_job(None);self.update_buttons()
    def invalidate_optimization(self,*_):
        self.optimized=None;self.clear_metrics();self.opt_message.set('Paramètres d’optimisation modifiés : recalculer.');render_job(self.opt_canvas,None);self.machine.set_job(self.original if self.original and self.original.get('placement',{}).get('ok') else None);self.update_buttons()
    def clear_metrics(self):
        for v in self.stats_values:v.set('—')
    def compute(self,optimize,auto_place=False):
        if self.busy:return
        if not self.source.get():self.tabs.select(self.library);return
        try:
            cfg=self.config();order=self.keep.get();path,mode,width,threshold,invert,bloc,x,y,pen,choice,sw,sh,margin,sx,sy,mirror,rotation,fit_scale,centered,duplicate,gap=cfg;w=float(width.replace(',','.'));nib=float(pen.replace(',','.'));dx=float(x.replace(',','.'));dy=float(y.replace(',','.'));b=int(bloc);th=int(threshold)
            support=placement(*(float(v.replace(',','.')) for v in (sw,sh,margin,sx,sy)));scale=float(fit_scale);spacing=float(gap.replace(',','.')) if duplicate else 10.;center=(support['ox']+support['width']/2,support['oy']+support['height']/2) if centered else None
            if not all(math.isfinite(v) for v in (w,dx,dy,nib)) or b<0 or not 1<=th<=254 or not .05<=nib<=3:raise ValueError('Paramètres numériques invalides.')
        except (ValueError,tk.TclError) as e:messagebox.showerror('Réglage invalide',str(e),parent=self);return
        self.busy=True;self.update_buttons();(self.opt_message if optimize else self.message).set('Calcul en cours, sans transmission à la machine…')
        cache=self.analysis_cache
        def work():
            try:
                auto=None;groups=None;selected=None;cache_key=None
                if mode=='auto' and Path(path).suffix.lower() in RASTER:
                    cache_key=(path,Path(path).stat().st_mtime,w,nib,invert)
                    auto=cache[1] if cache and cache[0]==cache_key else analyze_image(path,w,nib,invert)
                    selected=choice if any(c['method']==choice for c in auto['candidates']) else 'axe' if any(c['method']=='axe' for c in auto['candidates']) else auto['info']['recommendation'];cand=next(c for c in auto['candidates'] if c['method']==selected);groups=[(LABELS[selected],cand['paths'])]
                # Read/vectorise source once; placement and optimisation operate on the same groups.
                if groups is None:groups=load_file(path,mode,w,th,invert)
                rot,fac,cent,offx,offy=rotation,scale,center,dx,dy
                kw=dict(bloc=b,dx=offx,dy=offy,threshold=th,invert=invert,source_groups=groups,mirror=mirror,rotation=rot,scale_factor=fac,center=cent,duplicate=duplicate,gap=spacing,layout_support=support)
                base=prepare_job(path,mode,w,True,**kw);valid=validate_support(base,support);adjusted=None
                if auto_place and not duplicate and not valid['ok']:
                    rot,fac=auto_fit(valid['bounds'],support,rotation,scale)
                    cent=(support['ox']+support['width']/2,support['oy']+support['height']/2);offx=offy=0
                    kw.update(dx=0.,dy=0.,rotation=rot,scale_factor=fac,center=cent,duplicate=duplicate,gap=spacing,layout_support=support)
                    base=prepare_job(path,mode,w,True,**kw);adjusted=(rot,fac)
                result=prepare_job(path,mode,w,order,**kw) if optimize else None
                for job in (base,result):
                    if job:job['support']=support;job['placement']=validate_support(job,support);job['mirror']=mirror;job['rotation']=rot;job['scale_factor']=fac;job['centered']=cent is not None
                self.q.put((cfg,order,base,result,None,optimize,auto,cache_key,selected,adjusted))
            except Exception as e:self.q.put((cfg,order,None,None,str(e),optimize,None,None,None,None))
        threading.Thread(target=work,daemon=True).start()
    def poll(self):
        try:
            cfg,order,base,result,error,optimize,auto,cache_key,selected,adjusted=self.q.get_nowait();self.busy=False
            try:valid=(cfg==self.config())
            except tk.TclError:valid=False
            if valid:
                if error:(self.opt_message if optimize else self.message).set('Calcul impossible : '+error)
                else:
                    if adjusted is not None:
                        self._applying_placement=True
                        try:self.rotation.set(adjusted[0]);self.fit_scale.set('1' if adjusted[1]==1 else repr(adjusted[1]));self.centered.set(True);self.x.set('0');self.y.set('0')
                        finally:self._applying_placement=False
                    self.original=base;self.analysis=auto;self.orientation_label.set(f'{base.get("rotation",0)}° · taille {base.get("scale_factor",1)*100:.1f} %')
                    if auto:self.analysis_cache=(cache_key,auto);self.analysis_panel.show(auto,selected)
                    paths=flat_paths(base);xs,ys=zip(*(q for p in paths for q in p));m=base['mesures']['apres'];self.summary.set(f'{max(xs)-min(xs):.1f} × {max(ys)-min(ys):.1f} mm · {m["traits"]} traits · {m["encre_mm"]:.1f} mm de tracé');self.message.set(('Automatique : '+LABELS[selected]+'. La recommandation est proposée dans Analyse : seules les variantes choisies explicitement retirent des détails.' if selected else 'Dessin prêt. Choisissez Optimisation pour réduire les déplacements à vide.'));render_job(self.creation_canvas,base,physical=True)
                    if base.get('duplicate'):
                        layout=base['duplicate'];bb=layout['bounds']['A'];self.summary.set(f'Deux exemplaires A/B · {bb[2]-bb[0]:.1f} × {bb[3]-bb[1]:.1f} mm chacun · espacement {layout["gap_mm"]:g} mm · taille {base["scale_factor"]*layout["layout_scale"]*100:.1f} % par exemplaire')
                    if result and order==self.keep.get():
                        self.optimized=result;a=result['mesures']['apres'];b=result['mesures']['avant'];self.stats_values[0].set(f'{b["vide_mm"]:.0f} → {a["vide_mm"]:.0f} mm');self.stats_values[1].set(f'{result["mesures"]["gain_vide_pct"]:.1f} %');self.stats_values[2].set(f'{b["traits"]} → {a["traits"]}');self.opt_message.set(f'{a["encre_mm"]:.1f} mm de tracé conservé · ordre et géométrie vérifiés · les pointillés représentent le feutre levé. Le temps réel n’est pas estimé.');render_job(self.opt_canvas,result,self.show_dry.get(),physical=True)
                    agenda.trace("Optimisation" if result and order==self.keep.get() else "Préparation",self.source.get(),result if result and order==self.keep.get() else base, f"Mode {self.mode.get()} • largeur demandée {self.width.get()} mm • seuil {self.threshold.get()} • pointe {self.pen.get()} mm")
                    self.support_status.set(support_message(base['placement'])+(' Ajustement automatique : orientation '+str(base['rotation'])+'°, taille '+f'{base["scale_factor"]*100:.1f} %.' if adjusted is not None else '')+(' Utilisez Tourner 90° ou Ajuster à la zone utile.' if not base['placement']['ok'] else ''));self.machine.set_job((self.optimized or self.original) if base['placement']['ok'] else None)
            self.update_buttons()
            if self.pending:
                pending=self.pending;self.pending=None;self.compute(False,auto_place=(pending=='auto'))
        except queue.Empty:pass
        self.after(75,self.poll)
    def update_buttons(self):
        def state(b,ok):b.configure(state='normal' if ok else 'disabled')
        state(self.duplicate_btn,not self.busy and bool(self.source.get()));self.duplicate_btn.configure(text='Revenir à un seul exemplaire' if self.duplicate.get() else 'Deux exemplaires (haut/bas)');self.copy_box.configure(state='readonly' if self.duplicate.get() and self.original and not self.busy else 'disabled')
        state(self.rotate_btn,not self.busy and bool(self.source.get()));state(self.fit_btn,not self.busy and bool(self.original));state(self.reset_size_btn,not self.busy and bool(self.source.get()))
        state(self.prepare_btn,not self.busy and bool(self.source.get()));state(self.next_btn,bool(self.original) and not self.busy);state(self.optimize_btn,not self.busy and bool(self.source.get()));state(self.original_export,bool(self.original) and not self.busy);state(self.opt_export,bool(self.optimized) and not self.busy);state(self.machine_btn,bool(self.optimized) and self.optimized.get('placement',{}).get('ok',False) and not self.busy)
    def export(self,job):
        if not job:return
        if job.get('duplicate'):job=selected_copy(job,self.copy_export.get())
        out=filedialog.asksaveasfilename(parent=self,defaultextension='.svg',initialfile=Path(self.source.get()).stem+'-atelier.svg',filetypes=[('Tracé SVG','*.svg'),('Plan JSON','*.json'),('Plan Curio placé (source compatible)','*.curio.json')])
        if not out:return
        try:
            if Path(out).resolve()==Path(self.source.get()).resolve():raise ValueError('Choisissez un nouveau nom, différent de la source.')
            if job.get('placement') and not job['placement']['ok'] and not messagebox.askyesno('Dépassement du support','Le dessin dépasse les marges. Exporter ce brouillon malgré tout (sans essai machine) ?',parent=self):return
            write(job,out);
            try:self.catalog.record_export(self.source.get(),out)
            except OSError:pass
            agenda.trace("Fichier exporté",out,job,"Source • "+self.source.get())
            self.message.set('Exporté : '+Path(out).name);self.opt_message.set('Exporté : '+Path(out).name)
        except Exception as e:messagebox.showerror('Export impossible',str(e),parent=self)
    def on_close(self):
        if getattr(getattr(self,'pen_panel',None),'busy',False):messagebox.showinfo('Tracé en cours','Demandez l’arrêt, attendez la fin de la communication et vérifiez la Curio avant de fermer.',parent=self);return
        if self.machine.busy:messagebox.showinfo('Opération en cours','Attendez la fin de la communication ou arrêtez le test.',parent=self);return
        try:self.save_prefs()
        except (OSError,ValueError,tk.TclError):pass
        self.machine.dev.close();self._closing=True
        for callback in self.tk.splitlist(self.tk.call('after','info')):self.tk.call('after','cancel',callback)
        self.destroy()

if __name__=='__main__':
    if len(sys.argv)>1 and sys.argv[1]=='--test':
        import unittest
        suite=unittest.TestLoader().loadTestsFromNames(['test_unified','test_automatic','test_curio_connection','test_rfcomm','test_v08','test_pen_job','test_lettering','test_multiselect','test_placement','test_duplicate','test_viewport']);result=unittest.TextTestRunner(verbosity=2).run(suite);sys.exit(not result.wasSuccessful())
    elif len(sys.argv)>1:
        from plan import main
        main()
    else:
        Atelier().mainloop()
