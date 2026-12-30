# AGENTS.md — Atelier Curio 2

## Active layout
- `Atelier-Web/` — Local Node.js web UI (`server.cjs`, `public/app.js`, `public/creation.js`, `public/media-guide.js`, `public/live-plot.js`) served on `127.0.0.1` for Edge.
- `Atelier-Voix-Simulation/` — Python MCP harness (`mcp_curio.py`), USB guard (`usb_guard.py`), media check (`studio_media.py`, `mesure_a4.py`), and direct/resume job runner (`pilotage.py`, `panneau_dot.py`).
- `Distillation-Dot/` and `photo-relay/` — Standalone helper scripts.
- External legacy driver (referenced by `mcp_curio.py`, do not duplicate here): `C:\Users\jemih\Documents\Codex\2026-12-26\new-chat-2\Atelier-Curio-v0.9`.
- Root `*-progression.json` and `stop-*.flag` files are read by `atelier_dot.historique()`.

## Tests (run without moving hardware)
- Node (`Atelier-Web/`):
  - `node test-media-guide.cjs`
  - `node test-server.cjs`
  - `node test-singleton.cjs`
- Python (`Atelier-Voix-Simulation/`):
  - `& 'C:\Program Files\Inkscape\bin\python.exe' -B -c "import unittest, sys; s = unittest.TestLoader().discover('.', 'test_*.py'); r = unittest.TextTestRunner(verbosity=1).run(s); sys.exit(0 if r.wasSuccessful() else 1)"`

## Hardware & git safety rules
- Never trigger physical movement (`mesurer_hauteur_a4`, `executer_*`, `reprendre_en_cours`, `essai_releve`, `ouvrir_panneau_feutre`) unless explicitly requested by the user.
- Curio 2 home position exhibits 1-step jitter: treat `[0|1, 0|1, 10]` as home via `_at_home()` (Python) / `atHome()` (JS).
- Never commit live runtime or local DB files (`parcours-dot.json`, `progression-dot.json`, `manoeuvre.lock`, `annuler-panneau`, `*.sqlite*`).
- Do not kill or restart `server.cjs` or `panneau_dot.py` while a drawing job is active.
