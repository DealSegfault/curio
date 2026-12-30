import os,tomllib,json
from pathlib import Path
cfg=tomllib.loads((Path.home()/".codex/config.toml").read_text("utf-8-sig"))
os.environ["CURIO_USB_OPT_IN"]=cfg["mcp_servers"]["curio_harnais"]["env"]["CURIO_USB_OPT_IN"]
import mcp_curio as m
from pilotage import snapshot
if snapshot(m.ROOT)["status"] not in ("idle","complete","stopped"):raise SystemExit("Panneau actif ou incertain")
print(json.dumps(m.USB.lire_media()))
