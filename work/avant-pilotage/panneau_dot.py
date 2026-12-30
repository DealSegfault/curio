import sys,json,time,sqlite3,os
from types import SimpleNamespace
import mcp_curio as m

def main():
    import tkinter as tk
    from pen_job import prepare_pen_plan
    from pen_panel import PenPanel
    from detection_curio import presence
    if not m.USB.enabled or not presence()["usb_present"]:raise RuntimeError("USB indisponible")
    job=json.load(sys.stdin)
    plan=prepare_pen_plan(job)
    if plan.skipped_zero or job["support"]["margin"]<10:raise ValueError("Plan refusé")
    lock=sqlite3.connect(m.USB.dbpath,timeout=0)
    lock.execute("BEGIN EXCLUSIVE")
    path=m.DATA/"panneau-dot.json"
    def log(status):
        tmp=path.with_suffix(".tmp")
        tmp.write_text(json.dumps(dict(date=time.time(),etat=status,source=job["source"],traits_prevus=plan.count,borne_pas=plan.box,observation_physique=None)),encoding="utf8")
        os.replace(tmp,path)
    root=tk.Tk()
    root.title("Dot • Curio 2 • Papier uniquement")
    app=SimpleNamespace(machine=SimpleNamespace(busy=False,connected=False,update_buttons=lambda:None),busy=False,original=job,optimized=None)
    panel=PenPanel(root,app)
    panel.pack(fill="both",expand=True)
    start=time.monotonic()
    stop=m.DATA/"annuler-panneau"
    last=stop.stat().st_mtime_ns if stop.exists() else None
    def close():
        if panel.busy:panel.request_stop()
        else:root.destroy()
    root.protocol("WM_DELETE_WINDOW",close)
    def tick():
        changed=stop.exists() and stop.stat().st_mtime_ns!=last
        if changed or (not panel.busy and time.monotonic()-start>300):
            close()
            if not panel.busy:return
        if panel.busy:app.busy=True
        if app.busy and not panel.busy:
            panel.launch_btn.configure(state="disabled")
        root.after(100,tick)
    log("Panneau ouvert, aucune exécution confirmée")
    panel.status.trace_add("write",lambda *_:log(panel.status.get()))
    tick()
    root.mainloop()
    lock.close()
if __name__=="__main__":main()
