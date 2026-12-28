"""Compare only validated native links with independent LOD triangle centers."""
import json,gzip,hashlib,numpy as np
from pathlib import Path
from mathutils.bvhtree import BVHTree
from collections import Counter
root=Path(__file__).resolve().parents[1]
D=root/'reports/empire/scene/unified'
load=lambda f:json.loads(f.read_bytes())
core=(root/'exports/empire/materials/core.xpp').read_bytes()
meta=load(D.parents[1]/'materials/core.json')['package']
assert hashlib.sha256(core).hexdigest()==meta['sha256']
d=memoryview(core)[meta['data_offset']:]
gaps=load(D/'surface_gaps.json')
grid=load(D.parents[1]/'catalog/grid.json')['cells']
out={}
for file in sorted((D/'linked').glob('*.gz')):
    a=json.loads(gzip.decompress(file.read_bytes()));c=a['cell']
    ctr=np.array(grid[c]['center']);n=0;vs=[];fs=[];ids=[];cache={}
    for j,(o,path,q,h,ix,mode,t) in enumerate(a['instances']):
        if mode!='static':continue
        s=a['sections'][str(o)]
        if any(x in s['shader'] for x in ('decal','atlas','glass','translucent')):continue
        if o not in cache:
            v=np.ndarray((s['vertices'],3),'>f4',d,s['position'],(s['stride'],4)).astype(float)
            f=np.frombuffer(d,'>u2',3*s['triangles'],s['indices']).reshape(-1,3).astype('i4')
            cache[o]=v,f
        v,f=cache[o]
        m=np.reshape(t,(3,4));vs.append(v@m[:,:3].T+m[:,3]);fs.append(n+f);ids.extend([j]*len(f));n+=len(v)
    hits=[]
    if fs:
        tree=BVHTree.FromPolygons(np.concatenate(vs).tolist(),np.concatenate(fs).tolist(),all_triangles=True)
        for i,r in enumerate(gaps[c]['gaps']):
            pos,normal,idx,dist=tree.find_nearest(np.array(r['world'])-ctr,100)
            if idx is not None:hits.append([i,ids[idx],dist,abs(normal.z)])
        del tree
    out[c]=hits
(D/'linked_support.json').write_text(json.dumps(out))
print(len(out),sum(len(v) for v in out.values()),len(out['A32']),Counter(x[1] for x in out['A32'] if x[2]<10 and x[3]>.9).most_common(12))
