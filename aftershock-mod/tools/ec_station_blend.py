"""Add supported station instances to a fresh output, retaining source IDs."""
import sys,bmesh
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from ec_unified import *
file=OUT/'Empire_Unified_99_Stations.blend'
assert not file.exists() and Path(bpy.data.filepath).name=='Empire_Unified_99.blend'
st=load(D/'stations.json');support=load(D/'station_support.json')
baseline=load(OUT/'Empire_Unified_99.json')
assert summary()==baseline['counts'] and baseline['reopened']
core=(E/'materials/core.xpp').read_bytes()
assert hashlib.sha256(core).hexdigest()==st['sha256']
d=memoryview(core)[load(R/'materials/core.json')['package']['data_offset']:]
for mat in bpy.data.materials:
    if not mat.use_nodes:continue
    for node in mat.node_tree.nodes:
        if node.type=='TEX_IMAGE' and node.image:
            path=Path(bpy.path.abspath(node.image.filepath)).resolve()
            if path.is_relative_to(ROOT):mats[path.relative_to(ROOT).as_posix()]=mat
removed=0;skipped={}
for c,dups in st['duplicates'].items():
    if not dups:continue
    m=bpy.data.objects['Shared '+c].data
    bm=bmesh.new();bm.from_mesh(m)
    attr=bm.faces.layers.int['manifest_instance']
    drop={int(j) for j in dups}
    delete=[f for f in bm.faces if f[attr] in drop]
    assert {f[attr] for f in delete}==drop
    removed+=len(delete)
    bmesh.ops.delete(bm,geom=delete,context='FACES')
    bm.to_mesh(m);bm.free();m.update()
    assert not m.validate()
runtime=list(D.glob('station_runtime_*.json'))
assert len(runtime)==7
verified=set()
for f in runtime:
    hits={st['stations'][tag]['rows'][j][0] for x in load(f)['rows'] if len(x['fits'])==1 for tag,j,*_ in x['fits'] if tag in st['stations']}
    verified=hits if not verified else verified&hits
assert len(verified)==5
col=collection('Elevated railway   /   Station structures')
for tag,station in st['stations'].items():
    c=tag.split('_')[0];ctr=bpy.data.objects['Sector '+c].location.copy()
    rows=[];seen={};skipped[tag]={}
    for i,(q,h,k,t) in enumerate(station['rows']):
        evidence=support[tag+'_'+str(q)]
        assert q in verified or evidence['hits']>=10 and evidence['hits']>evidence['control']
        identity=(k,tuple(t))
        if identity in seen:
            skipped[tag][i]=seen[identity];continue
        seen[identity]=i
        s=st['bank'][str(k)]
        rows.append((i,k,s,t,s['png'],True))
    ob=batch('Station '+tag,col,ctr,d,rows)
    ob['resource_oid']=station['oid'];ob['root_index']=int(tag.split('_')[1])
    ob['manifest']='reports/empire/scene/unified/stations.json'
sc=bpy.context.scene
sc.name='Empire City | Elevated stations'
sc['coverage']='Native station components verified by proxy or capture. Shared variants remain hidden. See research/EC_REPORT.md.'
audit=dict(counts=summary(),stats=dict(stats),reopened=False,removed_shared_faces=removed,station_duplicates=skipped)
assert audit['counts']['faces']==baseline['counts']['faces']+stats['Station_faces']-removed
audit['stats']['previous_textured_faces']=baseline['verified']['textured_faces']
textured_removed=0
for c,dups in st['duplicates'].items():
    if not dups:continue
    m=bpy.data.objects['Shared '+c].data
    assert m.attributes['manifest_instance'].domain=='FACE'
for ob in sc.objects:
    if ob.name.startswith('Station '):continue
    m=ob.data;idx=np.empty(len(m.polygons),'i4')
    m.polygons.foreach_get('material_index',idx)
    textured_removed+=int(np.array([mat.use_nodes for mat in m.materials])[idx].sum())
audit['stats']['previous_textured_faces']=textured_removed
bpy.ops.wm.save_as_mainfile(filepath=str(file),compress=True)
file.with_suffix('.json').write_text(json.dumps(audit,indent=2))
print(audit['counts'],stats,removed)
