"""Save a separate evidence-layered view, leaving prior exports unchanged."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from ec_unified import *
def gz(name):return json.loads(gzip.decompress((D/name).read_bytes()))
target=OUT/'Empire_Runtime_99.blend'
assert not target.exists() and Path(bpy.data.filepath).name=='Empire_Connected_99.blend'
prior=load(Path(bpy.data.filepath).with_suffix('.json'))
assert prior['reopened'] and summary()==prior['counts']
for ob in list(bpy.context.scene.objects):
    if ob.name.startswith('Review '):
        m=ob.data;bpy.data.objects.remove(ob,do_unlink=True)
        if not m.users:bpy.data.meshes.remove(m)
for col in list(bpy.data.collections):
    if col.name.startswith('Linked   /   Visibility unresolved') and not col.objects:bpy.data.collections.remove(col)
for mat in bpy.data.materials:
    if not mat.use_nodes:continue
    for node in mat.node_tree.nodes:
        if node.type=='TEX_IMAGE' and node.image:
            p=Path(bpy.path.abspath(node.image.filepath)).resolve()
            if p.is_relative_to(ROOT):mats[p.relative_to(ROOT).as_posix()]=mat
raw=(E/'materials/core.xpp').read_bytes();meta=load(R/'materials/core.json')['package']
assert hashlib.sha256(raw).hexdigest()==meta['sha256']
d=memoryview(raw)[meta['data_offset']:]
classes=gz('review_class.json.gz');codes=gz('visibility_codes.json.gz')
groups={};counts=Counter();accepted=defaultdict(set)
for sha,cmd,t,sig,c,j,err,lin in load(D/'two_stage.json'):
    assert err<.05 and lin<.0001
    accepted[c].add(j)
def group(k):
    if k not in groups:
        show=k in ('Drawn','Corroborated','Gurney','Fixture')
        groups[k]=collection(('Evidence' if show else 'Review')+'   /   '+k,hide=not show)
    return groups[k]
stats['base_textured_faces']=prior['verified']['textured_faces']-prior['stats']['Review_textured_faces']
byclass=Counter()
for num,c in enumerate(sorted(classes)):
    w=gz('linked/'+c+'.json.gz');items=defaultdict(list)
    ctr=bpy.data.objects['Sector '+c].location.copy()
    for idx,cls in classes[c].items():
        i=int(idx);o,path,q,h,ix,mode,t=w['instances'][i];s=w['sections'][str(o)]
        if i in accepted[c]:cls='Drawn'
        items[cls].append((i,o,s,t,s['png'],True))
    for cls,rows in items.items():
        ob=batch(cls+' '+c,group(cls),ctr,d,rows)
        if not ob:continue
        ob['manifest']='reports/empire/scene/unified/linked/'+c+'.json.gz'
        ob['sector']=c;ob['evidence_group']=cls
        m=ob.data;ids=np.empty(len(m.polygons),'i4')
        m.attributes['manifest_instance'].data.foreach_get('value',ids)
        fields=np.array(codes[c],dtype='i4')
        for j,label in enumerate(['camera_mask','link_word0','section_high3','selector_byte','link_byte8']):
            m.attributes.new(label,'INT','FACE').data.foreach_set('value',fields[ids,j].copy())
        counts[cls]+=len(m.polygons);byclass[cls]+=len(rows)
    if num%25==0:print(c,num,flush=True)
assert sum(counts.values())==prior['stats']['Review_faces']
extra=load(D/'secondary_models.json')
selected={x[3] for x in extra['rows'] if x[2] in ('Gurney','Fixture')}
selected.update(x['link'] for x in load(D/'gurney_pose.json')['rows'])
for label in ('Gurney','Fixture'):
    rows=[]
    for j in sorted(selected):
        tag,path,q,h,o,t=extra['items'][j]
        if tag!=label:continue
        s=extra['sections'][str(o)]
        assert s['png']
        rows.append((j,o,s,t,s['png'],True))
    assert len(rows)==(101 if label=='Gurney' else 1)
    ob=batch(label+' C18',group(label),bpy.data.objects['Sector C18'].location.copy(),d,rows)
    ob['manifest']='reports/empire/scene/unified/secondary_models.json'
    ob['pose_source']='one calibrated capture' if label=='Gurney' else 'native nested station proxy'
    counts[label]=len(ob.data.polygons);byclass[label]=len(rows)
sc=bpy.context.scene
sc.name='Empire City | Capture evidence'
sc['coverage']='Seven captures. Review groups hidden by default. camera_mask tests conservative boxes, not runtime visibility. See research/EC_REPORT.md.'
audit=dict(counts=summary(),stats=dict(stats),reopened=False,faces_by_group=counts,instances_by_group=byclass)
print(audit['counts'],counts,flush=True)
bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True)
target.with_suffix('.json').write_text(json.dumps(audit,indent=2))
