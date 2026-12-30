"""Atelier Trait — prototype Windows indépendant pour la Curio 2."""
import math
import os
from pathlib import Path
import queue
import subprocess
import sys
import tempfile
import threading
import time
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from PIL import Image, ImageTk
from curio import Curio, bluetooth_ports
from vector import prepare, trace_contours, dimensions, perimeter, export_svg
from test_image import reference, reference_job

INKSCAPE = Path(r"C:\Program Files\Inkscape\bin\inkscape.com")
BG, WHITE, INK, SOFT, ACCENT, BORDER = "#f2f4f4", "#ffffff", "#172b32", "#5c6e73", "#126c68", "#d8e2e4"


class Atelier(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Atelier Trait — Curio 2 | 0.4")
        self.geometry("1170x790")
        self.minsize(975,650)
        self.configure(bg=BG)
        self.dev=Curio(); self.connected=False; self.busy=False; self.tracing=False; self.events=queue.Queue(); self.cancel=threading.Event()
        self.image=prepare(reference());self.paths=[];self.photo=None;self.source="Image de référence";self.pending=None
        self.port=tk.StringVar();self.device_text=tk.StringVar(value="Hors connexion")
        self.state_text=tk.StringVar(value="Vérifie la connexion Bluetooth")
        self.threshold=tk.IntVar(value=145);self.threshold_label=tk.StringVar(value="145")
        self.width_mm=tk.StringVar(value="12");self.invert=tk.BooleanVar(value=False);self.view=tk.StringVar(value="Contours")
        self.clear_plate=tk.BooleanVar(value=False);self.stats=tk.StringVar();self.note=tk.StringVar(value="")
        self.build();self.refresh_ports();self.retrace();self.after(80,self.pump);self.after(5000,self.poll_health)
        self.protocol("WM_DELETE_WINDOW",self.on_close)

    def build(self):
        style=ttk.Style(self);style.theme_use("clam")
        style.configure("TFrame",background=BG);style.configure("Card.TFrame",background=WHITE)
        style.configure("TLabel",background=WHITE,foreground=INK,font=("Segoe UI",10))
        style.configure("Muted.TLabel",background=WHITE,foreground=SOFT,font=("Segoe UI",9))
        style.configure("Heading.TLabel",background=WHITE,foreground=INK,font=("Segoe UI Semibold",13))
        style.configure("Accent.TButton",background=ACCENT,foreground=WHITE,borderwidth=0,padding=(12,9),font=("Segoe UI Semibold",10))
        style.map("Accent.TButton",background=[("active","#0c5552"),("disabled","#b1bdbb")],foreground=[("disabled","#f4f7f6")])
        style.configure("TButton",background="#edf3f3",foreground=INK,padding=(10,7),borderwidth=1,font=("Segoe UI",10))
        style.configure("TCheckbutton",background=WHITE,foreground=INK,font=("Segoe UI",10))
        style.configure("TRadiobutton",background=WHITE,foreground=INK,font=("Segoe UI",10))
        style.configure("TEntry",padding=5);style.configure("TCombobox",padding=5)
        top=tk.Frame(self,bg="#15373d",height=78);top.pack(fill="x");top.pack_propagate(False)
        tk.Label(top,text="Atelier Trait",font=("Segoe UI Semibold",23),fg=WHITE,bg="#15373d").pack(side="left",padx=(24,12))
        tk.Label(top,text="CURIO 2   /   0.4",font=("Segoe UI",11),fg="#b7d9d4",bg="#15373d").pack(side="left")
        tk.Label(top,text="LOCAL · OPEN SOURCE",font=("Segoe UI Semibold",10),fg="#b7d9d4",bg="#15373d").pack(side="right",padx=24)
        body=ttk.Frame(self,padding=16);body.pack(fill="both",expand=True)
        body.columnconfigure(0,weight=0,minsize=305);body.columnconfigure(1,weight=1);body.rowconfigure(0,weight=1)
        rail=ttk.Frame(body,style="Card.TFrame",padding=16);rail.grid(row=0,column=0,sticky="nsew",padx=(0,12))
        def title(text):ttk.Label(rail,text=text,style="Heading.TLabel").pack(anchor="w",pady=(0,6))
        title("Connexion Bluetooth")
        self.port_box=ttk.Combobox(rail,textvariable=self.port,state="readonly",width=24);self.port_box.pack(fill="x");self.port_box.bind("<<ComboboxSelected>>",lambda _:self.update_buttons())
        port_actions=ttk.Frame(rail,style="Card.TFrame");port_actions.pack(fill="x",pady=8)
        self.connect_button=ttk.Button(port_actions,text="Connecter",style="Accent.TButton",command=self.connect);self.connect_button.pack(side="left",fill="x",expand=True)
        self.refresh_button=ttk.Button(port_actions,text="Actualiser",command=self.refresh_ports);self.refresh_button.pack(side="left",padx=(6,0))
        self.indicator=tk.Label(rail,textvariable=self.device_text,bg="#e9f1f0",fg="#335f5c",font=("Segoe UI Semibold",11),wraplength=255,justify="left",padx=10,pady=9);self.indicator.pack(fill="x",pady=(2,6))
        ttk.Label(rail,textvariable=self.state_text,style="Muted.TLabel",wraplength=260).pack(anchor="w",pady=(0,8))
        self.status_button=ttk.Button(rail,text="Lire l'état et la position",command=self.read_state);self.status_button.pack(fill="x")
        ttk.Separator(rail).pack(fill="x",pady=16)
        title("Essais sur la machine")
        ttk.Checkbutton(rail,text="Outils retirés, plateau vide",variable=self.clear_plate,command=self.update_buttons).pack(anchor="w",pady=(1,8))
        self.move_button=ttk.Button(rail,text="Déplacement 5 mm",command=self.move_test);self.move_button.pack(fill="x",pady=(0,6))
        self.trace_button=ttk.Button(rail,text="Tracer l'image à vide",command=self.trace_test);self.trace_button.pack(fill="x",pady=(0,6))
        self.stop_button=ttk.Button(rail,text="Interrompre après le segment",command=self.stop_test);self.stop_button.pack(fill="x",pady=(0,8))
        ttk.Label(rail,text="Essais limités à 20 × 20 mm et 24 sommets. Utilise l'arrêt de la machine en cas de problème.",style="Muted.TLabel",wraplength=260).pack(anchor="w")
        ttk.Separator(rail).pack(fill="x",pady=14)
        title("Journal")
        self.log=tk.Text(rail,height=6,wrap="word",font=("Consolas",9),bg="#f1f5f4",fg=INK,relief="flat",padx=7,pady=7,state="disabled")
        self.log.pack(fill="both",expand=True)

        right=ttk.Frame(body,style="Card.TFrame",padding=14);right.grid(row=0,column=1,sticky="nsew");right.rowconfigure(2,weight=1);right.columnconfigure(0,weight=1)
        actions=ttk.Frame(right,style="Card.TFrame");actions.grid(row=0,column=0,sticky="ew")
        ttk.Button(actions,text="Ouvrir une image",style="Accent.TButton",command=self.open_image).pack(side="left")
        ttk.Button(actions,text="Exemple",command=self.load_reference).pack(side="left",padx=6)
        self.export_button=ttk.Button(actions,text="Exporter SVG",command=self.save_svg);self.export_button.pack(side="right")
        settings=ttk.Frame(right,style="Card.TFrame");settings.grid(row=1,column=0,sticky="ew",pady=12)
        ttk.Label(settings,text="Seuil noir/blanc").pack(side="left")
        ttk.Scale(settings,from_=1,to=254,variable=self.threshold,command=self.schedule_trace,length=130).pack(side="left",padx=8)
        ttk.Label(settings,textvariable=self.threshold_label,width=4).pack(side="left")
        ttk.Checkbutton(settings,text="Inverser",variable=self.invert,command=self.retrace).pack(side="left",padx=8)
        ttk.Label(settings,text="Largeur (mm)").pack(side="left",padx=(5,3))
        entry=ttk.Entry(settings,textvariable=self.width_mm,width=7);entry.pack(side="left");entry.bind("<KeyRelease>",lambda event:self.update_stats())
        viewer=ttk.Frame(right,style="Card.TFrame");viewer.grid(row=2,column=0,sticky="nsew");viewer.rowconfigure(1,weight=1);viewer.columnconfigure(0,weight=1)
        view_bar=ttk.Frame(viewer,style="Card.TFrame");view_bar.grid(row=0,column=0,sticky="ew",pady=(0,8))
        self.source_label=ttk.Label(view_bar,text=self.source,style="Heading.TLabel");self.source_label.pack(side="left")
        for value in ("Contours","Original"):
            ttk.Radiobutton(view_bar,text=value,variable=self.view,value=value,command=self.render).pack(side="right",padx=5)
        self.canvas=tk.Canvas(viewer,background="#e8edee",highlightthickness=1,highlightbackground=BORDER);self.canvas.grid(row=1,column=0,sticky="nsew");self.canvas.bind("<Configure>",lambda e:self.render())
        ttk.Label(right,textvariable=self.stats).grid(row=3,column=0,sticky="w",pady=(12,2))
        ttk.Label(right,textvariable=self.note,style="Muted.TLabel",wraplength=760).grid(row=4,column=0,sticky="w")

    def log_line(self,message):
        self.log.configure(state="normal");self.log.insert("end",message+"\n");self.log.see("end");self.log.configure(state="disabled")

    def refresh_ports(self):
        ports=bluetooth_ports();names=[p.device for p in ports];self.port_box.configure(values=names)
        if self.port.get() not in names:
            # Prefer the paired Curio seen on this computer; never probe other ports.
            preferred=next((p.device for p in ports if "001B41CC01ED" in p.hwid.upper()),"")
            self.port.set(preferred or (names[0] if len(names)==1 else ""))
        self.log_line(f"{len(names)} port(s) Bluetooth sortant(s)");self.update_buttons()

    def update_buttons(self):
        def state(button,enabled):button.configure(state="normal" if enabled else "disabled")
        state(self.connect_button,not self.busy and bool(self.port.get()));self.connect_button.configure(text="Déconnecter" if self.connected else "Connecter")
        self.port_box.configure(state="disabled" if self.connected or self.busy else "readonly")
        state(self.refresh_button,not self.busy and not self.connected)
        state(self.status_button,self.connected and not self.busy)
        valid=self.connected and not self.busy and self.clear_plate.get()
        state(self.move_button,valid);state(self.trace_button,valid);state(self.stop_button,self.busy and self.tracing)

    def run(self,fn,done):
        if self.busy:return
        self.busy=True;self.cancel.clear();self.update_buttons()
        def work():
            try:self.events.put(("done",done,fn()))
            except Exception as exc:self.events.put(("error",str(exc)))
        threading.Thread(target=work,daemon=True).start()

    def pump(self):
        try:
            while True:
                event=self.events.get_nowait()
                if event[0]=="log":self.log_line(event[1]);continue
                self.busy=False;self.tracing=False
                if event[0]=="done":event[1](event[2])
                else:
                    self.state_text.set(event[1]);self.log_line("Échec : "+event[1])
                    self.connected=bool(self.dev.firmware)
                    if not self.connected:
                        self.device_text.set("Liaison perdue ; position inconnue")
                self.update_buttons()
        except queue.Empty:pass
        self.after(80,self.pump)

    def connect(self):
        if self.connected:
            self.run(self.dev.close,lambda _:self.disconnected());return
        port=self.port.get()
        self.state_text.set("Connexion en cours… Windows peut prendre quelques secondes.")
        def work():
            last=None
            for attempt in range(1):
                try:return self.dev.connect(port)
                except Exception as exc:
                    last=exc;self.events.put(("log",f"Tentative {attempt+1} : {exc}"));time.sleep(1)
            raise RuntimeError(f"Connexion impossible : {last}. Réessaie dans quelques secondes.")
        def success(fw):
            self.connected=True;self.device_text.set(fw+" | RFCOMM "+port);self.state_text.set("Machine identifiée. Liaison ouverte.");self.log_line("Firmware : "+fw)
        self.run(work,success)

    def disconnected(self):
        self.connected=False;self.device_text.set("Hors connexion");self.state_text.set("Liaison fermée.")

    def poll_health(self):
        # Scheduled only between serialized jobs; no polling during motion.
        if self.connected and not self.busy:
            def success(result):
                _,label=result
                self.device_text.set(f"{self.dev.firmware} | RFCOMM | {label} ({time.strftime('%H:%M:%S')})")
            self.run(self.dev.status, success)
        self.after(5000,self.poll_health)

    def read_state(self):
        self.state_text.set("Lecture en cours…")
        def work():return self.dev.status(),self.dev.position()
        def success(result):
            (_,label),pos=result;self.state_text.set(f"{label} · position logique brute : {pos[0]}, {pos[1]} ({time.strftime('%H:%M:%S')})");self.log_line(f"{label} · position {pos}")
        self.run(work,success)

    def report(self,message):self.events.put(("log",message))

    def move_test(self):
        if not self.clear_plate.get():return
        self.state_text.set("Déplacement puis retour en cours…")
        self.run(lambda:self.dev.small_move_test(self.report),lambda _:(self.state_text.set("Déplacement et retour confirmés."),self.log_line("Déplacement validé.")))

    def trace_test(self):
        if not self.clear_plate.get():return
        if not self.paths:messagebox.showerror("Test","Aucun contour.");return
        if sum(map(len,self.paths))>24:messagebox.showinfo("Test à vide","Utilise un dessin simple (24 sommets maximum) ou l'image de référence.");return
        scale=340/max(self.image.size)
        units=[[(60+round(x*scale),60+round(y*scale)) for x,y in path] for path in self.paths]
        self.state_text.set("Tracé mécanique à vide en cours…")
        self.tracing=True
        self.run(lambda:self.dev.trace_empty(units,self.report,self.cancel.is_set),lambda _:(self.state_text.set("Tracé et retour confirmés."),self.log_line("Test à vide terminé.")))

    def stop_test(self):self.cancel.set();self.log_line("Arrêt demandé entre les segments. Pour un arrêt immédiat, utilise le bouton de la machine.")

    def open_image(self):
        name=filedialog.askopenfilename(filetypes=[("Images", "*.png *.jpg *.jpeg *.webp *.bmp *.tif *.tiff *.svg"),("Tous les fichiers","*.*")])
        if not name:return
        try:
            if Path(name).suffix.lower()==".svg":
                if not INKSCAPE.exists():raise RuntimeError("Inkscape est nécessaire pour l'aperçu SVG.")
                with tempfile.TemporaryDirectory() as folder:
                    png=Path(folder)/"preview.png"
                    subprocess.run([str(INKSCAPE),name,"--export-width=900",f"--export-filename={png}"],check=True,capture_output=True,timeout=25,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
                    with Image.open(png) as im:self.image=prepare(im)
                self.note.set("SVG importé comme image : les contours sont retracés et non conservés à l'identique.")
            else:
                with Image.open(name) as im:self.image=prepare(im)
                self.note.set("Contours de pixels vectorisés. Vérifie les détails fins avant utilisation.")
            self.source=Path(name).name;self.source_label.configure(text=self.source[:42]);self.retrace()
        except Exception as exc:messagebox.showerror("Import impossible",str(exc))

    def load_reference(self):
        self.image=prepare(reference());self.source="Image de référence";self.source_label.configure(text=self.source);self.width_mm.set("12");self.threshold.set(145);self.invert.set(False);self.retrace()

    def schedule_trace(self,_=None):
        self.threshold_label.set(str(self.threshold.get()))
        if self.pending:self.after_cancel(self.pending)
        self.pending=self.after(200,self.retrace)

    def retrace(self):
        self.pending=None;self.threshold_label.set(str(self.threshold.get()))
        try:self.paths=trace_contours(self.image,self.threshold.get(),self.invert.get(),2)
        except Exception as exc:self.paths=[];self.note.set(str(exc))
        self.update_stats();self.render()

    def update_stats(self):
        try:
            w,h=dimensions(self.image,float(self.width_mm.get().replace(",",".")))
            length=perimeter(self.paths,w/self.image.width)
            self.stats.set(f"{w:.1f} × {h:.1f} mm  ·  {len(self.paths)} contour(s)  ·  {length:.1f} mm de tracé")
            self.export_button.configure(state="normal" if self.paths else "disabled")
        except ValueError as exc:self.stats.set(str(exc));self.export_button.configure(state="disabled")

    def render(self):
        self.canvas.delete("all");w,h=self.image.size
        cw,ch=self.canvas.winfo_width(),self.canvas.winfo_height()
        scale=max(.01,min((cw-70)/w,(ch-70)/h));x0=(cw-w*scale)/2;y0=(ch-h*scale)/2
        self.canvas.create_rectangle(x0+4,y0+4,x0+w*scale+4,y0+h*scale+4,fill="#c9d1d2",outline="")
        self.canvas.create_rectangle(x0,y0,x0+w*scale,y0+h*scale,fill="white",outline="#cbd6d6")
        if self.view.get()=="Original":
            self.photo=ImageTk.PhotoImage(self.image.resize((max(1,round(w*scale)),max(1,round(h*scale))),Image.Resampling.NEAREST))
            self.canvas.create_image(x0,y0,image=self.photo,anchor="nw")
        else:
            for path in self.paths:
                coords=[v for x,y in path+path[:1] for v in (x0+x*scale,y0+y*scale)]
                self.canvas.create_line(*coords,fill="#126c68",width=1.6)

    def save_svg(self):
        filename=filedialog.asksaveasfilename(defaultextension=".svg",initialfile="atelier-trait.svg",filetypes=[("SVG","*.svg")])
        if not filename:return
        try:export_svg(filename,self.image,self.paths,float(self.width_mm.get().replace(",",".")));self.note.set("SVG enregistré : "+Path(filename).name)
        except Exception as exc:messagebox.showerror("Export impossible",str(exc))

    def on_close(self):
        if self.busy:
            messagebox.showinfo("Opération en cours","Attends la fin de l'opération ou demande l'interruption du tracé.");return
        self.dev.close();self.destroy()


if __name__=="__main__":
    Atelier().mainloop()
