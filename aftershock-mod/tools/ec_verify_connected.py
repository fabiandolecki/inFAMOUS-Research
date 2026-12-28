"""Reopen connected export and repeat the original gap test on visible additions."""
from pathlib import Path
import bpy,sys,json,gzip,runpy
import numpy as np
from mathutils.bvhtree import BVHTree
from collections import defaultdict
file=Path(bpy.data.filepath)
assert file.name=='Empire_Connected_99.blend'
root=Path(__file__).resolve().parents[1]
D=root/'reports/empire/scene/unified'
gaps=json.loads((D/'surface_gaps.json').read_bytes())
a32=json.loads((D/'a32_evidence.json').read_bytes())
selection=json.loads(gzip.decompress((D/'placement.json.gz').read_bytes()))
scene=bpy.context.scene
graph=bpy.context.evaluated_depsgraph_get()
out={};samples=[]
for c,s in gaps.items():
    rows=s['gaps']
    ctr=np.array(bpy.data.objects['Sector '+c].location)
    pts=[np.array(x['world'])-ctr for x in rows]
    closest=[(x['distance'],'baseline',-1) for x in rows]
    added=[ob for ob in scene.objects if ob.name in ['Surface '+c,'Captured '+c] or ob.name.startswith('Station '+c+'_')]
    for ob in added:
        assert not ob.users_collection[0].hide_viewport and np.allclose(ctr,ob.location)
        tree=BVHTree.FromObject(ob,graph)
        attr=ob.data.attributes['manifest_instance'].data
        for j,p in enumerate(pts):
            _,_,idx,dist=tree.find_nearest(p,closest[j][0])
            if idx is not None:
                instance=attr[idx].value
                closest[j]=(dist,ob.name,instance)
        del tree
    remaining=sum(t[0]>100 for t in closest)
    out[c]=dict(before=len(rows),after=remaining,within10=sum(t[0]<10 for t in closest))
    if c=='A32':
        for x,(dist,name,j) in zip(a32,closest):
            x.update(final_distance=dist,final_object=name,final_instance=j)
            samples.append(x)
    for group in ('Surface','Captured','Review'):
        if not selection[c].get(group):continue
        ob=bpy.data.objects[group+' '+c]
        assert ob.users_collection[0].hide_viewport==(group=='Review')
        ids=np.empty(len(ob.data.polygons),'i4')
        ob.data.attributes['manifest_instance'].data.foreach_get('value',ids)
        assert set(np.unique(ids))<=set(selection[c][group])
(D/'a32_final.json').write_text(json.dumps(samples,indent=1))
(D/'gap_readback.json').write_text(json.dumps(out,indent=1))
print('A32',out['A32'],'all',sum(x['after'] for x in out.values()),flush=True)
runpy.run_path(str(root/'tools/ec_check_unified.py'))
