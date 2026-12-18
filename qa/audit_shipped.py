import json
import os
import re
import struct
import sys
import zipfile
from pathlib import Path

_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)
from config.libnasty_paths import get_path

sys.path.insert(0, os.environ.get('LIBNASTY_MERGENASTY_SRC') or os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'MERGEnasty', 'src')))
from mergenasty.esp.binary import load_plugin
from mergenasty.ba2.archive import read_archive

GAME_DATA = str(get_path('fo4_root', '.') / 'Data')
VANILLA_BA2S = [
    'Fallout4 - Startup.ba2', 'Fallout4 - Interface.ba2', 'Fallout4 - Animations.ba2',
    'Fallout4 - Misc.ba2',
    'Fallout4 - Textures1.ba2', 'Fallout4 - Textures2.ba2', 'Fallout4 - Textures3.ba2',
    'Fallout4 - Textures4.ba2', 'Fallout4 - Textures5.ba2', 'Fallout4 - Textures6.ba2',
    'Fallout4 - Textures7.ba2', 'Fallout4 - Textures8.ba2', 'Fallout4 - Textures9.ba2',
    'Fallout4 - TexturesPatch.ba2', 'Fallout4 - Meshes.ba2',
    'Fallout4 - MeshesExtra.ba2', 'Fallout4 - Materials.ba2', 'Fallout4 - Voices.ba2',
    'DLCRobot - Main.ba2', 'DLCRobot - Textures.ba2',
    'DLCCoast - Main.ba2', 'DLCCoast - Textures.ba2',
    'DLCNukaWorld - Main.ba2', 'DLCNukaWorld - Textures.ba2',
]


def names_of_ba2(path):
    with open(path, 'rb') as f:
        head = f.read(12)
        magic, ver, typ = struct.unpack('<4sI4s', head)
        count = struct.unpack('<I', f.read(4))[0]
        if ver >= 8:
            nameoff = struct.unpack('<Q', f.read(8))[0]
        else:
            nameoff = struct.unpack('<I', f.read(4))[0]
        f.seek(nameoff)
        out = set()
        for _ in range(count):
            n = struct.unpack('<H', f.read(2))[0]
            out.add(f.read(n).decode('cp1252').lower().replace('/', '\\'))
        return out


def audit(zip_path, plugin_names, main_ba2_name, textures_ba2_names, extra_ba2s=(), results_path=None):
    report = {'zip': zip_path, 'missing': [], 'case_mismatch': [], 'edid_dupes': [],
              'scripts_missing': [], 'seq_issues': [], 'plugin': {}}
    zf = zipfile.ZipFile(zip_path)
    zmap = {}
    for n in zf.namelist():
        zmap[n.lower().replace('\\', '/')] = n

    def zread(member):
        return zf.read(zmap[member.lower().replace('\\', '/')])

    inv = {}
    payloads = {}
    for member in [main_ba2_name] + list(textures_ba2_names) + list(extra_ba2s):
        entries = read_archive(zread(member))
        for e in entries:
            key = e.name.lower().replace('/', '\\')
            inv[key] = member
            payloads[key] = e.data
    vanilla = set()
    for vb in VANILLA_BA2S:
        try:
            vanilla |= names_of_ba2(GAME_DATA + '/' + vb)
        except OSError:
            pass

    def have(rel):
        rl = rel.lower()
        if rl in inv or rl in vanilla:
            return True
        ext = rl.rsplit('.', 1)[-1]
        roots = []
        if ext in ('nif', 'hkx', 'egt', 'tri', 'nifgen'):
            roots.append('meshes\\')
        elif ext in ('dds', 'difi', 'dift'):
            roots.append('textures\\')
        elif ext in ('bgsm', 'bgem'):
            roots.append('materials\\')
        elif ext in ('pex',):
            roots.append('scripts\\')
        elif ext in ('swf', 'gfx'):
            roots.append('interface\\')
        for r in roots:
            if r + rl in inv or r + rl in vanilla:
                return True
        return False

    for pname in plugin_names:
        pl = load_plugin(zread(pname), pname)
        own_idx = len(pl.masters)
        edids = {}
        dupes = []
        ref_errors = []
        n_refs = 0
        for r in pl.iter_records():
            edid = r.find(b'EDID')
            if edid and (r.form_id >> 24) == own_idx:
                key = edid.decode(errors='replace').rstrip('\x00')
                if key in edids:
                    dupes.append((hex(r.form_id), key, hex(edids[key])))
                edids[key] = r.form_id
            for s in r.subrecords:
                if s.code in (b'MODL', b'MOD2', b'MOD3', b'MOD4', b'MODS', b'ICON', b'MICO', b'ENAM') or (
                        s.code in (b'MODT',)):
                    continue
                if s.code in (b'MODC',):
                    continue
            for s in r.subrecords:
                if s.code in (b'MODL', b'MOD2', b'MOD3', b'MOD4', b'MODS', b'ICON', b'MICO'):
                    txt = s.data.split(b'\x00')[0].decode(errors='replace').replace('/', '\\')
                    if not txt or any(c < ' ' or c > '~' for c in txt):
                        continue
                    if len(txt) < 4 or ('.' not in txt and '\\' not in txt):
                        continue
                    n_refs += 1
                    if not have(txt):
                        ref_errors.append((hex(r.form_id), s.code.decode(), txt))
        report['plugin'][pname] = {
            'records': sum(1 for _ in pl.iter_records()),
            'own_edid_dupes': dupes,
            'asset_refs_checked': n_refs,
            'asset_refs_missing': ref_errors,
        }
        report['edid_dupes'] += dupes
        report['missing'] += [(pname,) + t for t in ref_errors]

    bslash = chr(92)
    sprefix = 'scripts' + bslash
    scripts = {k for k in inv if k.startswith(sprefix) and k.endswith('.pex')}
    pex_lower = {s.rsplit(bslash, 1)[1].lower(): s for s in scripts}
    for pname in plugin_names:
        pl = load_plugin(zread(pname), pname)
        for r in pl.iter_records():
            v = r.find(b'VMAD')
            if not v:
                continue
            for m in re.findall(rb'[ -~]{4,}', v):
                sname = m.decode(errors='replace')
                if not sname.endswith('Script'):
                    continue
                base = sname.split(':')[0].lower() + '.pex'
                if base not in pex_lower and not have(sprefix + base) and base not in (
                        'defaultinventoriescript.pex',):
                    report['scripts_missing'].append((pname, sname))

    nif_checked = 0
    for key, member in list(inv.items()):
        if member == main_ba2_name and (key.endswith('.nif')):
            data = payloads[key]
            nif_checked += 1
            for m in re.findall(rb'[ -~]{5,}\.(?:dds|DDS|bgsm|BGSM|bgem|BGEM)', data):
                rel = m.decode().replace('/', '\\')
                if rel.lower().startswith('template'):
                    continue
                prefix = 'materials\\' if rel.lower().endswith(('.bgsm', '.bgem')) else 'textures\\'
                full = (prefix + rel).lower()
                if full in inv or full in vanilla:
                    continue
                alt = rel.lower()
                if alt in inv or alt in vanilla:
                    continue
                report['missing'].append((member, key, prefix + rel))
    for key, member in list(inv.items()):
        if key.endswith(('.bgsm', '.bgem')):
            data = payloads[key]
            for m in re.findall(rb'[ -~]{5,}\.(?:dds|DDS)', data):
                rel = m.decode().replace('/', '\\')
                full = ('textures\\' + rel).lower()
                if full not in inv and full not in vanilla and rel.lower() not in inv and rel.lower() not in vanilla:
                    report['missing'].append((member, key, 'textures\\' + rel))

    report['nif_checked'] = nif_checked
    report['inventory_size'] = len(inv)
    if results_path:
        with open(results_path, 'w') as fh:
            json.dump(report, fh, indent=1)
    print('missing:', len(report['missing']))
    for m in report['missing'][:20]:
        print('  ', m)
    print('edid dupes:', len(report['edid_dupes']), 'scripts missing:', len(report['scripts_missing']))
    for s in report['scripts_missing'][:10]:
        print('  ', s)
    print('plugin detail:', json.dumps(report['plugin'], indent=1)[:2000])
    print('AUDIT DONE')


if __name__ == '__main__':
    mode = sys.argv[1]
    out_root = str(get_path('outputs_root', '.'))
    work_root = str(get_path('workspace_root', '.'))
    if mode == 'rh':
        audit(
            os.path.join(out_root, 'Radhorses', 'Radhorses.zip'),
            ['Core/radhorses.esp', 'Core/LollipopWeapon.esl', 'Patches/Fallout 34/radhorses - fallout 34.esp'],
            'Core/radhorses - Main.ba2',
            ['Core/radhorses - Textures.ba2'],
            ['Core/LollipopWeapon - Main.BA2', 'Core/LollipopWeapon - Textures.BA2'],
            os.path.join(work_root, 'radhorses', 'explode-2026-12-10', 'audit-rh.json'),
        )
    elif mode == 'bb':
        audit(
            os.path.join(out_root, 'Bad Blood 1.0.0', 'Bad Blood.zip'),
            ['plugin/full/badblood.esp', 'patches/america rising 2/badblood - america rising 2.esp',
             'patches/fallout 34/badblood - fallout 34.esp', 'patches/point lookout/badblood - point lookout.esp'],
            'badblood - Main.ba2',
            ['badblood - Textures.ba2'],
            ['patches/point lookout/badblood - point lookout - Main.ba2',
             'patches/point lookout/badblood - point lookout - Textures.ba2'],
            os.path.join(work_root, 'BadBlood', 'build', 'urg-2026-12-10', 'audit-bb.json'),
        )
