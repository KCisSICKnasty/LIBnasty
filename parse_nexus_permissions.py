import argparse
import csv
import datetime
import hashlib
import json
import os
import re
import sys
from pathlib import Path

SCHEMA_VERSION = "1.0"
LOG_HEADER = ["Time", "Action", "Path", "KeptCopy", "SHA256", "Result"]
MONTHS = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}


def read_text(path):
    return Path(path).read_text(encoding="utf-8-sig")


def parse_date(text, default_year=None):
    m = re.search(r"\b(\d{4})-(\d{2})-(\d{2})\b", text)
    if m:
        return f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
    m = re.search(r"\b([A-Za-z]{3})[a-z]*\.?\s+(\d{1,2}),?\s+(\d{4})\b", text)
    if m and m.group(1).lower() in MONTHS:
        return f"{int(m.group(3)):04d}-{MONTHS[m.group(1).lower()]:02d}-{int(m.group(2)):02d}"
    m = re.search(r"\b([A-Za-z]{3})[a-z]*\.?\s+(\d{1,2})\b", text)
    if m and default_year and m.group(1).lower() in MONTHS:
        return f"{int(default_year):04d}-{MONTHS[m.group(1).lower()]:02d}-{int(m.group(2)):02d}"
    return None


def split_items(text):
    parts, depth, cur = [], 0, ""
    for ch in text:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch in ",;" and depth == 0:
            parts.append(cur.strip())
            cur = ""
        else:
            cur += ch
    if cur.strip():
        parts.append(cur.strip())
    return [p.rstrip(".").strip() for p in parts if p.strip()]


def add(authors, name, status, **extra):
    key = name.lower()
    entry = authors.get(key)
    rank = {"denied": 3, "confirmed": 3, "conditional": 2, "pending": 1}
    if entry and rank[entry["status"]] > rank[status]:
        return
    record = {"author": name, "status": status}
    record.update({k: v for k, v in extra.items() if v is not None})
    authors[key] = record


def parse_summary(text):
    data = {"sweep_date": None, "inbox_conversations_scanned": None, "file_count_before": None, "file_count_after": None}
    authors = {}
    m = re.search(r"^#.*$", text, re.M)
    if m:
        data["sweep_date"] = parse_date(m.group(0))
    year = data["sweep_date"][:4] if data["sweep_date"] else None
    m = re.search(r"Inbox:\s*([\d,]+)\s+conversations", text, re.I)
    if m:
        data["inbox_conversations_scanned"] = int(m.group(1).replace(",", ""))
    m = re.search(r"went\s+([\d,]+)\s*(?:->|→|to)\s*([\d,]+)\s+files", text, re.I)
    if m:
        data["file_count_before"] = int(m.group(1).replace(",", ""))
        data["file_count_after"] = int(m.group(2).replace(",", ""))
    for line in text.splitlines():
        line = line.strip()
        cm = re.match(r"^([A-Za-z0-9_\-\.]+)\s+confirmed:\s*(.+)$", line)
        if cm:
            body = cm.group(2)
            scope = re.split(r",\s*(?:no conditions|already|Dec|Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|\d{4}-)", body)[0].strip()
            proof = re.search(r"as\s+([^\s,]+\.png)", body, re.I)
            add(authors, cm.group(1), "confirmed", scope=scope, date=parse_date(body, year),
                conditions=None if re.search(r"no conditions", body, re.I) else "see summary",
                summary_proof=proof.group(1) if proof else None)
            continue
        if re.match(r"^Not grants found:", line, re.I):
            for item in split_items(line.split(":", 1)[1]):
                words = item.split()
                if not words:
                    continue
                if re.search(r"\bdenied\b", item, re.I):
                    add(authors, words[0], "denied", note=" ".join(words[1:]) or None)
                    continue
                names = re.split(r"\s+and\s+", item)
                if len(names) > 1:
                    last = names[-1].split()
                    note = " ".join(last[1:]) or None
                    for n in names[:-1] + [last[0]]:
                        add(authors, n.split()[0], "pending", note=note)
                    continue
                add(authors, words[0], "pending", note=" ".join(words[1:]) or None)
            continue
        if re.match(r"^Key conditions:", line, re.I):
            for item in line.split(":", 1)[1].split(";"):
                item = item.strip().rstrip(".")
                if not item:
                    continue
                name, _, cond = item.partition(" ")
                add(authors, name, "conditional", conditions=cond.strip() or None)
    return data, authors


def find_proofs(perm_dir, author):
    exact, related = None, []
    if not perm_dir.is_dir():
        return exact, related
    low = author.lower()
    for f in sorted(perm_dir.iterdir()):
        if not f.is_file() or f.suffix.lower() != ".png":
            continue
        stem = f.stem.lower()
        if stem == low:
            exact = f
        elif stem.startswith(low + " - "):
            related.append(f)
    return exact, related


def load_per_mod(path):
    if not path.is_file():
        return {}
    doc = json.loads(read_text(path))
    return {k.lower(): v for k, v in doc.get("authors", {}).items()}


def apply_per_mod(entry, mods, perm_dir):
    entry["mods"] = []
    for m in mods:
        rec = dict(m)
        rec["proofs"] = [{"file": f, "sha256": sha256(perm_dir / f) if (perm_dir / f).is_file() else None} for f in m.get("proofs", [])]
        entry["mods"].append(rec)
    statuses = {m.get("status") for m in mods}
    if "denied" in statuses and "granted" in statuses:
        entry["summary_status"] = entry["status"]
        entry["status"] = "mixed"


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest().upper()


def existing_rows(log_path):
    seen = set()
    if log_path.is_file():
        with open(log_path, encoding="utf-8-sig", newline="") as fh:
            for row in csv.DictReader(fh):
                author = (row.get("KeptCopy") or "").lower()
                seen.add(((row.get("Path") or "").lower(), (row.get("SHA256") or "").upper(), author))
    return seen


def append_rows(log_path, rows):
    if not rows:
        return 0
    new_file = not log_path.is_file() or log_path.stat().st_size == 0
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with open(log_path, "a", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh, lineterminator="\r\n")
        if new_file:
            writer.writerow(LOG_HEADER)
        writer.writerows(rows)
    return len(rows)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--permissions-dir", default=r"D:\Claude\permissions")
    ap.add_argument("--output", default=None)
    ap.add_argument("--log-csv", default=r"D:\Claude\permissions\_cleanup-log.csv")
    ap.add_argument("--per-mod", default=None)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)

    src = Path(args.input)
    if not src.is_file():
        print(f"input not found: {src}", file=sys.stderr)
        return 2
    perm_dir = Path(args.permissions_dir)
    data, authors = parse_summary(read_text(src))
    missing = [k for k, v in data.items() if v is None]
    if missing:
        print("could not parse: " + ", ".join(missing), file=sys.stderr)
        return 3

    per_mod_path = Path(args.per_mod) if args.per_mod else perm_dir / "per_mod_permissions.json"
    per_mod = load_per_mod(per_mod_path)
    entries = []
    for key in sorted(authors):
        entry = authors[key]
        exact, related = find_proofs(perm_dir, entry["author"])
        entry["proof_file"] = exact.name if exact else None
        entry["proof_sha256"] = sha256(exact) if exact else None
        entry["related_proofs"] = [{"file": f.name, "sha256": sha256(f)} for f in related]
        apply_per_mod(entry, per_mod.get(key, []), perm_dir)
        entries.append(entry)

    manifest = {
        "schema_version": SCHEMA_VERSION,
        "generated_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "source": str(src),
        "permissions_dir": str(perm_dir),
        **data,
        "per_mod_source": str(per_mod_path) if per_mod_path.is_file() else None,
        "counts": {s: sum(1 for e in entries if e["status"] == s) for s in ("confirmed", "conditional", "pending", "denied", "mixed")},
        "authors": entries,
    }

    log_path = Path(args.log_csv)
    seen = existing_rows(log_path)
    now = datetime.datetime.now().isoformat(timespec="seconds")
    rows = []
    for e in entries:
        proofs = ([{"file": e["proof_file"], "sha256": e["proof_sha256"]}] if e["proof_file"] else []) + e["related_proofs"]
        for p in proofs:
            path = str(perm_dir / p["file"])
            key = (path.lower(), p["sha256"], e["author"].lower())
            if key in seen:
                continue
            seen.add(key)
            rows.append([now, "permission-proof", path, e["author"], p["sha256"], f"status={e['status']}"])

    print(json.dumps({"entries": len(entries), "counts": manifest["counts"], "new_log_rows": len(rows), "dry_run": args.dry_run}))
    if args.dry_run:
        return 0
    if not args.output:
        print("--output is required without --dry-run", file=sys.stderr)
        return 4
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(out.suffix + ".tmp")
    tmp.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, out)
    append_rows(log_path, rows)
    return 0


if __name__ == "__main__":
    sys.exit(main())
