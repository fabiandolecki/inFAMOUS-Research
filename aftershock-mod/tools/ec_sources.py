"""Cache only selected XPP entries by indexed seek and verify against the original census."""
import argparse
from collections import defaultdict
from functools import lru_cache
import hashlib
import json
from pathlib import Path
from ec_capture import STAGED, path_for, ROOT, OUT
from infamous_xpp_textures.psarc import read_toc, _read_entry

CACHE=ROOT/'staging/empire/verified'
BASE=ROOT/'staging/v0.3.2/rpcs3-isolated/dev_hdd0/game/BCUS98119/USRDIR/cache/psarc'
NAMES=(ROOT/'staging/disc-files/PS3_GAME/USRDIR/cache/oid_manifest.txt').read_text(errors='replace').splitlines()

@lru_cache(None)
def census():
    return {Path(x['entry']).stem:x for x in json.loads((ROOT/'reports/v0.2.0/world-census.json').read_text())['packages']}

def source(c):
    if c not in census(): raise ValueError(c)
    return path_for(c) if c in STAGED else CACHE/(c+'.xpp')

def checked(c):
    raw=source(c).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=census()[c]['sha256']:
        raise ValueError(f'{c}: source differs from census')
    return raw

def stage(cells):
    pending=defaultdict(dict)
    CACHE.mkdir(parents=True,exist_ok=True)
    for c in cells:
        dest=source(c)
        if dest.exists(): checked(c)
        elif c in STAGED: raise FileNotFoundError(dest)
        else:
            ref=census()[c]
            loc=Path(ref['archive'])
            pending[BASE/loc.parent.name/loc.name][ref['entry']]=c
    for archive,want in pending.items():
        info,entries,names,blocks=read_toc(archive)
        with archive.open('rb') as f:
            for name,ent in zip(names,entries[1:]):
                if name not in want: continue
                c=want.pop(name)
                raw=_read_entry(f,ent,blocks,info['block_size'])
                if hashlib.sha256(raw).hexdigest()!=census()[c]['sha256']:
                    raise ValueError(f'{c}: rejected, unexpected archive member hash')
                tmp=source(c).with_suffix('.tmp')
                tmp.write_bytes(raw)
                tmp.rename(source(c))
        if want: raise KeyError(want)
    OUT.mkdir(exist_ok=True,parents=True)
    rows={c:dict(file=str(source(c).relative_to(ROOT)),sha256=v['sha256'],bytes=v['bytes'],
                 entry=v['entry'],archive=Path(v['archive']).name) for c,v in census().items() if c in cells}
    (OUT/('sources.json' if len(rows)==len(census()) else 'selection.json')).write_text(json.dumps(rows,indent=2))
    print('Verified',len(rows),'entries,',sum(x['bytes'] for x in rows.values()),'bytes')

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('cells',nargs='+',help='Cell names or ALL for the 111 census entries')
    args=ap.parse_args()
    stage(list(census()) if args.cells==['ALL'] else args.cells)
