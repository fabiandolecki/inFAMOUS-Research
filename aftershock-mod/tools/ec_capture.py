"""Match native position and index buffers from staged XPP to RRC draw commands."""
import argparse
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path
from world_census import ROOT
from trace_c18_draws import match_meshes
from rsx_capture_index import index_capture
from inspect_rsx_transforms import draw_states, position_matrix, state_summary, as_float

STAGED = {'A32':'v0.3.0', 'A16':'','C18':'v0.3.2','C14':'v0.3.2','C15':'v0.3.2'}
OUT = ROOT/'reports/empire/scene'
CAPTURES = [*sorted((ROOT/'staging/v0.3.1/captures').glob('*.rrc.gz')),
            *sorted((ROOT/'staging/v0.3.2/rpcs3-isolated/captures').glob('*.rrc.gz'))]

def path_for(c):
    return ROOT/'staging'/STAGED[c]/c/'original'/(c+'.xpp')

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def capture(path, force=False):
    target = OUT/(path.name.split('_')[1]+'.json')
    sources = {c:digest(path_for(c)) for c in STAGED}
    signature = dict(schema=2, sources=sources, capture=digest(path),
        code={p:digest(ROOT/'tools'/p) for p in ('ec_capture.py','inspect_rsx_transforms.py','trace_c18_draws.py','rsx_capture_index.py')})
    if target.is_file() and not force:
        saved=json.loads(target.read_text())
        if saved['inputs']==signature:
            return saved
    with gzip.open(path,'rb') as f:
        data=f.read(512*1024**2+1)
    if len(data)>512*1024**2:
        raise ValueError("Capture too large")
    frame=index_capture(data)
    draws={}
    # Batches keep register and shader state copies bounded.
    for c in STAGED:
        for i, matches in match_meshes(data,frame,path_for(c).read_bytes()).items():
            for s,v,idx,stride,address in matches:
                draws.setdefault(i,[]).append(dict(cell=c, offset=s.record_offset, position_bytes=len(v),
                    index_bytes=len(idx), stride=stride, address=address))
    rows=[]
    states=draw_states(frame,set(draws))
    for i, candidates in sorted(draws.items()):
        if i not in states: continue
        state=states[i]
        regs,constants,prog=state
        valid=[d for d in candidates if regs.get(0x1680,0)&0x7fffffff==d['address'] and
               regs.get(0x1740,0)&0xffff==d['stride']*256+0x32]
        if not valid: continue
        m=position_matrix(state)
        rows.append(dict(cmd=i,candidates=valid,state=state_summary(regs),slots=m[0] if m else None,
            matrix=m[1] if m else None, declaration=[(regs.get(0x1740+4*j,0)&0xffff,regs.get(0x1680+4*j,0)&0x7fffffff) for j in range(16)],
            other_constants={str(k//4):[constants.get(k+j,0) for j in range(4)] for k in range(0,128,4)
                if k in constants and all(abs(constants.get(k+j,0))<1e12 for j in range(4))}))
    result=dict(inputs=signature,path=str(path.relative_to(ROOT)),commands=len(frame['commands']),draws=rows)
    OUT.mkdir(parents=True,exist_ok=True)
    target.with_suffix('.tmp').write_text(json.dumps(result,allow_nan=False))
    target.with_suffix('.tmp').replace(target)
    return result

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--frames',type=int,nargs='+',default=[0],help='Zero-based capture indices in filename order')
    ap.add_argument('--force',action='store_true',help='Ignore matching cached inputs')
    args=ap.parse_args()
    for i in args.frames:
        frame=capture(CAPTURES[i],args.force)
        print(i,len(frame['draws']),Counter((x['cell'],bool(d['matrix'])) for d in frame['draws'] for x in d['candidates']),flush=True)
