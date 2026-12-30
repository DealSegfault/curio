"""Companion for the loopback web UI. No hardware commands."""
import json, sys, tomllib, os
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8")
sys.stdin.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1] / "Atelier-Voix-Simulation"
sys.path.insert(0,str(ROOT))

def options():
    try:
        cfg = tomllib.loads((Path.home()/".codex/config.toml").read_text("utf-8-sig"))
        return cfg["mcp_servers"]["curio_harnais"]["env"]["CURIO_USB_OPT_IN"] == "1"
    except (OSError,ValueError,KeyError):
        return False

def picker():
    import tkinter as tk
    from tkinter.filedialog import askopenfilenames
    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    names = askopenfilenames(parent=root, title="Ajouter des sources dans Atelier", filetypes=[("Images et plans", "*.svg *.png *.jpg *.jpeg *.bmp *.tif *.tiff *.webp *.json")])
    root.destroy()
    print(json.dumps([{"id":str(Path(p).resolve()).casefold(),"nom":Path(p).name,"path":str(Path(p).resolve())} for p in names]))

def traces():
    import mcp_curio as m
    from traces_auto import preview
    for line in sys.stdin:
        data=json.loads(line)
        try:
            args=data["params"]
            if data["method"]=="cut":
                from composition import composer
                from support import placement,validate
                w,h,g=[args[k] for k in ("support_largeur_mm","support_hauteur_mm","marge_mm")]
                support=placement(w,h,g,0,0)
                if g<10:raise ValueError("Marge inférieure à 10 mm")
                job,boxes=composer(m,args["composition"],dict(support=support,zone_mm=[g,g,w-g,h-g]),"axe")
                if not validate(job,support)["ok"]:raise ValueError("Gabarit hors support")
                out={"result":dict(objets=boxes,mesures=job["mesures"])}
            else:
                path=m.source(args["id"])
                out={"result":preview(path,args["width"],args["pen"],args.get("simplify",0.06))}
        except Exception as exc:
            out={"error":{"message":str(exc) or "Analyse indisponible"}}
        print(json.dumps({"id":data["id"],**out}),flush=True)

def previews():
    import mcp_curio as m
    from previews import cached_preview
    import io,base64,re
    for line in sys.stdin:
        data=json.loads(line)
        try:
            key=data["params"]["key"]
            requested=Path(key)
            if requested.parent==m.DATA/"exports" and re.fullmatch(r"[a-f0-9]{32}\.(?:png|svg|json)",requested.name):
                path=requested
            else:
                path=m.source(key)
            if not path.is_file() or path.is_symlink() or path.stat().st_size>100_000_000:raise ValueError("Source indisponible")
            b=io.BytesIO()
            cached_preview(path,m.PROD/"Donnees"/"Apercus").save(b,format="PNG")
            out={"result":base64.b64encode(b.getvalue()).decode("ascii")}
        except Exception:
            out={"error":{"message":"Aperçu indisponible"}}
        print(json.dumps({"id":data["id"],**out}),flush=True)

if __name__=="__main__":
    if sys.argv[1]=="config":
        import mcp_curio as m
        print(json.dumps(dict(usb=options(),prod=str(m.PROD),data=str(m.DATA))))
    elif sys.argv[1]=="pick":picker()
    elif sys.argv[1]=="previews":previews()
    elif sys.argv[1]=="traces":traces()
