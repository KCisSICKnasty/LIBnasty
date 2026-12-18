import sys, os, re, glob, struct, zlib, zipfile, gzip, json, collections, io
import xml.etree.ElementTree as ET

from pathlib import Path

_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)
from config.libnasty_paths import get_path

INDEX = str(get_path('tools_root', r'D:\Claude\tools') / 'cache' / 'asset_index.json.gz')
GAME = str(get_path('fo4_root', r'D:\SteamLibrary\steamapps\common\Fallout 4') / 'Data')
MO2 = str(get_path('mo2_root', r'D:\SICKnasty Suite') / 'mods')
PATH_SUBS = {'MODL': 'meshes', 'MOD2': 'meshes', 'MOD3': 'meshes', 'MOD4': 'meshes', 'MOD5': 'meshes',
             'TX00': 'textures', 'TX01': 'textures', 'TX02': 'textures', 'TX03': 'textures', 'TX04': 'textures',
             'TX05': 'textures', 'TX06': 'textures', 'TX07': 'textures', 'ICON': 'textures', 'MICO': 'textures'}
SKIP_PATH_SIGS = {'NAVM', 'LAND', 'REFR', 'ACHR', 'PGRE', 'PHZD'}
DXGI = {71: 'BC1', 74: 'BC2', 77: 'BC3', 80: 'BC4', 83: 'BC5', 95: 'BC6H', 98: 'BC7', 99: 'BC7', 28: 'RGBA8', 87: 'BGRA8', 88: 'BGRX8', 61: 'R8', 2: 'RGBA32F', 10: 'RGBA16F'}

def norm(p):
    return p.replace('/', '\\').lower().lstrip('\\')

def sub_iter(body):
    p = 0; big = None
    while p + 6 <= len(body):
        s = body[p:p + 4]; l = struct.unpack_from('<H', body, p + 4)[0]
        if s == b'XXXX':
            big = struct.unpack_from('<I', body, p + 6)[0]; p += 6 + l; continue
        if big is not None:
            l = big; big = None
        yield s.decode('latin1'), body[p + 6:p + 6 + l]
        p += 6 + l

def parse_plugin(data):
    hsize = struct.unpack_from('<I', data, 4)[0]
    hflags = struct.unpack_from('<I', data, 8)[0]
    tes4 = list(sub_iter(data[24:24 + hsize]))
    info = {'flags': hflags, 'esm': bool(hflags & 1), 'esl': bool(hflags & 0x200), 'masters': [], 'hedr': None, 'author': '', 'desc': ''}
    for s, v in tes4:
        if s == 'MAST': info['masters'].append(v.rstrip(b'\0').decode('cp1252'))
        elif s == 'HEDR': info['hedr'] = (round(struct.unpack_from('<f', v)[0], 2), struct.unpack_from('<I', v, 4)[0])
        elif s == 'CNAM': info['author'] = v.rstrip(b'\0').decode('cp1252', 'replace')
        elif s == 'SNAM': info['desc'] = v.rstrip(b'\0').decode('cp1252', 'replace')
    recs = []
    def walk(pos, end):
        while pos + 24 <= end:
            sig = data[pos:pos + 4]; size = struct.unpack_from('<I', data, pos + 4)[0]
            if sig == b'GRUP':
                walk(pos + 24, pos + size); pos += size; continue
            flags, fid = struct.unpack_from('<II', data, pos + 8)
            body = data[pos + 24:pos + 24 + size]
            if flags & 0x40000:
                try: body = zlib.decompress(body[4:])
                except Exception: body = b''
            recs.append((sig.decode('latin1'), fid, flags, body))
            pos += 24 + size
    walk(24 + hsize, len(data))
    return info, recs

def vmad_scripts(body):
    names = set(); frag = set()
    try:
        ver, objf, cnt = struct.unpack_from('<hhH', body, 0)
        p = 6
        def ws(p):
            n = struct.unpack_from('<H', body, p)[0]; return body[p + 2:p + 2 + n].decode('cp1252', 'replace'), p + 2 + n
        def skipval(t, p):
            if t == 1: return p + 8
            if t == 2: return ws(p)[1]
            if t in (3, 4): return p + 4
            if t == 5: return p + 1
            if t == 6 or t == 7: raise ValueError('struct')
            if t in (11, 12, 13, 14, 15):
                n = struct.unpack_from('<I', body, p)[0]; p += 4
                for _ in range(n): p = skipval(t - 10, p)
                return p
            raise ValueError('type %d' % t)
        for _ in range(cnt):
            n, p = ws(p); names.add(n); p += 1
            pc = struct.unpack_from('<H', body, p)[0]; p += 2
            for _ in range(pc):
                _, p = ws(p); t = body[p]; p += 2; p = skipval(t, p)
    except Exception:
        pass
    for m in re.finditer(rb'([\x05-\x7f])\x00([A-Za-z_][A-Za-z0-9_:]{3,120})', body):
        s = m.group(2).decode()
        if len(s) == m.group(1)[0] and s.startswith(('Fragments:', 'QF_', 'TIF_', 'PRKF_', 'TERM_', 'PF_', 'SF_', 'SCENE_')):
            frag.add(s)
    return names, frag

def ba2_entries(fobj):
    fobj.seek(0); h = fobj.read(24)
    if h[:4] != b'BTDX': return None
    ver, typ, count, nameoff = struct.unpack_from('<I4sIQ', h, 4)
    typ = typ.decode()
    hdr_extra = 8 if ver in (2, 3) else 0
    if ver == 3: hdr_extra = 12
    fobj.seek(24 + hdr_extra)
    tex = []
    if typ == 'DX10':
        for _ in range(count):
            r = fobj.read(24)
            nh, ext, dh, unk, nchunks, chdr, hgt, wid, mips, fmt, flags, tile = struct.unpack('<I4sIBBHHHBBBB', r)
            chunks = []
            for _ in range(nchunks):
                c = fobj.read(24); off, packed, full, smip, emip, sent = struct.unpack('<QIIHHI', c); chunks.append((packed, full))
            tex.append((wid, hgt, mips, fmt, sum(c[0] for c in chunks), sum(c[1] for c in chunks)))
    else:
        recs = []
        for _ in range(count):
            r = fobj.read(36)
            nh, ext, dh, flags, off, packed, unpacked, sent = struct.unpack('<I4sIIQIII', r)
            recs.append((packed, unpacked))
        tex = recs
    fobj.seek(nameoff); raw = fobj.read()
    names = []; p = 0
    for _ in range(count):
        n = struct.unpack_from('<H', raw, p)[0]
        names.append(norm(raw[p + 2:p + 2 + n].decode('cp1252', 'replace'))); p += 2 + n
    return {'version': ver, 'type': typ, 'count': count, 'names': names, 'meta': tex}

class Index:
    def __init__(self):
        with gzip.open(INDEX, 'rt', encoding='utf-8') as f:
            d = json.load(f)
        self.game = set(); self.where = {}
        for k, v in d['game'].items():
            self.game.update(v)
        self.mo2 = {}
        for m, ent in d['mo2'].items():
            for k, v in ent.items():
                for n in v:
                    self.mo2.setdefault(n, m)
        self.plugins_game = {n.lower() for n in os.listdir(GAME) if n.lower().endswith(('.esp', '.esm', '.esl'))}
        self.plugins_kc = {}
        for zp in glob.glob(r'D:\Claude\Claude outputs\**\*.zip', recursive=True):
            try:
                for nm in zipfile.ZipFile(zp).namelist():
                    if nm.lower().endswith(('.esp', '.esm', '.esl')): self.plugins_kc.setdefault(os.path.basename(nm).lower(), os.path.relpath(zp, r'D:\Claude\Claude outputs'))
            except Exception: pass
        self.plugins_mo2 = {}
        for m in os.listdir(MO2):
            mp = os.path.join(MO2, m)
            if os.path.isdir(mp):
                try:
                    for n in os.listdir(mp):
                        if n.lower().endswith(('.esp', '.esm', '.esl')): self.plugins_mo2.setdefault(n.lower(), m)
                except OSError: pass

def audit(zpath, outdir, idx):
    z = zipfile.ZipFile(zpath)
    rep = collections.OrderedDict(); rep['zip'] = zpath; rep['size'] = os.path.getsize(zpath)
    infos = [i for i in z.infolist() if not i.is_dir()]
    rep['entries'] = len(infos)
    problems = []
    def prob(sev, area, msg): problems.append({'sev': sev, 'area': area, 'msg': msg})
    names_exact = {i.filename.replace('\\', '/') for i in infos}
    names_low = {n.lower(): n for n in names_exact}
    for i in infos:
        n = i.filename.lower()
        if n.endswith(('.ba2', '.dds', '.bk2', '.wav', '.xwm', '.fuz')) and i.compress_type != 0:
            prob('low', 'zip', 'not stored: %s' % i.filename)
        if i.compress_type not in (0, 8):
            prob('high', 'zip', 'compression %d (not Deflate/stored): %s' % (i.compress_type, i.filename))
        if re.search(r'readme', n) and not n.startswith('fomod/'):
            prob('med', 'zip', 'readme shipped: %s' % i.filename)
    fomod = {}
    mc = names_low.get('fomod/moduleconfig.xml')
    if mc:
        raw = z.read(mc)
        head = raw[:80]
        if b"encoding='" in head: prob('high', 'fomod', "single-quoted XML declaration (Vortex breaks)")
        try:
            txt = raw.decode('utf-16') if raw[:2] in (b'\xff\xfe', b'\xfe\xff') else raw.decode('utf-8-sig')
            root = ET.fromstring(re.sub(r'^<\?xml[^>]*\?>', '', txt.strip()))
            srcs = [e.get('source') for e in root.iter() if e.tag in ('file', 'folder') and e.get('source')]
            missing = []; casebad = []
            for s in srcs:
                sn = s.replace('\\', '/').strip('/')
                if sn in names_exact or any(x.startswith(sn + '/') for x in names_exact): continue
                if sn.lower() in names_low or any(x.startswith(sn.lower() + '/') for x in names_low): casebad.append(s); continue
                missing.append(s)
            for s in missing: prob('high', 'fomod', 'source missing: %s' % s)
            for s in casebad: prob('med', 'fomod', 'source case mismatch: %s' % s)
            plugins = list(root.iter('plugin'))
            static = 0; dep = 0
            for pl in plugins:
                td = pl.find('typeDescriptor')
                if td is None: continue
                if td.find('dependencyType') is not None: dep += 1
                else: static += 1
            fomod.update({'sources': len(srcs), 'options': len(plugins), 'auto_detect': dep, 'static': static,
                          'flagDependency': sum(1 for _ in root.iter('flagDependency')), 'fileDependency': sum(1 for _ in root.iter('fileDependency'))})
        except Exception as ex:
            prob('high', 'fomod', 'ModuleConfig parse error: %s' % ex)
    else:
        prob('info', 'fomod', 'no FOMOD')
    inf = names_low.get('fomod/info.xml')
    if inf:
        t = z.read(inf).decode('utf-8', 'replace')
        m = re.search(r'<Version[^>]*>([^<]*)<', t); fomod['version'] = m.group(1) if m else None
        if b"encoding='" in z.read(inf)[:80]: prob('high', 'fomod', 'info.xml single-quoted XML declaration')
    rep['fomod'] = fomod
    archive_names = set(); ba2s = {}
    loose = {norm(re.sub(r'^.*?(?=(meshes|textures|scripts|materials|sound|interface|music|strings|vis|lodsettings|seq|f4se|programs|video|terrain|shadersfx)/)', '', n, flags=re.I)) for n in names_low}
    for i in infos:
        if i.filename.lower().endswith('.ba2'):
            with z.open(i) as f:
                if not f.seekable():
                    prob('low', 'ba2', 'compressed BA2 in zip, read whole: %s' % i.filename); f = io.BytesIO(z.read(i))
                b = ba2_entries(f)
            if not b:
                prob('high', 'ba2', 'not a BA2: %s' % i.filename); continue
            ba2s[i.filename] = {'version': b['version'], 'type': b['type'], 'count': b['count']}
            archive_names.update(b['names'])
            if b['version'] != 8: prob('med', 'ba2', 'BA2 v%d (rule v8): %s' % (b['version'], i.filename))
            if b['type'] == 'GNRL':
                dd = [n for n in b['names'] if n.endswith('.dds')]
                if dd: prob('low', 'ba2', '%d DDS in GNRL archive %s' % (len(dd), i.filename))
            if b['type'] == 'DX10':
                fmts = collections.Counter(); big = []; nomip = []; unc = []
                for n, (w, h, mips, fmt, packed, full) in zip(b['names'], b['meta']):
                    fmts[DXGI.get(fmt, str(fmt))] += 1
                    if max(w, h) > 4096: big.append('%s %dx%d' % (n, w, h))
                    if mips <= 1 and max(w, h) > 64 and 'interface' not in n: nomip.append(n)
                    if fmt in (28, 87, 88, 2, 10) and max(w, h) >= 512: unc.append('%s %s %dx%d' % (n, DXGI.get(fmt), w, h))
                ba2s[i.filename]['formats'] = dict(fmts)
                for x in big[:30]: prob('low', 'texture', '>4K: ' + x)
                for x in nomip[:30]: prob('med', 'texture', 'no mipmaps: ' + x)
                if len(nomip) > 30: prob('med', 'texture', '%d more without mipmaps' % (len(nomip) - 30))
                for x in unc[:30]: prob('low', 'texture', 'uncompressed: ' + x)
    rep['ba2'] = ba2s
    have = archive_names | loose
    plugins = {}
    all_overrides = {}
    for i in infos:
        n = i.filename
        if not n.lower().endswith(('.esp', '.esm', '.esl')): continue
        data = z.read(i)
        try:
            info, recs = parse_plugin(data)
        except Exception as ex:
            prob('high', 'plugin', 'parse fail %s: %s' % (n, ex)); continue
        base = os.path.basename(n)
        pr = {'path': n, 'records': len(recs), 'masters': info['masters'], 'esl': info['esl'], 'esm': info['esm'], 'hedr': info['hedr'], 'author': info['author']}
        if base != base.lower(): prob('med', 'plugin', 'plugin name not lowercase: %s' % n)
        if info['desc']: prob('low', 'plugin', 'TES4 SNAM description not blank: %s' % n)
        if info['hedr'] and info['hedr'][0] not in (1.0, 0.95): prob('high', 'plugin', 'HEDR %.2f: %s' % (info['hedr'][0], n))
        nm = len(info['masters'])
        new = [r for r in recs if (r[1] >> 24) >= nm]
        ovr = [r for r in recs if (r[1] >> 24) < nm]
        maxobj = max([r[1] & 0xFFFFFF for r in new], default=0)
        newcell = sum(1 for r in new if r[0] in ('CELL', 'WRLD'))
        eligible = len(new) <= 4096 and maxobj <= 0xFFF and newcell == 0
        pr.update({'new': len(new), 'overrides': len(ovr), 'max_new_objid': '%06X' % maxobj, 'new_cells': newcell, 'esl_eligible_rough': eligible})
        if eligible and not info['esl']:
            prob('med', 'esl', '%s looks ESL-eligible but is not flagged (new %d, max %06X; confirm with xEdit)' % (n, len(new), maxobj))
        if info['esl'] and not eligible:
            prob('high' if maxobj > 0xFFF or len(new) > 4096 else 'info', 'esl', '%s is ESL-flagged with %d new records, max %06X, %d new CELL/WRLD' % (n, len(new), maxobj, newcell))
        zipplugins = {os.path.basename(x).lower() for x in names_low if x.endswith(('.esp', '.esm', '.esl'))}
        for m in info['masters']:
            ml = m.lower()
            if ml in idx.plugins_game or ml in zipplugins: continue
            if ml in idx.plugins_mo2: pr.setdefault('mo2_masters', {})[m] = idx.plugins_mo2[ml]; continue
            if ml in idx.plugins_kc: pr.setdefault('kc_masters', {})[m] = idx.plugins_kc[ml]; continue
            prob('med', 'masters', '%s master not in game/MO2/KC zips (not installed here): %s' % (n, m))
        sigc = collections.Counter(r[0] for r in recs)
        pr['types'] = dict(sigc.most_common())
        eds = collections.Counter()
        missing_assets = collections.OrderedDict(); external_assets = collections.Counter()
        scripts = set(); frags = set()
        cheat = []; holotape = []; test = []
        for sig, fid, flags, body in recs:
            if not body: continue
            edid = ''
            for s, v in sub_iter(body):
                if s == 'EDID':
                    edid = v.rstrip(b'\0').decode('cp1252', 'replace'); eds[edid] += 1
                elif s in PATH_SUBS and sig not in SKIP_PATH_SIGS and len(v) > 1:
                    pth = v.rstrip(b'\0').decode('cp1252', 'replace')
                    if not re.search(r'\.(nif|dds|bto|btr|hkx)$', pth, re.I): continue
                    full = norm(pth)
                    if not full.startswith(PATH_SUBS[s] + '\\'): full = PATH_SUBS[s] + '\\' + full
                    if full in have or full in idx.game: continue
                    if full in idx.mo2: external_assets[idx.mo2[full]] += 1; continue
                    missing_assets.setdefault(full, '%s %08X %s' % (sig, fid, edid))
                elif s == 'VMAD':
                    a, b = vmad_scripts(v); scripts |= a; frags |= b
            le = edid.lower()
            if (fid >> 24) >= nm and re.search(r'cheat|debug|^test|test$|_test|testcell', le): (cheat if 'cheat' in le or 'debug' in le else test).append('%s %s' % (sig, edid))
            if sig == 'NOTE' and (fid >> 24) >= nm: holotape.append(edid)
        dup = [e for e, c in eds.items() if c > 1 and e]
        for e in dup[:20]: prob('med', 'plugin', '%s duplicate EDID %s' % (base, e))
        for k, v in list(missing_assets.items())[:60]: prob('high', 'assets', '%s missing asset %s (%s)' % (base, k, v))
        if len(missing_assets) > 60: prob('high', 'assets', '%s %d more missing assets' % (base, len(missing_assets) - 60))
        pr['missing_assets'] = len(missing_assets); pr['assets_from_other_mods'] = dict(external_assets)
        miss_scr = []
        for sname in sorted(scripts | frags):
            pth = 'scripts\\' + sname.replace(':', '\\').lower() + '.pex'
            if pth in have or pth in idx.game: continue
            if pth in idx.mo2: pr.setdefault('scripts_from_other_mods', {})[sname] = idx.mo2[pth]; continue
            miss_scr.append(sname)
        for s in miss_scr: prob('high', 'scripts', '%s missing script %s' % (base, s))
        pr['scripts'] = len(scripts); pr['fragment_scripts'] = len(frags)
        for c in cheat: prob('med', 'content', '%s cheat/debug record: %s' % (base, c))
        for c in test: prob('low', 'content', '%s test-named record: %s' % (base, c))
        if holotape: pr['notes'] = holotape[:40]
        ov = {}
        for sig, fid, flags, body in ovr:
            mi = fid >> 24
            ov['%s|%06X' % (info['masters'][mi].lower(), fid & 0xFFFFFF)] = sig
        all_overrides[base] = ov
        plugins[base] = pr
    rep['plugins'] = plugins
    pexs = [n for n in have if n.endswith('.pex')]
    rep['pex_count'] = len(pexs)
    sev_order = {'high': 0, 'med': 1, 'low': 2, 'info': 3}
    problems.sort(key=lambda p: sev_order[p['sev']])
    rep['problem_counts'] = dict(collections.Counter(p['sev'] for p in problems))
    rep['problems'] = problems
    os.makedirs(outdir, exist_ok=True)
    stem = os.path.splitext(os.path.basename(zpath))[0]
    json.dump(rep, open(os.path.join(outdir, stem + ' - audit.json'), 'w', encoding='utf-8'), indent=1)
    json.dump(all_overrides, open(os.path.join(outdir, stem + ' - overrides.json'), 'w', encoding='utf-8'))
    with open(os.path.join(outdir, stem + ' - audit.txt'), 'w', encoding='utf-8') as f:
        f.write('%s\n%d entries, %d bytes\nFOMOD %s\n' % (zpath, len(infos), rep['size'], json.dumps(fomod)))
        for k, v in ba2s.items(): f.write('BA2 %s %s\n' % (k, json.dumps(v)))
        for k, v in plugins.items():
            f.write('PLUGIN %s\n' % json.dumps({x: v[x] for x in v if x not in ('types',)}))
        f.write('\nPROBLEMS %s\n' % json.dumps(rep['problem_counts']))
        for p in problems: f.write('[%s] %s: %s\n' % (p['sev'], p['area'], p['msg']))
    return rep

if __name__ == '__main__':
    outdir = sys.argv[1]
    idx = Index()
    for z in sys.argv[2:]:
        r = audit(z, outdir, idx)
        print(os.path.basename(z), r['problem_counts'], 'plugins', len(r['plugins']))
