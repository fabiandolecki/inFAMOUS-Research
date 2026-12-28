"""Evaluate station components against proxy gaps with wrong-orientation controls."""
from pathlib import Path
import numpy as np,json,hashlib
from mathutils.bvhtree import BVHTree
root=Path(__file__).resolve().parents[1]
D=root/'reports/empire/scene/unified'
load=lambda f:json.loads((D/f).read_bytes())
stations=load('stations.json')
gaps=load('surface_gaps.json')
grid=json.loads((D.parents[1]/'catalog/grid.json').read_bytes())['cells']
raw=(root/'exports/empire/materials/core.xpp').read_bytes()
assert hashlib.sha256(raw).hexdigest()==stations['sha256']
payload=json.loads((D.parents[1]/'materials/core.json').read_bytes())['package']['data_offset']
d=memoryview(raw)[payload:]
out={}
for tag,st in stations['stations'].items():
    c=tag.split('_')[0];ctr=np.array(grid[c]['center'])
    pts=np.array([r['world'] for r in gaps[c]['gaps']])-ctr
    rot=np.array(st['root'])[:3,:3]
    for q in sorted(set(row[0] for row in st['rows'])):
        vs=[];fs=[];n=0
        for comp,h,k,t in st['rows']:
            if comp!=q:continue
            s=stations['bank'][str(k)]
            v=np.ndarray((s['vertices'],3),'>f4',d,s['position'],(s['stride'],4))
            f=np.frombuffer(d,'>u2',3*s['triangles'],s['indices']).reshape(-1,3).astype(int)
            m=np.reshape(t,(3,4));vs.append(v@m[:,:3].T+m[:,3]);fs.append(n+f);n+=len(v)
        tree=BVHTree.FromPolygons(np.concatenate(vs).tolist(),np.concatenate(fs).tolist(),all_triangles=True)
        distances=[tree.find_nearest(pt)[3] for pt in pts]
        ctrl=[tree.find_nearest(pt@np.array([[0,-1,0],[1,0,0],[0,0,1]]))[3] for pt in pts]
        hits=sum(x<10 for x in distances);bad=sum(x<10 for x in ctrl)
        out[tag+'_'+str(q)]=dict(hits=hits,control=bad,distances=distances)
        print(tag,q,hits,bad)
(D/'station_support.json').write_text(json.dumps(out))
