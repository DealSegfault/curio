"""Local, offline transcript intake. No device, network, or model calls.

Only explicit export files are read. Unsupported records are counted, not opened
recursively. Raw conversation text is emitted only into a caller-selected batch
directory; the SQLite review ledger contains concise evidence, never raw calls.
"""
from __future__ import annotations

import argparse
import collections
from contextlib import closing
import hashlib
import json
import os
import sqlite3
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo


ALLOWED = {"transcript_delta", "transcript.delta", "transcript", "message", "userMessage", "assistantMessage"}
ROLES = {"user", "assistant"}
KINDS = {"intent", "preference", "decision", "incident", "procedure", "observation", "limitation", "hypothesis", "feedback"}
MAX_CONTEXT = 150_000
WORK_BUDGET = 110_000  # 40k reserved for prompt, evidence and output.


def sha(s):
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def dump(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True)


def read_objects(source):
    """Explicit JSON array, JSON object or newline-delimited objects only."""
    with source.open(encoding="utf-8-sig") as f:
        if source.suffix.lower() == ".json":
            data = json.load(f)
            rows = data if isinstance(data, list) else [data]
            for i, row in enumerate(rows, 1):
                yield i, row
        else:
            for i, line in enumerate(f, 1):
                if line.strip():
                    try:
                        yield i, json.loads(line)
                    except json.JSONDecodeError:
                        yield i, None


def extract(row, source, line):
    """Strict allowlist; never traverse tool calls, results or image objects."""
    if not isinstance(row, dict):
        return None, "invalid"
    kind = row.get("type") or row.get("event_type")
    if kind not in ALLOWED:
        return None, "excluded_type"
    payload = row.get("payload", row)
    if not isinstance(payload, dict):
        return None, "invalid"
    if payload.get("type") in {"tool_call", "function_call", "tool_result", "function_call_output", "image"}:
        return None, "excluded_type"
    if payload.get("tool_calls") or payload.get("tool_call_id") or payload.get("function_call"):
        return None, "excluded_tool"
    role = payload.get("role") or payload.get("speaker") or row.get("role")
    if not role and kind in ("userMessage", "assistantMessage"):
        role = {"userMessage": "user", "assistantMessage": "assistant"}[kind]
    role = {"human": "user", "operator": "user", "dot": "assistant", "agent": "assistant"}.get(role, role)
    if role not in ROLES:
        return None, "excluded_role"
    text = payload.get("text")
    if text is None:
        text = payload.get("delta", payload.get("transcript", payload.get("content")))
    if isinstance(text, list):
        text = "\n".join(block["text"] for block in text if isinstance(block, dict)
                         and block.get("type") in {"text", "input_text", "output_text"}
                         and isinstance(block.get("text"), str))
    if not isinstance(text, str) or not text.strip():
        return None, "excluded_empty"
    session = payload.get("session_id") or payload.get("call_id") or payload.get("conversation_id") or row.get("session_id") or row.get("conversation_id")
    if not isinstance(session, str) or not session:
        return None, "missing_session"
    stamp = payload.get("timestamp") or payload.get("created_at") or row.get("timestamp") or row.get("created_at")
    if not isinstance(stamp, str):
        return None, "missing_timestamp"
    try:
        dt = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            return None, "missing_timezone"
    except ValueError:
        return None, "invalid_timestamp"
    # A stable fragment ID is preferred; exact repeat events are additionally
    # deduplicated by their contents and timestamp, not across unrelated turns.
    event = payload.get("event_id") or row.get("event_id") or row.get("id")
    turn = payload.get("message_id") or payload.get("turn_id") or row.get("message_id")
    return dict(session=session, role=role, timestamp=dt.isoformat(), event=str(event or ""),
                turn=str(turn or ""), kind=kind, text=text,
                source=f"{source.resolve()}:{line}", line=line,
                snapshot=payload.get("snapshot") is True,
                append=payload.get("delta_mode") == "append"), None


class Counter:
    def __init__(self):
        self.encoder = None
        try:
            # Do not let tiktoken fetch an encoding automatically during a
            # scheduled task. Opt in only when its cache is already configured.
            if not os.environ.get("TIKTOKEN_CACHE_DIR"):
                raise ImportError("No explicitly configured local tokenizer cache")
            cache = Path(os.environ["TIKTOKEN_CACHE_DIR"])
            key = hashlib.sha1(b"https://openaipublic.blob.core.windows.net/encodings/o200k_base.tiktoken").hexdigest()
            if not (cache / key).is_file():
                raise ImportError("Tokenizer cache is empty")
            import tiktoken
            self.encoder = tiktoken.get_encoding("o200k_base")
        except (ImportError, OSError, ValueError):
            pass
        self.method = "o200k_base" if self.encoder else "utf8-byte-upper-bound (not token count)"

    def count(self, s):
        # A byte pair tokenizer cannot exceed the number of input UTF-8 bytes.
        # Conservative fallback; never report it as an exact token measurement.
        return len(self.encoder.encode(s, disallowed_special=())) if self.encoder else len(s.encode("utf-8"))


def collect(files, since=None, until=None, zone="Europe/Paris"):
    try:
        tz = ZoneInfo(zone)
    except Exception:
        if since or until:
            raise RuntimeError("Timezone database unavailable; install tzdata or provide ISO date filtering upstream.")
        tz = None
    skipped = collections.Counter()
    unique = {}
    turns = {}
    rows = []
    for file in files:
        for line, raw in read_objects(file):
            row, reason = extract(raw, file, line)
            if reason:
                skipped[reason] += 1
                continue
            if tz:
                day = datetime.fromisoformat(row["timestamp"]).astimezone(tz).date().isoformat()
                if (since and day < since) or (until and day > until):
                    skipped["outside_range"] += 1
                    continue
            key = (row["session"], row["role"], row["event"] or (row["timestamp"], row["turn"], sha(row["text"])))
            if key in unique:
                if unique[key] == row["text"]:
                    skipped["duplicate_event"] += 1
                else:
                    skipped["event_conflict"] += 1
                continue
            unique[key] = row["text"]
            rows.append(row)
    rows.sort(key=lambda r: (datetime.fromisoformat(r["timestamp"]), r["source"].rsplit(":", 1)[0], r["line"]))
    out = []
    for row in rows:
        stable = bool(row["turn"])
        key = (row["session"], row["role"], row["turn"])
        prev = turns.get(key) if stable else None
        if prev is None:
            item = {**row, "sources": [row["source"]]}
            out.append(item)
            if stable:
                turns[key] = item
            continue
        # Full snapshots or cumulative deltas replace/extend the same turn.
        # Ordinary deltas append verbatim, keeping all source references.
        new, old = row["text"], prev["text"]
        if row["append"]:
            prev["text"] += new
        elif new == old or old.startswith(new):
            skipped["duplicate_prefix"] += 1
        elif new.startswith(old):
            prev["text"] = new
        elif row["snapshot"]:
            # Conflicting corrections are preserved independently rather than erased.
            skipped["snapshot_conflict"] += 1
            item = {**row, "sources": [row["source"]]}
            out.append(item)
            turns[key] = item
            continue
        else:
            prev["text"] += new
        prev["sources"].append(row["source"])
    for row in out:
        row["evidence_id"] = sha(dump([row["session"], row["role"], row["turn"], row["timestamp"], row["text"]]))
    return out, dict(skipped)


def chunks(rows, counter, budget=WORK_BUDGET):
    if not 1024 <= budget <= WORK_BUDGET:
        raise ValueError("budget must be 1024..110000")
    groups = []
    current, used = [], 0
    # Preserve complete turns when possible; split only exceptionally long turns.
    for row in rows:
        meta = {k: row[k] for k in ("session", "role", "timestamp", "evidence_id", "sources")}
        remaining, part = row["text"], 0
        while remaining:
            part += 1
            cap = min(len(remaining), budget)
            while True:
                rec = {**meta, "part": part, "text": remaining[:cap]}
                size = counter.count(dump(rec) + "\n")
                if size <= budget:
                    break
                if cap <= 1:
                    raise ValueError("Evidence metadata itself exceeds budget")
                cap = max(1, cap // 2)
            if used + size > budget and current:
                groups.append((current, used)); current, used = [], 0
            current.append(rec); used += size
            remaining = remaining[cap:]
    if current:
        groups.append((current, used))
    return groups


def prepare(files, output, since=None, until=None, budget=WORK_BUDGET, ledger=None):
    rows, skipped = collect(files, since, until)
    if ledger and ledger.exists():
        with closing(sqlite3.connect(ledger.resolve().as_uri() + "?mode=ro", uri=True)) as db:
            if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='coverage'").fetchone():
                covered = {x[0] for x in db.execute("SELECT DISTINCT evidence_id FROM coverage")}
                before = len(rows)
                rows = [r for r in rows if r["evidence_id"] not in covered]
                skipped["already_reviewed"] = before - len(rows)
    counter = Counter()
    totals = collections.Counter()
    for row in rows:
        totals[row["session"]] += counter.count(row["text"])
    # Keep session boundaries in the batch files as far as possible.
    sessions = collections.defaultdict(list)
    for row in rows:
        sessions[row["session"]].append(row)
    group = [chunk for session_rows in sessions.values() for chunk in chunks(session_rows, counter, budget)]
    batch = sha(dump([r["evidence_id"] for r in rows]))[:20]
    destination = output / batch
    destination.mkdir(parents=True, exist_ok=True)
    catalog = []
    for i, (records, units) in enumerate(group, 1):
        name = f"chunk-{i:04d}.jsonl"
        data = "\n".join(dump(r) for r in records) + "\n"
        (destination / name).write_text(data, encoding="utf-8")
        catalog.append({"file": name, "units": units, "sha256": sha(data), "records": len(records)})
    manifest = dict(batch_id=batch, counter=counter.method, sessions=dict(totals), total_units=sum(totals.values()),
                    turns=len(rows), excluded=skipped, chunks=catalog, budget=budget, context_limit=MAX_CONTEXT,
                    evidence_ids=[r["evidence_id"] for r in rows])
    (destination / "manifest.json").write_text(dump(manifest), encoding="utf-8")
    return {**manifest, "directory": str(destination)}


def record_review(manifest_path, review_path, db_path):
    """Store reviewed concise records, requiring real evidence IDs. No auto-deploy."""
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    evidence = set(manifest["evidence_ids"])
    review = json.loads(review_path.read_text(encoding="utf-8"))
    records = review["records"]
    if not isinstance(records, list):
        raise ValueError("records must be a list")
    covered = review.get("covered_evidence_ids", [])
    if not isinstance(covered, list) or not all(isinstance(x, str) and x in evidence for x in covered):
        raise ValueError("Invalid coverage")
    checked = []
    for r in records:
        kind, statement, ids = r["kind"], r["statement"], r["evidence_ids"]
        confidence = r["confidence"]
        if kind not in KINDS or confidence not in {"reported", "verified", "inferred", "uncertain"}:
            raise ValueError("Bad classification")
        if not isinstance(statement, str) or not 1 <= len(statement) <= 1600:
            raise ValueError("Use concise sourced statements")
        if not isinstance(ids, list) or not ids or not all(isinstance(x, str) and x in evidence for x in ids):
            raise ValueError("Unknown or absent evidence")
        criterion = r.get("regression_criterion", "")
        if not isinstance(criterion, str) or len(criterion) > 1600 or (kind == "feedback" and not criterion.strip()):
            raise ValueError("Feedback requires measurable regression criterion")
        identity = sha(dump([kind, statement, confidence, criterion]))
        checked.append((identity, kind, statement, confidence, criterion, sorted(set(ids))))
    # Separate evidence table retains provenance even if the same fact recurs.
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(db_path)) as db, db:
        db.executescript("""CREATE TABLE IF NOT EXISTS facts (id TEXT PRIMARY KEY, kind TEXT, statement TEXT, confidence TEXT, criterion TEXT, status TEXT NOT NULL DEFAULT 'candidate');
        CREATE TABLE IF NOT EXISTS evidence (fact_id TEXT, evidence_id TEXT, batch_id TEXT, PRIMARY KEY(fact_id,evidence_id,batch_id));
        CREATE TABLE IF NOT EXISTS coverage (evidence_id TEXT, batch_id TEXT, PRIMARY KEY(evidence_id,batch_id));""")
        added = 0
        for identity, kind, statement, confidence, criterion, ids in checked:
            added += db.execute("INSERT OR IGNORE INTO facts(id,kind,statement,confidence,criterion) VALUES(?,?,?,?,?)", (identity,kind,statement,confidence,criterion)).rowcount
            db.executemany("INSERT OR IGNORE INTO evidence VALUES(?,?,?)", [(identity, x, manifest["batch_id"]) for x in ids])
        db.executemany("INSERT OR IGNORE INTO coverage VALUES(?,?)", [(x, manifest["batch_id"]) for x in set(covered)])
    return {"validated": len(checked), "new_candidates": added, "covered": len(set(covered)), "hardware_calls": 0, "deployment": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("prepare")
    p.add_argument("--input", type=Path, action="append", required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--since"); p.add_argument("--until")
    p.add_argument("--budget", type=int, default=WORK_BUDGET)
    p.add_argument("--ledger", type=Path)
    p = sub.add_parser("record")
    p.add_argument("--manifest", type=Path, required=True)
    p.add_argument("--review", type=Path, required=True)
    p.add_argument("--db", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "prepare":
        result = prepare(args.input, args.output, args.since, args.until, args.budget, args.ledger)
        # Evidence IDs remain in manifest; never dump every transcript into console.
        result.pop("evidence_ids")
    else:
        result = record_review(args.manifest, args.review, args.db)
    print(dump(result))


if __name__ == "__main__":
    main()
