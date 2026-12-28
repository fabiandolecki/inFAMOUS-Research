"""Test all unresolved samples against visible neighbours and per-instance native geometry."""
import json,gzip,hashlib
from pathlib import Path
import bpy,numpy as np
from mathutils.bvhtree import BVHTree
from collections import defaultdict,Counter
root=Path(__file__).resolve().parents[1]
D=root/'reports/empire/scene/unified'
load=lambda p:json.loads(p.read_bytes())
gaps=load(D/'surface_gaps.json');before=load(D/'gap_readback.json')
report=load(D.parents[1]/'catalog/proxy.json')
raw=(root/'staging/EMPIRE/original/EMPIRE.xpp').read_bytes()
assert hashlib.sha256(raw).hexdigest()==report['sha256']
data=memoryview(raw)[report['payload_file_offset']:]
sec={s['offset']:s for s in report['sections']}
graph=bpy.context.evaluated_depsgraph_get()
def tri(r):
    s=sec[r['section']]
    v=np.ndarray((s['vertex_count'],3),'>f4',data,s['position_offset'],(16,4))+s['center']
    f=np.frombuffer(data,'>u2',3,s['index_offset']+6*r['triangle'])
    return v[f]
def closest(ob,rows):
    tree=BVHTree.FromObject(ob,graph)
    ctr=np.array(ob.location);attr=ob.data.attributes['manifest_instance'].data
    for r in rows:
        p=np.array(r['world'])-ctr
        q,n,i,d=tree.find_nearest(p,r['distance'])
        if i is not None:r.update(distance=d,object=ob.name,instance=attr[i].value)
out=[]
for c,meta in gaps.items():
    if not before[c]['after']:continue
    rows=[dict(r,cell=c,sample=i) for i,r in enumerate(meta['gaps'])]
    for ob in bpy.context.scene.objects:
        if ob.name in ('Surface '+c,'Captured '+c) or ob.name.startswith('Station '+c+'_'):closest(ob,rows)
    rem=[r for r in rows if r['distance']>100]
    assert len(rem)==before[c]['after']
    out.extend(rem)
pts=np.array([r['world'] for r in out])
for ob in bpy.context.scene.objects:
    if ob.users_collection[0].hide_viewport:continue
    box=np.array(ob.bound_box)+np.array(ob.location)
    ids=np.flatnonzero(np.all((pts>=box.min(0)-100)&(pts<=box.max(0)+100),axis=1))
    near=[out[i] for i in ids if not ob.name.endswith(' '+out[i]['cell'])]
    if near:closest(ob,near)
for c in sorted(set(r['cell'] for r in out)):
    rows=[r for r in out if r['cell']==c and r['distance']>100]
    if not rows:continue
    ob=bpy.data.objects['Review '+c]
    ctr=np.array(ob.location)
    m=ob.data;attr=m.attributes['manifest_instance'].data
    v=np.empty(len(m.vertices)*3,'f4');m.vertices.foreach_get('co',v)
    f=np.empty(len(m.loops),'i4');m.loops.foreach_get('vertex_index',f)
    tree=BVHTree.FromPolygons(v.reshape(-1,3).tolist(),f.reshape(-1,3).tolist(),all_triangles=True)
    for r in rows:
        p=tri(r)-ctr
        assert np.linalg.norm(p.mean(0)+ctr-r['world'])<.1
        norm=np.cross(p[1]-p[0],p[2]-p[0]);norm/=np.linalg.norm(norm)
        probes=[]
        for point in [p.mean(0),*p,*((p+np.roll(p,1,axis=0))/2)]:
            q,n,i,d=tree.find_nearest(point)
            probes.append([attr[i].value,d,abs(float(np.dot(n,norm)))])
        r['probes']=probes
    del tree
(D/'remaining_probe.json').write_text(json.dumps(out))
print(len(out),sum(r['distance']<=100 for r in out),sum(r.get('probes',[[0,1000]])[0][1]<10 for r in out))
for r in out:
    if r['cell']=='A32':print(r['triangle'],[(i,round(d,1),round(n,2)) for i,d,n in r.get('probes',[])][:4])

