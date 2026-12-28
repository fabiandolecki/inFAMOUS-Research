"""Probe unresolved samples against native core components without editing any scene."""
from pathlib import Path
import gzip,json,hashlib,struct
from collections import Counter,defaultdict
from mathutils.bvhtree import BVHTree
import numpy as np
root=Path(__file__).resolve().parents[1];D=root/'reports/empire/scene/unified'
read=lambda f:json.loads(f.read_bytes())
graph=json.loads(gzip.decompress((D/'city_graph.json.gz').read_bytes()))
meta=read(D.parents[1]/'materials/core.json')['package']
raw=(root/'exports/empire/materials/core.xpp').read_bytes()
assert hashlib.sha256(raw).hexdigest()==meta['sha256']
d=memoryview(raw)[meta['data_offset']:]
origin=np.array(read(D.parents[1]/'catalog/grid.json')['cells']['C18']['center'])
by=defaultdict(list);points=defaultdict(list)
for r in read(D/'runtime_gaps.json')['samples']:
    if r['distance']>100:points[r['cell']].append(r)
cache={}
for j,(c,path,oid,q,h,o,t) in enumerate(graph['items']):
    if c not in points:continue
    s=graph['sections'][str(o)]
    if not s['png'] or any(k in s['shader'] for k in ('decal','glass','atlas','prelit','imposter','translucent','cutout')):continue
    if any(k in s['name'].lower() for k in ('broken','damage','light_')):continue
    if c+'_'+str(path[0]) in ('A32_869','C18_576','A9_373','B20_207','B32_464'):continue
    link=struct.unpack_from('>I',d,q+144)[0]+10*h
    if struct.unpack_from('>H',d,link)[0]&0xf800 or bytes(d[link+6:link+9])!=b'\0\0\xff':continue
    by[c].append(j)
out=[]
for c,rows in points.items():
    pts=np.array([r['world'] for r in rows])-origin
    ids=[];vs=[];fs=[];n=0
    for j in by[c]:
        o,t=graph['items'][j][-2:];s=graph['sections'][str(o)]
        if o not in cache:
            v=np.ndarray((s['vertices'],3),'>f4',d,s['position'],(s['stride'],4)).astype(float)
            f=np.frombuffer(d,'>u2',3*s['triangles'],s['indices']).reshape(-1,3).astype(int)
            cache[o]=v,f
        v,f=cache[o];m=np.reshape(t,(3,4));x=v@m[:,:3].T+m[:,3]
        if not np.any(np.all((pts>=x.min(0)-100)&(pts<=x.max(0)+100),axis=1)):continue
        ids.extend([j]*len(f));vs.append(x);fs.append(f+n);n+=len(x)
    if not fs:continue
    tree=BVHTree.FromPolygons(np.concatenate(vs).tolist(),np.concatenate(fs).tolist(),all_triangles=True)
    for pt,r in zip(pts,rows):
        _,normal,i,dist=tree.find_nearest(pt,100)
        if i is not None:
            j=ids[i];s=graph['sections'][str(graph['items'][j][5])]
            out.append([c,r['sample'],j,dist,abs(normal.z),s['name']])
    del tree
(D/'graph_support.json').write_text(json.dumps(out))
hits=[x for x in out if x[3]<10 and x[4]>.9]
print(len(out),len(hits),Counter(x[5] for x in hits).most_common(10),Counter(x[5] for x in out if x[0]=='C10'))
