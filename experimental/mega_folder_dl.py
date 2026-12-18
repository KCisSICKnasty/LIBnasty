import sys, os, json, base64, struct, urllib.request, hashlib
from Crypto.Cipher import AES
from Crypto.Util import Counter

link, out = sys.argv[1], sys.argv[2]
want = sys.argv[3:]
fh, fk = link.split("/folder/")[1].split("#")


def b64(s):
    s = s.replace("-", "+").replace("_", "/").replace(",", "")
    return base64.b64decode(s + "=" * (-len(s) % 4))


def a32(b):
    return struct.unpack(">%dI" % (len(b) // 4), b)


def to_b(a):
    return struct.pack(">%dI" % len(a), *a)


def api(body):
    req = urllib.request.Request("https://g.api.mega.co.nz/cs?id=1&n=" + fh, data=json.dumps(body).encode(), headers={"Content-Type": "application/json", "User-Agent": "mod-download-client/1.0"})
    return json.loads(urllib.request.urlopen(req, timeout=120).read())


fkey = b64(fk)
nodes = api([{"a": "f", "c": 1, "ca": 1, "r": 1}])[0]["f"]
files = []
hs = {n["h"] for n in nodes}
root = [n["h"] for n in nodes if n["t"] == 1 and n.get("p") not in hs][0]
for n in nodes:
    if n["t"] != 0:
        continue
    parts = dict(x.split(":", 1) for x in n["k"].split("/") if ":" in x)
    ek = b64(parts[root]) if root in parts else b64(list(parts.values())[-1])
    k = AES.new(fkey, AES.MODE_ECB).decrypt(ek)
    ka = a32(k)
    key = to_b((ka[0] ^ ka[4], ka[1] ^ ka[5], ka[2] ^ ka[6], ka[3] ^ ka[7]))
    iv = to_b((ka[4], ka[5]))
    at = AES.new(key, AES.MODE_CBC, b"\0" * 16).decrypt(b64(n["a"]))
    name = json.loads(at[4:].rstrip(b"\0").decode())["n"]
    files.append((name, n["h"], key, iv, n["s"]))
print("files in folder", len(files))
for name, h, key, iv, s in sorted(files):
    print("  ", name, s)
os.makedirs(out, exist_ok=True)
rows = []
for name, h, key, iv, s in files:
    if want and name not in want:
        continue
    g = api([{"a": "g", "g": 1, "n": h}])[0]
    data = urllib.request.urlopen(urllib.request.Request(g["g"], headers={"User-Agent": "mod-download-client/1.0"}), timeout=600).read()
    ctr = Counter.new(64, prefix=iv, initial_value=0)
    plain = AES.new(key, AES.MODE_CTR, counter=ctr).decrypt(data)
    p = os.path.join(out, name)
    open(p, "wb").write(plain)
    rows.append({"name": name, "bytes": len(plain), "expected": s, "sha256": hashlib.sha256(plain).hexdigest(), "source": "https://mega.nz/folder/" + fh})
    print("got", name, len(plain), "expected", s)
json.dump(rows, open(os.path.join(out, "download-receipt.json"), "w"), indent=1)
