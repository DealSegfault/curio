"""French offline text/pochoir editor. Export only."""
import tkinter as tk
from tkinter import ttk,filedialog,messagebox
from PIL import ImageTk,Image
from pathlib import Path
import threading,queue
from lettering import create,export_svg,installed_fonts

class LetterPanel(ttk.Frame):
    def __init__(self,parent,app):
        super().__init__(parent,padding=16);self.app=app;self.result=None;self.busy=False;self.q=queue.Queue();self.photo=None
        self.text=tk.StringVar(value='L’ERMITE IX');self.font=tk.StringVar(value='Stencil');self.height=tk.StringVar(value='20');self.angle=tk.StringVar(value='0');self.stencil=tk.BooleanVar(value=True);self.status=tk.StringVar(value='Saisir le texte puis Préparer. Le mode pochoir impose la police Stencil.')
        ttk.Label(self,text='Lettrage et pochoirs',style='Title.TLabel').pack(anchor='w')
        ttk.Label(self,text='Préparer des contours vectoriels de lettres et chiffres. Aucun ordre de découpe ou de gravure n’est envoyé.',wraplength=950).pack(anchor='w',pady=8)
        row=ttk.Frame(self);row.pack(fill='x',pady=6);ttk.Label(row,text='Texte').pack(side='left',padx=5);entry=ttk.Entry(row,textvariable=self.text,font=('Segoe UI',15));entry.pack(side='left',expand=True,fill='x',padx=5)
        row=ttk.Frame(self);row.pack(fill='x',pady=8)
        ttk.Checkbutton(row,text='Pochoir : ponts intégrés',variable=self.stencil).pack(side='left',padx=5)
        ttk.Label(row,text='Police').pack(side='left',padx=(10,3));self.font_box=ttk.Combobox(row,textvariable=self.font,values=installed_fonts(),state='disabled',width=19);self.font_box.pack(side='left')
        ttk.Label(row,text='Hauteur du texte (mm)').pack(side='left',padx=(12,3));ttk.Entry(row,textvariable=self.height,width=7).pack(side='left')
        ttk.Label(row,text='Rotation (°)').pack(side='left',padx=(12,3));ttk.Entry(row,textvariable=self.angle,width=7).pack(side='left')
        row=ttk.Frame(self);row.pack(fill='x',pady=8);self.go=ttk.Button(row,text='Préparer et vérifier',style='Accent.TButton',command=self.calculate);self.go.pack(side='left');self.save=ttk.Button(row,text='Exporter le SVG',command=self.export,state='disabled');self.save.pack(side='left',padx=8)
        self.canvas=tk.Canvas(self,bg='white',highlightthickness=1,highlightbackground='#c8d8d6');self.canvas.pack(fill='both',expand=True);self.canvas.bind('<Configure>',lambda _:self.render())
        ttk.Label(self,textvariable=self.status,wraplength=950,style='CardHeading.TLabel').pack(anchor='w',pady=8)
        ttk.Label(self,text='Noir = parties à découper ; blanc = matière conservée ; orange = îlot potentiellement détaché. La vérification est géométrique approximative, pas une garantie de résistance physique des ponts. Faire un essai sur une chute.',wraplength=950).pack(anchor='w')
        for v in (self.text,self.font,self.height,self.angle,self.stencil):v.trace_add('write',self.invalidate)
        self.after(125,self.poll)
    def config(self):
        return self.text.get(),self.font.get(),self.height.get(),self.angle.get(),self.stencil.get()
    def invalidate(self,*_):
        self.result=None;self.save.configure(state='disabled');self.font_box.configure(state='disabled' if self.stencil.get() else 'readonly')
        self.canvas.delete('all');self.status.set('Paramètres modifiés : recalculer.')
    def calculate(self):
        if self.busy:return
        cfg=self.config();self.invalidate();self.busy=True;self.go.configure(state='disabled');self.status.set('Conversion du texte en chemins vectoriels…')
        def work():
            try:
                text,font,height,angle,stencil=cfg
                r=create(text,font,float(height.replace(',','.')),float(angle.replace(',','.')),stencil)
                self.q.put((cfg,r,None))
            except Exception as e:self.q.put((cfg,None,str(e)))
        threading.Thread(target=work,daemon=True).start()
    def poll(self):
        try:
            cfg,r,e=self.q.get_nowait();self.busy=False;self.go.configure(state='normal')
            if cfg==self.config():
                if e:self.status.set('Impossible : '+e)
                else:
                    self.result=r;i=r['info'];self.status.set(f"{i['font']} · {i['width']:.1f} × {i['height']:.1f} mm · "+('Pas d’îlot détecté à cette échelle ; vérifier les ponts sur une chute.' if i['stencil'] else 'Îlots détachés possibles : ce modèle n’est pas garanti pour un pochoir.' if i['island_pixels'] else 'Contours simples, aucune garantie de pontage.'));self.save.configure(state='normal');self.render()
        except queue.Empty:pass
        self.after(125,self.poll)
    def render(self):
        self.canvas.delete('all')
        if not self.result:return
        im=self.result['preview'].copy();im.thumbnail((max(10,self.canvas.winfo_width()-20),max(10,self.canvas.winfo_height()-20)),Image.Resampling.LANCZOS)
        self.photo=ImageTk.PhotoImage(im,master=self.canvas);self.canvas.create_image(self.canvas.winfo_width()/2,self.canvas.winfo_height()/2,image=self.photo)
    def export(self):
        if not self.result:return
        i=self.result['info']
        if not i['stencil'] and i['island_pixels'] and not messagebox.askyesno('Contreformes isolées','Ce texte contient des îlots potentiellement détachés. Exporter ce brouillon non garanti pour pochoir ?',parent=self):return
        n=filedialog.asksaveasfilename(parent=self,defaultextension='.svg',initialfile='lettrage-pochoir.svg' if i['stencil'] else 'lettrage-contours.svg',filetypes=[('SVG vectoriel','*.svg')])
        if n:
            try:export_svg(self.result,n);self.status.set('SVG enregistré : '+Path(n).name+' — aucune découpe lancée.')
            except Exception as e:messagebox.showerror('Export impossible',str(e),parent=self)
