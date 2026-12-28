"""Replace inferred batches in memory with native, independently gated linked rows."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from ec_unified import *
file=OUT/'Empire_Connected_99.blend'
assert not file.exists() and Path(bpy.data.filepath).name=='Empire_Unified_99_Stations.blend'
before=load(Path(bpy.data.filepath).with_suffix('.json'))
assert before['reopened'] and summary()==before['counts']
for ob in list(bpy.context.scene.objects):
    if ob.name.startswith('Shared '):
        m=ob.data;bpy.data.objects.remove(ob,do_unlink=True)
        if not m.users:bpy.data.meshes.remove(m)
for col in list(bpy.data.collections):
    if col.name.startswith('Core   /   Inferred') and not col.objects:bpy.data.collections.remove(col)
for mat in list(bpy.data.materials):
    if not mat.users:bpy.data.materials.remove(mat);continue
    if not mat.use_nodes:continue
    for node in mat.node_tree.nodes:
        if node.type=='TEX_IMAGE' and node.image:
            path=Path(bpy.path.abspath(node.image.filepath)).resolve()
            if path.is_relative_to(ROOT):mats[path.relative_to(ROOT).as_posix()]=mat
for im in list(bpy.data.images):
    if not im.users and im.packed_file:bpy.data.images.remove(im)
cols={k:collection(label,hide=k=='Review') for k,label in [('Captured','Linked   /   Captured placements'),('Surface','Linked   /   Proxy-supported surfaces'),('Review','Linked   /   Visibility unresolved')]}
core=(E/'materials/core.xpp').read_bytes()
meta=load(R/'materials/core.json')['package']
assert hashlib.sha256(core).hexdigest()==meta['sha256']
d=memoryview(core)[meta['data_offset']:]
support=load(D/'linked_support.json')
runtime=defaultdict(set);frames=list(D.glob('linked_runtime_*.json'))
assert len(frames)==7
for f in frames:
    for x in load(f)['rows']:
        if len(x['fits'])!=1:continue
        tag,j,t,b=x['fits'][0]
        if tag.endswith('-linked') and t<.05 and b<.0001:runtime[tag.split('-')[0]].add(j)
placement={}
stats['base_textured_faces']=before['verified']['visible_textured']+sum(len(ob.data.polygons) for ob in bpy.context.scene.objects if ob.name.startswith('Bridge ') and ob.users_collection[0].hide_viewport and all(mat.use_nodes for mat in ob.data.materials))
for num,f in enumerate(sorted((D/'linked').glob('*.gz'))):
    a=json.loads(gzip.decompress(f.read_bytes()));c=a['cell']
    assert a['core']==meta['sha256']
    ctr=bpy.data.objects['Sector '+c].location.copy()
    supported={j for i,j,dist,n in support[c] if dist<10 and n>.9}
    seen={};dups={};groups=defaultdict(list)
    rows=a['instances']
    for j in sorted(range(len(rows)),key=lambda j:(j not in runtime[c],j not in supported)):
        o,path,q,h,ix,mode,t=rows[j]
        s=a['sections'][str(o)]
        if mode!='static' and j not in runtime[c]:
            stats['excluded_states']+=1;continue
        key=(s['hash'],s['material'],tuple(t))
        if key in seen:dups[j]=seen[key];continue
        seen[key]=j
        group='Captured' if j in runtime[c] else 'Surface' if j in supported else 'Review'
        groups[group].append((j,o,s,t,s['png'],True))
    placement[c]=dict(duplicates=dups)
    for group,items in groups.items():
        ob=batch(group+' '+c,cols[group],ctr,d,items)
        if ob:ob['manifest']='reports/empire/scene/unified/linked/'+f.name
        placement[c][group]=[i[0] for i in items]
    if num%20==0:print(num,c,flush=True)
assert len(placement)==99
(D/'placement.json.gz').write_bytes(gzip.compress(json.dumps(placement).encode(),1))
sc=bpy.context.scene
sc.name='Empire City | Connected'
sc['coverage']='99 native sectors. Review is hidden pending visibility evidence. See research/EC_REPORT.md.'
audit=dict(counts=summary(),stats=dict(stats),reopened=False)
print(audit,flush=True)
bpy.ops.wm.save_as_mainfile(filepath=str(file),compress=True)
file.with_suffix('.json').write_text(json.dumps(audit,indent=2))

