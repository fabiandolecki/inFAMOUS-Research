"""Read back saved triangles, material indices and UVs without changing the blend."""
import bpy,json,numpy as np
from pathlib import Path
from collections import Counter
file=Path(bpy.data.filepath)
meta=file.with_suffix('.json')
a=json.loads(meta.read_bytes())
counts=Counter();visible=0
for ob in bpy.context.scene.objects:
    m=ob.data
    n=len(m.polygons)
    assert n and len(m.loops)==3*n
    assert m.attributes['manifest_instance'].domain=='FACE'
    assert not m.validate_material_indices()
    assert not m.validate(verbose=False)
    uv=np.empty(6*n,'f4')
    m.uv_layers.active.data.foreach_get('uv',uv)
    assert np.isfinite(uv).all()
    idx=np.empty(n,'i4')
    m.polygons.foreach_get('material_index',idx)
    textured=np.array([mat.use_nodes for mat in m.materials])[idx]
    counts['textured_faces']+=int(textured.sum())
    if ob.name.startswith('Sector '):
        assert textured.any()
        counts['sectors']+=1
    if not ob.users_collection[0].hide_viewport:
        visible+=n
        counts['visible_textured']+=int(textured.sum())
    counts['faces']+=n;counts['vertices']+=len(m.vertices);counts['objects']+=1
    counts['textured_meshes']+=1
counts['packed_images']=sum(bool(i.packed_file) for i in bpy.data.images)
assert all(counts[k]==v for k,v in a['counts'].items()) and counts['sectors']==99
assert counts['textured_faces']==sum(v for k,v in a['stats'].items() if k.endswith('_textured_faces'))
a.update(reopened=True,verified=dict(counts,visible_faces=visible))
meta.write_text(json.dumps(a,indent=2))
print(a['verified'])
