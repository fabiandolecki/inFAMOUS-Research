"""Annotate the existing Review batches and add only corroborated native instances."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from ec_unified import *
target=OUT/'Empire_Selectors_99.blend'
assert not target.exists() and Path(bpy.data.filepath).name=='Empire_Runtime_99.blend'
old=load(OUT/'Empire_Runtime_99.json')
assert old['reopened'] and summary()==old['counts']
stats['base_textured_faces']=old['verified']['textured_faces']
for mat in bpy.data.materials:
    if not mat.use_nodes:continue
    for node in mat.node_tree.nodes:
        if node.type=='TEX_IMAGE' and node.image:
            p=Path(bpy.path.abspath(node.image.filepath)).resolve()
            if p.is_relative_to(ROOT):mats[p.relative_to(ROOT).as_posix()]=mat
inputs=load(D/'gate_selection.json')
core=(E/'materials/core.xpp').read_bytes()
meta=load(R/'materials/core.json')['package']
assert hashlib.sha256(core).hexdigest()==meta['sha256']
d=memoryview(core)[meta['data_offset']:]
gates=json.loads(gzip.decompress((D/'gate_bytes.json.gz').read_bytes()))
batches=defaultdict(list);totals=Counter()
for ob in bpy.context.scene.objects:
    if ob.get('evidence_group'):batches[ob['sector']].append(ob)
for c,objects in batches.items():
    field=np.array(gates[c],dtype='i4')
    word,u,v,cap,seed=field.T
    kind=np.where(word&32768,3,np.where(word&0x7800,2,np.where((u==0)&(v==0)&(cap==255),0,1))).astype('i4')
    packed=(u<<24)|(v<<16)|(cap<<8)|seed
    for ob in objects:
        m=ob.data;ids=np.empty(len(m.polygons),'i4')
        m.attributes['manifest_instance'].data.foreach_get('value',ids)
        m.attributes.new('gate_class','INT','FACE').data.foreach_set('value',kind[ids])
        m.attributes.new('gate_bytes','INT','FACE').data.foreach_set('value',packed[ids])
        if ob.users_collection[0].hide_viewport:
            for i,n in enumerate(np.bincount(kind[ids])):totals[str(i)]+=int(n)
groups=defaultdict(list)
for j,row in enumerate(inputs['rows']):
    s=row['section'];assert s['png']
    groups[row['reason'],row['cell']].append((j,j,s,row['matrix'],s['png'],True))
cols={k:collection('Native   /   '+label) for k,label in [('Capture','Additional draw matches'),('Surface','Additional surface evidence')]}
for (reason,c),rows in groups.items():
    ob=batch('Native'+reason+' '+c,cols[reason],inputs['origin'],d,rows)
    ob['manifest']='reports/empire/scene/unified/gate_selection.json'
    ob['sector']=c;ob['native_addition']=reason
sc=bpy.context.scene;sc.name='Empire City | Native selectors'
sc['coverage']='Gate classification is not final visibility. See the Native selectors text and research/EC_REPORT.md.'
note=bpy.data.texts.new('Native selectors')
note.write('Linked Review and Drawn batches retain manifest_instance. On these batches gate_class 0 passes this gate for every input, 1 uses a threshold, 2 also uses a state mask, 3 is forced off. gate_bytes packs link bytes +6 to +9 in big-endian order. Interpret as unsigned. See tools/ec_gate.py for the branch conditions. Hidden collections preserve the previous review state. New Native meshes index gate_selection.json by manifest_instance.')
audit=dict(counts=summary(),stats=dict(stats),hidden_gate_faces=totals,reopened=False)
print(audit,flush=True)
bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True)
target.with_suffix('.json').write_text(json.dumps(audit,indent=2))
