"""Compare horizontal base LOD triangle centers with the corresponding native cell."""
import bpy,json,hashlib
import numpy as np
from mathutils.bvhtree import BVHTree
from pathlib import Path
root=Path(__file__).resolve().parents[1]
r=root/'reports/empire'
proxy=json.loads((r/'catalog/proxy.json').read_bytes())
raw=(root/'staging/EMPIRE/original/EMPIRE.xpp').read_bytes()
assert hashlib.sha256(raw).hexdigest()==proxy['sha256']
d=memoryview(raw)[proxy['payload_file_offset']:]
graph=bpy.context.evaluated_depsgraph_get()
out={}
for ob in bpy.context.scene.objects:
    if not ob.name.startswith('Sector '):continue
    c=ob.name.split()[1]
    tree=BVHTree.FromObject(ob,graph)
    samples=[]
    for inst in proxy['instances']:
        if inst['matrix'] or inst['texture_cell']!=c:continue
        s=proxy['sections'][inst['section']]
        xyz=np.ndarray((s['vertex_count'],3),'>f4',d,s['position_offset'],(16,4))+s['center']
        f=np.frombuffer(d,'>u2',s['triangle_count']*3,s['index_offset']).reshape(-1,3)
        a,b,z=xyz[f].transpose(1,0,2)
        norm=np.cross(b-a,z-a)
        area=np.linalg.norm(norm,axis=1)/2
        for j in np.flatnonzero((area>=10000)&(np.abs(norm[:,2])>=1.9*area)):
            pt=(a[j]+b[j]+z[j])/3
            distance=tree.find_nearest(pt-np.array(ob.location))[3]
            samples.append(dict(section=s['offset'],triangle=int(j),area=float(area[j]),world=pt.tolist(),distance=distance))
    out[c]=dict(samples=len(samples),near=sum(x['distance']<10 for x in samples),
        gaps=sorted([x for x in samples if x['distance']>100],key=lambda x:-x['area']))
(r/'scene/unified/surface_gaps.json').write_text(json.dumps(out))
print(len(out),sum(x['samples'] for x in out.values()),sum(x['near'] for x in out.values()),sum(len(x['gaps']) for x in out.values()),len(out['A32']['gaps']))
