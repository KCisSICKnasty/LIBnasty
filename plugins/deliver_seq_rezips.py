import sys, os, shutil, hashlib, json, csv, datetime, re
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)
from config.libnasty_paths import get_path
import seq_audit

O = str(get_path('outputs_root', '.'))
WORK = str(get_path('workspace_root', '.'))
BACKUP_ROOT = str(get_path('backup_root', '.'))
CLEANUP_LOG = str(get_path('tools_root', '.') / '_cleanup-log.csv')
DELIVERIES_JSON = os.environ.get('LIBNASTY_SEQ_DELIVERIES_JSON') or os.path.join(WORK, 'Working Notes', 'Deep Review 2026-11-21', 'seq-fix-deliveries.json')
JOBS = [
    ('CODEX', r'CODEX 1.0.0\CODEX.zip', os.path.join(WORK, 'codex', 'build', 'seq-2026-11-22', 'CODEX.zip'), 'Broken Steel Gains option: its start-up quest file was missing, so its distribution quest never started.'),
    ('GLOSS', r'GLOSS\GLOSS.zip', os.path.join(WORK, 'gloss', 'build', 'seq-2026-11-22', 'GLOSS.zip'), 'Two start-up quests never ran (including the colorful fusion cell pickup) because the start-up file still listed pre-ESL IDs. Fixed in all four main archives.'),
    ('CCCCC', r'CCCCC 2.0.0\CCCCC.zip', os.path.join(WORK, 'ccccc', 'build', 'seq-2026-11-22', 'CCCCC.zip'), 'Start-up quest file pointed at the wrong plugin index (left over from master cleanup) and missed two start-up quest edits, so those quests never started.'),
    ('SERVO', r'SERVO 1.0.0\SERVO.zip', os.path.join(WORK, 'servo', 'build', 'seq-2026-11-22', 'SERVO.zip'), 'X-02, Hellfire X-03 and T-49 patches: their start-up quest files were missing, so their distribution quests never started.'),
    ('DESPAIR', r'DESPAIR\DESPAIR.zip', os.path.join(WORK, 'despair', 'build', 'seq-2026-11-22', 'DESPAIR.zip'), 'America Rising 2, Remnants and Munitions patches: their start-up quest files were missing, so their start-up quests never ran.'),
    ('Pressure Washer', r'Pressure Washer\Reappliances - The Abraxo Pressure Washer 1.0.0.zip', os.path.join(WORK, 'Pressure Washer', 'build', 'seq-2026-11-22', 'Reappliances - The Abraxo Pressure Washer 1.0.0.zip'), 'Start-up quest file was missing, so its start-up quest never ran.'),
    ('Radhorses', r'Radhorses 1.0.0\Radhorses.zip', os.path.join(WORK, 'radhorses', 'build', 'seq-2026-11-22', 'Radhorses.zip'), 'Start-up quest file was missing, so its start-up quest never ran.'),
    ('Necessity', r'Necessity 2.0.5\Necessity 2.0.5.zip', os.path.join(WORK, 'necessity', 'build', 'seq-2026-11-22', 'Necessity 2.0.5.zip'), "Eli's Faction Housing Overhaul patch and Disable Mirelurks - Hardcore: their start-up quest files were missing, so those quests never started."),
    ('EAGLE', r'EAGLE 1.0.0\EAGLE.zip', os.path.join(WORK, 'eagle', 'build', 'seq-2026-11-22', 'EAGLE.zip'), 'eagle.esp had no start-up quest file in any of the 12 variants, so none of its nine or ten start-up quests ever started.'),
]


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 22), b''):
            h.update(b)
    return h.hexdigest().upper()


log = []
for mod, rel, staged, note in JOBS:
    out = []
    bad = seq_audit.audit_zip(staged, out)
    if bad:
        raise SystemExit('%s still has seq problems: %s' % (mod, out))
    dst = os.path.join(O, rel)
    old = sha(dst)
    bk = os.path.join(BACKUP_ROOT, mod, 'superseded 2026-11-22 seq fix (%s)' % old[:8])
    os.makedirs(bk, exist_ok=True)
    bkf = os.path.join(bk, os.path.basename(dst))
    shutil.copy2(dst, bkf)
    assert sha(bkf) == old
    new = sha(staged)
    shutil.move(staged, dst)
    assert sha(dst) == new
    folder = os.path.dirname(dst)
    shp = os.path.join(folder, 'SHA256.txt')
    if os.path.exists(shp):
        raw = open(shp, 'rb').read()
        crlf = b'\r\n' in raw
        txt = raw.decode('utf-8-sig')
        lines = txt.replace('\r\n', '\n').split('\n')
        name = os.path.basename(dst)
        hit = False
        for i, l in enumerate(lines):
            if name.lower() in l.lower() or old.lower() in l.lower():
                lines[i] = re.sub(r'[0-9A-Fa-f]{64}', new, l)
                lines[i] = re.sub(r'\b\d[\d,]* bytes', '%d bytes' % os.path.getsize(dst), lines[i])
                hit = True
        if not hit:
            lines.insert(0, '%s  %s' % (new, name))
        t = '\n'.join(lines)
        if crlf:
            t = t.replace('\n', '\r\n')
        open(shp, 'wb').write(t.encode('utf-8'))
    else:
        open(shp, 'wb').write(('%s  %s\r\n' % (new, os.path.basename(dst))).encode('utf-8'))
    cl = None
    for c in ('changelog.txt',) + tuple(f for f in os.listdir(folder) if 'changes' in f.lower() and f.endswith('.txt')):
        if os.path.exists(os.path.join(folder, c)):
            cl = os.path.join(folder, c)
            break
    if cl:
        raw = open(cl, 'rb').read()
        crlf = b'\r\n' in raw
        t = raw.decode('utf-8-sig').replace('\r\n', '\n').rstrip('\n') + '\n\n2026-11-22 (start-up quest fix)\n- ' + note + ' Takes effect on the next game load.\n'
        if crlf:
            t = t.replace('\n', '\r\n')
        open(cl, 'wb').write(t.encode('utf-8'))
    log.append({'mod': mod, 'zip': dst, 'old': old, 'new': new, 'size': os.path.getsize(dst), 'backup': bkf, 'changelog': cl})
    with open(CLEANUP_LOG, 'a', newline='', encoding='utf-8') as f:
        csv.writer(f).writerow([datetime.datetime.now().isoformat(timespec='seconds'), 'copy+verify', dst, bkf, old, 'superseded by seq fix %s' % new[:8]])
    print(mod, old[:8], '->', new[:8], os.path.getsize(dst), 'changelog' if cl else 'no changelog')
json.dump(log, open(DELIVERIES_JSON, 'w'), indent=1)
