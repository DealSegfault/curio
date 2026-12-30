"""Prepare unreviewed Dot exports for the daily local distillation pass."""

import json
import os
import sys
from datetime import datetime
from pathlib import Path
from tempfile import NamedTemporaryFile
from zoneinfo import ZoneInfo

import distill


ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "deps"))
os.environ["TIKTOKEN_CACHE_DIR"] = str(ROOT / "tokenizer")


def run(root):
    inbox = root / "inbox"
    exports = sorted(path for path in inbox.iterdir()
                     if path.suffix.lower() in {".json", ".jsonl"}
                     and path.is_file() and not path.is_symlink() and not path.is_junction())
    status = {"time": datetime.now(ZoneInfo("Europe/Paris")).isoformat(), "exports": len(exports)}
    if not exports:
        return {**status, "state": "waiting_for_exports"}

    for path in exports:
        try:
            for _, row in distill.read_objects(path):
                if row is None:
                    raise ValueError("Invalid JSONL row")
        except (OSError, ValueError, UnicodeError) as error:
            raise ValueError(f"Invalid or incomplete export {path.name}: {type(error).__name__}") from None

    manifest = distill.prepare(exports, root / "batches", ledger=root / "review" / "ledger.sqlite")
    return {**status, "state": "ready_for_review" if manifest["turns"] else "no_new_turns",
            "turns": manifest["turns"], "counter": manifest["counter"],
            "total_units": manifest["total_units"], "excluded": manifest["excluded"],
            "manifest": str(Path(manifest["directory"]) / "manifest.json")}


def main():
    # Publish status atomically. Keep raw transcript text out of scheduler output.
    exit_code = 0
    try:
        status = run(ROOT)
    except (OSError, ValueError, RuntimeError) as error:
        status = {"state": "error", "error": str(error)}
        exit_code = 1
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=ROOT, delete=False) as handle:
        json.dump(status, handle, ensure_ascii=False)
        temp = Path(handle.name)
    temp.replace(ROOT / "status.json")
    print(json.dumps(status, ensure_ascii=True))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
