import sys, os
sys.path.insert(0, "D:/Claude/MERGEnasty/src")
from mergenasty.ba2.archive import read_archive
S = "F:/Claude/Sources/Imported Donor Mods/S.P.E.C.I.A.L. 105682 1.17/scripts/Fragments/Perks/"
for f in read_archive(open("D:/Claude/ambitious/build/ambitious - main.ba2", "rb").read()):
    b = f.name.replace("\\", "/").split("/")[-1]
    if b.lower().startswith(("prkf_hacker", "prkf_locksmith")):
        s = open(S + b, "rb").read()
        print(b, "same" if s == f.data else "DIFF", len(f.data), len(s))
