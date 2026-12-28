"""Blender background build using cached sections plus separate inferred geometry."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from ec_blender import *
D=R/'scene/unified'
def clean(x,f):
    assert np.isfinite(x).all() and f.min()>=0 and f.max()<len(x)
    a,b,c=x[f].transpose(1,0,2)
    valid=np.any(np.cross(b-a,c-a)!=0,axis=1)
    stats['collapsed']+=int((~valid).sum())
    i=np.flatnonzero(valid)
    code=np.sort(f[i].astype('i8'),axis=1)@np.array([len(x)**2,len(x),1],'i8')
    first=np.unique(code,return_index=True)[1]
    stats['duplicate']+=len(i)-len(first)
    return i[np.sort(first)]

def batch(name,col,center,d,rows):
    vs=[];fs=[];uvs=[];attrs=[];slots={};start=0;cache={}
    for i,o,s,t,png,valid in rows:
        if o not in cache:
            v,f=geometry(d,s)
            uv=np.ndarray((len(v),2),'>f2',d,s['uv'],(s['uv_stride'],2)).astype('f4') if valid else np.zeros((len(v),2),'f4')
            assert np.isfinite(uv).all()
            cache[o]=v,f,uv
        v,f,uv=cache[o]
        if not len(f):continue
        m=np.reshape(t,(3,4))
        vs.append((v@m[:,:3].T+m[:,3]).astype('f4'))
        fs.append((f[:,::-1] if np.linalg.det(m[:,:3])<0 else f)+start)
        start+=len(v);uvs.append(uv)
        slot=slots.setdefault(png,len(slots))
        attrs.append(np.tile(np.array([i,slot],dtype='i4'),(len(f),1)))
        stats['repeated_indices']+=s['repeated_index_triangles']
        stats['textured' if png else 'untextured']+=1
    if not fs:return
    x=np.concatenate(vs);f=np.concatenate(fs);idx=clean(x,f)
    ids=np.concatenate(attrs)[idx]
    m=mesh(name,x,f[idx],np.concatenate(uvs))
    assert len(m.polygons)==len(idx) and not stats['validated_mesh_repairs']
    for path in slots:m.materials.append(material(path,Path(path).stem if path else 'Unresolved'))
    m.polygons.foreach_set('material_index',ids[:,1].copy())
    m.attributes.new('manifest_instance','INT','FACE').data.foreach_set('value',ids[:,0].copy())
    assert not m.validate_material_indices()
    stats[name.split()[0]+'_faces']+=len(idx)
    stats[name.split()[0]+'_textured_faces']+=int(np.isin(ids[:,1],[v for k,v in slots.items() if k]).sum())
    return obj(name,m,col,center)

def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc=bpy.context.scene
    data=json.loads(gzip.decompress((D/'shared.json.gz').read_bytes()))
    core=(E/'materials/core.xpp').read_bytes()
    assert hashlib.sha256(core).hexdigest()==data['sha256']
    cd=memoryview(core)[data['core_payload']:]
    sources=load(R/'scene/sources.json')
    districts={c:collection(c+'   /   Native sectors') for c in 'ABC'}
    extra=collection('Core   /   Inferred placements and states',hide=True)
    lamps=collection('Core   /   C18 wall lights')
    assert len(data['cells'])==99
    for num,(c,extras) in enumerate(data['cells'].items()):
        a=json.loads(gzip.decompress((R/f'scene/cells/{c}.json.gz').read_bytes()))
        bind=load(D/(c+'.json'))
        raw=(ROOT/sources[c]['file']).read_bytes()
        assert hashlib.sha256(raw).hexdigest()==a['sha256']==bind['sha256']
        d=memoryview(raw)[a['payload']:]
        rows=[]
        for i,(off,path,q,h,ix,mode,t) in enumerate(a['instances']):
            if mode!='static':continue
            s=a['sections'][str(off)];b=bind['sections'][str(off)]
            if c=='C18' and path==[568,37] and q==1872896:
                t=np.reshape(t,(3,4)).copy()
                t[:,3]-=t[:,:3]@data['draws']['pivot']
                stats['sign_links']+=1
            rows.append((i,off,s,t,b['png'],b['valid']))
        assert any(r[4] for r in rows)
        batch('Sector '+c,districts[c[0]],a['center'],d,rows)
        groups=defaultdict(list)
        for i,(_,off,path,q,h,t) in enumerate(extras):
            s=data['bank'][str(off)]
            groups['Lights' if c=='C18' and q==26501472 else 'Shared'].append((i,off,s,t,s['png'],True))
        for key,rows in groups.items():
            batch(key+' '+c,lamps if key=='Lights' else extra,a['center'],cd,rows)
        if num%10==0:print(num,c,len(mats),flush=True)
    bridges=load(D/'bridges.json')
    raw=(ROOT/'staging/EMPIRE/original/EMPIRE.xpp').read_bytes()
    assert hashlib.sha256(raw).hexdigest()==bridges['sha256']
    d=memoryview(raw)[bridges['payload']:]
    cols=[collection('Bridges   /   LOD6'),collection('Bridges   /   Broken variants',hide=True)]
    for i,s in enumerate(bridges['rows']):
        ob=batch('Bridge '+s['label'],cols[int('broken' in s['label'])],(0,0,0),d,[(i,s['offset'],s,s['matrix'],s.get('png'),True)])
        ob['section_offset']=s['offset']
    sc.name='Empire City | Unified'
    for area in bpy.context.screen.areas:
        if area.type!='VIEW_3D':continue
        v=area.spaces.active
        v.clip_start=5;v.clip_end=1500000;v.overlay.show_overlays=False
        v.shading.type='SOLID';v.shading.color_type='TEXTURE'
        reg=v.region_3d
        reg.view_rotation=Vector((-.32,.65,-1)).to_track_quat('-Z','Y')
        reg.view_location=Vector((-60000,32000,0));reg.view_distance=176000;reg.view_perspective='ORTHO'
    file=OUT/'Empire_Unified_99.blend'
    assert not file.exists()
    audit=dict(counts=summary(),stats=stats,reopened=False)
    print(audit,flush=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(file),compress=True)
    file.with_suffix('.json').write_text(json.dumps(audit,indent=2))
if __name__=='__main__':main()
