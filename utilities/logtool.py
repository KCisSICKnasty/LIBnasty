import json,hashlib,shutil,os,sys
from pathlib import Path
_REPO_ROOT=str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT not in sys.path: sys.path.insert(0,_REPO_ROOT)
from config.libnasty_paths import get_path
_WORK=str(get_path('workspace_root','.'))
LIB=str(get_path('script_library','.'))
MAN=os.path.join(LIB,'Agent Work Scripts','manifest.json')
def log(src,rel,status,collection):
    data=open(src,'rb').read();h=hashlib.sha256(data).hexdigest()
    dst=os.path.join(LIB,rel);os.makedirs(os.path.dirname(dst),exist_ok=True);shutil.copy2(src,dst)
    assert hashlib.sha256(open(dst,'rb').read()).hexdigest()==h
    raw=open(MAN,'rb').read();crlf=b'\r\n' in raw
    m=json.loads(raw.decode('utf-8-sig'))
    if any(e.get('sha256')==h and e.get('library_relative_path')==rel for e in m): return len(m),False
    m.append({'source_relative_path':os.path.relpath(src,_WORK) if src.lower().startswith(_WORK.lower()) else os.path.basename(src),'library_relative_path':rel,'source_path':src,'bytes':len(data),'sha256':h,'status':status,'collection':collection})
    out=json.dumps(m,indent=1,ensure_ascii=False)
    if crlf: out=out.replace('\n','\r\n')
    open(MAN,'wb').write(out.encode('utf-8'))
    return len(m),True
if __name__=='__main__':
    src,rel,status,coll=sys.argv[1:5]
    print(log(src,rel,status,coll))
