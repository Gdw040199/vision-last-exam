import json,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
def unique(pairs):
    if len(pairs)!=len(dict(pairs)):raise ValueError()
    return dict(pairs)
def valid(x):
    if not isinstance(x,dict) or set(x)!={'exit','visits','partner'}:return False
    for field,n in [('exit',6),('visits',6),('partner',178)]:
        if type(x[field])!=list or len(x[field])!=n or any(type(i)!=int for i in x[field]):return False
    if sorted(x['exit'])!=list(range(1,7)) or min(x['visits'])<0 or sum(x['visits'])!=178:return False
    p=x['partner']
    return all(1<=j<=178 and j!=i and p[j-1]==i for i,j in enumerate(p,1))
def grade(p):
    ref=json.loads((HERE/'answer.json').read_text())
    try:
        if p.is_symlink() or not p.is_file() or p.stat().st_size>8192:return 0
        obj=json.loads(p.read_text(encoding='utf8'),object_pairs_hook=unique)
        return int(valid(obj) and obj==ref)
    except (RecursionError,OSError,ValueError):return 0
if __name__=='__main__':print(grade(Path(sys.argv[1])))
