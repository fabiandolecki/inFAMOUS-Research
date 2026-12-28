"""Repeat remaining-sample queries against saved visible objects only."""
from pathlib import Path
import numpy as np,bpy,json,runpy,gzip
from mathutils.bvhtree import BVHTree
from collections import Counter
file=Path(bpy.data.filepath)
assert file.name=='Empire_Runtime_99.blend'
D=Path(__file__).resolve().parents[1]/'reports/empire/scene/unified'
rows=json.loads((D/'remaining_probe.json').read_bytes())
assert len(rows)==776
codes=json.loads(gzip.decompress((D/'visibility_codes.json.gz').read_bytes()))
pts=np.array([r['world'] for r in rows]);graph=bpy.context.evaluated_depsgraph_get()
counts=Counter();outside=Counter()
for ob in bpy.context.scene.objects:
    group=ob.get('evidence_group')
    if group:
        m=ob.data;counts[group]+=len(m.polygons)
        assert ob.users_collection[0].hide_viewport==(group not in ('Drawn','Corroborated'))
        ids=np.empty(len(m.polygons),'i4');vals=ids.copy()
        m.attributes['manifest_instance'].data.foreach_get('value',ids)
        m.attributes['camera_mask'].data.foreach_get('value',vals)
        assert np.array_equal(vals,np.array(codes[ob['sector']])[ids,0])
        outside[group]+=int((vals==0).sum())
    elif not ob.name.startswith(('Fixture ','Gurney ')):continue
    if ob.users_collection[0].hide_viewport:continue
    ctr=np.array(ob.location);box=np.array(ob.bound_box)+ctr
    ix=np.flatnonzero(np.all((pts>=box.min(0)-100)&(pts<=box.max(0)+100),axis=1))
    if not len(ix):continue
    tree=BVHTree.FromObject(ob,graph)
    for j in ix:
        r=rows[j];p,n,i,d=tree.find_nearest(pts[j]-ctr,r['distance'])
        if i is not None:r.update(distance=d,object=ob.name,instance=ob.data.attributes['manifest_instance'].data[i].value)
    del tree
for r in rows:r.pop('probes',None)
rem=[r for r in rows if r['distance']>100]
audit=dict(remaining=len(rem),samples=rows,by_cell=Counter(r['cell'] for r in rem),outside=outside)
(D/'runtime_gaps.json').write_text(json.dumps(audit))
print('Remaining',len(rem),'A32',[(x['object'],round(x['distance'],2)) for x in rows if x['cell']=='A32'],flush=True)
runpy.run_path(str(Path(__file__).with_name('ec_check_unified.py')))
