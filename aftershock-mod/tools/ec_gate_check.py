"""Independent saved-project mesh, visibility attribute and world-space coverage checks."""
from pathlib import Path
import bpy,json,numpy as np,runpy,gzip
from mathutils.bvhtree import BVHTree
from collections import Counter
root=Path(__file__).resolve().parents[1];D=root/'reports/empire/scene/unified'
file=Path(bpy.data.filepath)
assert file.name=='Empire_Selectors_99.blend'
rows=json.loads((D/'runtime_gaps.json').read_bytes())['samples']
rows=[x for x in rows if x['distance']>100]
assert len(rows)==617
pts=np.array([x['world'] for x in rows]);graph=bpy.context.evaluated_depsgraph_get()
counts=Counter();ids=set()
codes=json.loads(gzip.decompress((D/'gate_bytes.json.gz').read_bytes()))
for ob in bpy.context.scene.objects:
    m=ob.data
    if ob.get('evidence_group'):
        c=ob['sector'];n=len(m.polygons)
        idx=np.empty(n,'i4');m.attributes['manifest_instance'].data.foreach_get('value',idx)
        vals=np.empty(n,'i4');m.attributes['gate_bytes'].data.foreach_get('value',vals)
        fields=np.array(codes[c],dtype='i4')
        assert np.array_equal(fields[:,1:][idx].astype('u1'),vals.astype('>u4').view('u1').reshape(-1,4))
        m.attributes['gate_class'].data.foreach_get('value',vals)
        if ob.users_collection[0].hide_viewport:
            for i,v in enumerate(np.bincount(vals)):counts[str(i)]+=int(v)
    if not ob.get('native_addition'):continue
    assert not ob.users_collection[0].hide_viewport
    attr=m.attributes['manifest_instance'].data
    ids.update(x.value for x in attr)
    tree=BVHTree.FromObject(ob,graph);ctr=np.array(ob.location)
    for r,p in zip(rows,pts):
        _,_,i,d=tree.find_nearest(p-ctr,r['distance'])
        if i is not None:r.update(distance=d,object=ob.name,instance=attr[i].value)
assert set(range(49))==ids and counts==json.loads(file.with_suffix('.json').read_bytes())['hidden_gate_faces']
rem=Counter(x['cell'] for x in rows if x['distance']>100)
(D/'selector_gaps.json').write_text(json.dumps(dict(before=len(rows),remaining=sum(rem.values()),by_cell=rem,samples=rows)))
print(sum(rem.values()),rem['C10'],rem.most_common(4),flush=True)
runpy.run_path(str(root/'tools/ec_check_unified.py'))
