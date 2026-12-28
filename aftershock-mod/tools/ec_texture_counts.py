import bpy,numpy as np
from collections import Counter
stats=Counter()
for ob in bpy.context.scene.objects:
    m=ob.data;idx=np.empty(len(m.polygons),'i4')
    m.polygons.foreach_get('material_index',idx)
    stats[ob.name.split()[0]]+=int(np.array([mat.use_nodes for mat in m.materials])[idx].sum())
print(stats,sum(stats.values()))
