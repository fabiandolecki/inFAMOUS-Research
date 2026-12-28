"""A32 point classification, testing every intersecting visible mesh and local collision."""
import bpy,json,numpy as np
from pathlib import Path
from mathutils.bvhtree import BVHTree
from collections import Counter
root=Path(__file__).resolve().parents[1]
dest=root/'reports/empire/scene/unified'
rows=json.loads((dest/'surface_gaps.json').read_bytes())['A32']['gaps']
pts=np.array([r['world'] for r in rows])
for r in rows:r.update(nearest=r['distance'],owner='Sector A32',below=None,above=None,collision=None)
def probe(tree,pos,ids,name):
    for j in ids:
        r=rows[j];p=pts[j]-pos
        if name=='collision':
            nearest=tree.find_nearest(p)
            if nearest[3] is not None:r['collision']=[nearest[3],abs(nearest[1].z)]
            continue
        distance=tree.find_nearest(p,r['nearest'])[3]
        if distance is not None and distance<r['nearest']:
            r.update(nearest=distance,owner=name)
        for k,direction in [('below',-1),('above',1)]:
            hit=tree.ray_cast(p,(0,0,direction))
            if hit[3] is not None and (not r[k] or hit[3]<r[k][0]):r[k]=[hit[3],name,abs(hit[1].z)]
graph=bpy.context.evaluated_depsgraph_get()
for ob in bpy.context.scene.objects:
    if ob.users_collection[0].hide_viewport:continue
    pos=np.array(ob.location);box=np.array(ob.bound_box)+pos
    ids=np.flatnonzero(np.all((pts[:,:2]>=box.min(0)[:2]-1500)&(pts[:,:2]<=box.max(0)[:2]+1500),axis=1))
    if ids.size:probe(BVHTree.FromObject(ob,graph),pos,ids,ob.name)
v=[];f=[]
for h in json.loads((root/'exports/empire/collision/A32.json').read_bytes())['records']:
    f.extend([[i+len(v) for i in face] for face in h['faces']]);v.extend(h['vertices'])
probe(BVHTree.FromPolygons(v,f),np.array(bpy.data.objects['Sector A32'].location),range(len(rows)),'collision')
for r in rows:
    col=r['collision']
    r['class']=('neighbor' if r['nearest']<=100 else 'collision_supported' if col and col[0]<10 and col[1]>.95 else 'between' if r['above'] and r['below'] else 'below_only' if r['below'] else 'above_only' if r['above'] else 'open')
(dest/'a32_probe.json').write_text(json.dumps(rows))
print(Counter(r['class'] for r in rows),rows[0])
