"""Survey checked, already staged XPP files only. Never read game archives."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

import ec_collision as ec
from ec_sources import checked, census, source


def run(cells, force, export):
    catalog = ec.names()
    cache = ec.REPORT / 'survey.json'
    code = hashlib.sha256(Path(ec.__file__).read_bytes()+Path(__file__).read_bytes()+
                          ec.MANIFEST.read_bytes()).hexdigest()
    previous = json.loads(cache.read_bytes()) if cache.exists() else {}
    rows = previous.get('cells',{}) if previous.get('code')==code else {}
    target = list(census()) if cells==['ALL'] else cells
    for index,c in enumerate(target):
        path=source(c)
        if not path.exists():
            rows[c] = dict(status='UNTESTED',reason='not staged')
            continue
        key=[census()[c]['sha256'],path.stat().st_size,path.stat().st_mtime_ns]
        if not force and not export and rows.get(c,{}).get('key')==key:
            continue
        raw=checked(c)
        try:
            result=ec.parse(raw,c,catalog,partial=True)
        except ValueError as error:
            rows[c]=dict(key=key,status='FAILED',reason=str(error))
        else:
            rejected=result['unsupported']
            rows[c]=dict(key=key,status='PARTIALLY CONFIRMED' if rejected else 'CONFIRMED',
                         unsupported=rejected,summary=ec.summary(result))
            if export:
                ec.export(result)
        if index%10==0:
            ec.write_json(cache,dict(code=code,cells=rows))
    totals = Counter()
    status = Counter(r['status'] for r in rows.values())
    for row in rows.values():
        for k,v in row.get('summary',{}).items():
            if type(v)==int:
                totals[k]+=v
    ec.write_json(cache,dict(code=code,cells=rows,status=status,totals=totals))
    print(status, totals)
    print(Counter(r['reason'] for r in rows.values() if 'reason' in r))


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('cells',nargs='+',help='Census IDs or ALL')
    ap.add_argument('--export',action='store_true',help='Also export requested supported sectors')
    ap.add_argument('--force',action='store_true',help='Re-read unchanged staged files')
    args=ap.parse_args()
    run(args.cells,args.force,args.export)
