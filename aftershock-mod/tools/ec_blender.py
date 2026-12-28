"""Blender 4.5 background builder for the native proxy, static sectors and collision."""
import argparse, gzip, hashlib, json, sys
from pathlib import Path
from collections import Counter, defaultdict
import bpy
import numpy as np
from mathutils import Vector

ROOT=Path(__file__).resolve().parents[1]
R=ROOT/'reports/empire'
E=ROOT/'exports/empire'
OUT=E/'scene'
def load(p):return json.loads(p.read_bytes())

def collection(name,parent=None,hide=False):
    col=bpy.data.collections.new(name)
    (parent or bpy.context.scene.collection).children.link(col)
    col.hide_render=col.hide_viewport=hide
    return col

def obj(name,m,col,loc):
    ob=bpy.data.objects.new(name,m)
    col.objects.link(ob)
    ob.location=loc
    return ob

def material(png,tag):
    if png in mats:return mats[png]
    mat=bpy.data.materials.new(tag)
    mat.diffuse_color=(.48,.55,.62,1)
    if png:
        im=bpy.data.images.load(str(ROOT/png),check_existing=True)
        if not im.packed_file:im.pack()
        mat.use_nodes=True
        tree=mat.node_tree
        tex=tree.nodes.new('ShaderNodeTexImage')
        tex.image=im
        tex.location=(-480,310)
        tree.nodes.active=tex
        bs=tree.nodes.get('Principled BSDF')
        bs.inputs['Roughness'].default_value=.85
        tree.links.new(tex.outputs['Color'],bs.inputs['Base Color'])
    mats[png]=mat
    return mat

def mesh(name,xyz,faces,uv=None):
    m=bpy.data.meshes.new(name)
    m.vertices.add(len(xyz))
    m.vertices.foreach_set('co',np.ascontiguousarray(xyz,'f4').ravel())
    m.loops.add(faces.size)
    m.loops.foreach_set('vertex_index',np.ascontiguousarray(faces,'i4').ravel())
    m.polygons.add(len(faces))
    m.polygons.foreach_set('loop_start',np.arange(0,faces.size,3,dtype='i4'))
    if uv is not None:
        uv=uv.copy()
        uv[:,1]=1-uv[:,1]
        m.uv_layers.new(name='Native UV').data.foreach_set('uv',np.ascontiguousarray(uv[faces],'f4').ravel())
    m.update(calc_edges=True)
    if m.validate(verbose=False): stats['validated_mesh_repairs']+=1
    return m

def proxy(variant):
    report=load(R/'catalog/proxy.json')
    banks=load(R/'materials/imposters.json')['cells']
    raw=(ROOT/'staging/EMPIRE/original/EMPIRE.xpp').read_bytes()
    assert hashlib.sha256(raw).hexdigest()==report['sha256']
    d=memoryview(raw)[report['payload_file_offset']:]
    cols=[collection('01   Distant city   /   '+variant),collection('02   Additional translated copies',hide=True)]
    groups={}
    for a in report['instances']:
        c=a['texture_cell'];j=a['matrix'];s=report['sections'][a['section']]
        key=(c,bool(j))
        if key not in groups:groups[key]=collection(c+('   repeated' if j else '   proxy'),cols[int(bool(j))])
        vb=s['position_offset'];n=s['vertex_count']
        xyz=np.ndarray((n,3),'>f4',d,vb,(16,4)).astype(float)
        uv=np.ndarray((n,2),'>f2',d,vb+12,(16,2)).astype(float)
        f=np.frombuffer(d,'>u2',s['triangle_count']*3,s['index_offset']).reshape(-1,3)
        bank=banks[c]
        if bank['oid']!=s['texture_oid']:raise ValueError(c)
        mat=material(bank['variants'][variant]['png'],c+'   '+variant)
        transform=np.array(report['matrices'][j])
        m=mesh(a['name'],xyz@transform[:,:3].T,f,uv)
        m.materials.append(mat)
        ob=obj(a['name'],m,groups[key],transform[:,:3]@s['center']+transform[:,3])
        ob['section_offset']=s['offset'];ob['matrix_index']=j
        stats['copies' if j else 'base']+=1

def geometry(d,s):
    n=s['vertices']
    v=np.ndarray((n,3),'>f4',d,s['position'],(s['stride'],4)).astype(float)
    f=np.frombuffer(d,'>u2',3*s['triangles'],s['indices']).reshape(-1,3).astype('i4')
    if s['repeated_index_triangles']:f=f[(f[:,0]!=f[:,1])&(f[:,0]!=f[:,2])&(f[:,1]!=f[:,2])]
    return v,f

def sector(c,full):
    a=json.loads(gzip.decompress((R/f'scene/cells/{c}.json.gz').read_bytes()))
    ctr=a['center']
    if ctr is None:raise ValueError('Cell has no regular center')
    raw=(ROOT/sources[c]['file']).read_bytes()
    assert hashlib.sha256(raw).hexdigest()==a['sha256']==sources[c]['sha256']
    d=memoryview(raw)[a['payload']:]
    cache={};vs=[];fs=[];start=0;ids=[]
    if not full:
        root=collection(c+'   /   Native sector')
        cols={key:collection(c+'   /   '+key,root,key in ('alternate','imposter','collision')) for key in ('merged','placed','alternate','imposter','collision')}
        bindings=load(R/f'materials/{c}.json')
        assert a['sha256']==bindings['package']['sha256']
    for i,(off,path,q,h,ix,mode,t) in enumerate(a['instances']):
        if full and mode!='static':continue
        s=a['sections'][str(off)]
        mm=np.reshape(t,(3,4))
        if off not in cache:cache[off]=geometry(d,s)
        v,f=cache[off]
        if not len(f):continue
        xyz=v@mm[:,:3].T+mm[:,3]
        faces=f[:,::-1] if np.linalg.det(mm[:,:3])<0 else f
        if full:
            vs.append(xyz);fs.append(faces+start);start+=len(v)
            ids.append(np.full(len(f),i,dtype='i4'))
            continue
        bind=bindings['sections'].get(str(off))
        png=None;uv=None
        if bind and bind['uv_valid'] and bind['position_stride']==s['stride'] and bind['png']:
            uv=np.ndarray((len(v),2),'>f2',d,s['uv'],(s['uv_stride'],2)).astype(float)
            if not np.isfinite(uv).all():raise ValueError('UVs')
            png=bind['png'];stats['textured_instances']+=1
        key=('merged' if path==[-1] else 'placed') if mode=='static' else mode
        name=f'{c}  {i:04}  '+s['name']
        # Bake the linear part to retain shear and non-uniform scales.
        m=mesh(name,xyz-mm[:,3],faces,uv)
        m.materials.append(material(png,str(bind['texture_oid']) if png else 'Unresolved'))
        ob=obj(name,m,cols[key],np.array(ctr)+mm[:,3])
        ob['section_offset']=off;ob['proxy_path']=str(path);ob['component']=q;ob['link']=h;ob['matrix_index']=ix
        ob['shader']=s['shader']
        stats[key]+=1
    if full:
        if not vs:raise ValueError('Empty regular cell '+c)
        m=mesh(c,np.concatenate(vs),np.concatenate(fs))
        if len(m.polygons)==sum(map(len,ids)):
            m.attributes.new('manifest_instance','INT','FACE').data.foreach_set('value',np.concatenate(ids))
        obj(c,m,districts[c[0]],ctr)
        stats['sectors']+=1
        return
    phys=load(E/f'collision/{c}.json')
    assert phys['source_sha256']==a['sha256']
    for row in phys['records']:
        if not row['faces']:continue
        name=f"{c}  hull {row['index']:03}  {row['name']}"
        m=bpy.data.meshes.new(name)
        m.from_pydata(row['vertices'],[],row['faces'])
        m.update()
        if m.validate():stats['collision_repairs']+=1
        if len(m.polygons)==len(row['surfaces']):
            m.attributes.new('surface','INT','FACE').data.foreach_set('value',np.array(row['surfaces'],'i4'))
        ob=obj(name,m,cols['collision'],ctr)
        ob.display_type='WIRE';ob.color=(1,.32,.03,1);ob.show_in_front=True
        ob['record_offset']=row['offset'];stats['collision']+=1

def summary():
    objects=[o for o in bpy.context.scene.objects if o.type=='MESH']
    return dict(objects=len(objects),faces=sum(len(o.data.polygons) for o in objects),
        vertices=sum(len(o.data.vertices) for o in objects),packed_images=sum(bool(i.packed_file) for i in bpy.data.images),
        textured_meshes=sum(bool(o.data.uv_layers) for o in objects))

def main():
    global sources,districts
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('mode',choices=['proxy','city','focus'])
    ap.add_argument('--cells',nargs='+',default=['A32','C18','C14','C15','A16'])
    ap.add_argument('--variant',default='Noon,on')
    a=ap.parse_args(sys.argv[sys.argv.index('--')+1:])
    sources=load(R/'scene/sources.json')
    grid=load(R/'catalog/grid.json')['cells']
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc=bpy.context.scene
    sc.unit_settings.system='NONE'
    OUT.mkdir(parents=True,exist_ok=True)
    if a.mode=='proxy':
        proxy(a.variant)
        name='Empire_Distant_'+a.variant.replace(',','_')
    elif a.mode=='city':
        districts={c:collection(c+'   /   static sections') for c in 'ABC'}
        for c in sorted(sources):
            if grid[c]['regular']:sector(c,True)
        name='Empire_Static_99'
    else:
        for c in a.cells:sector(c,False)
        name='Empire_Detail_'+'_'.join(a.cells)
    sc.name=name
    center=Vector(grid[a.cells[0]]['center'] if a.mode=='focus' else (-60000,32000,0))
    distance=13000 if a.mode=='focus' else 176000
    sc['description']='Native XYZ. Research reconstruction. See research/EC_REPORT.md for omissions.'
    for area in bpy.context.screen.areas:
        if area.type!='VIEW_3D':continue
        v=area.spaces.active
        v.clip_start=5;v.clip_end=1500000
        v.overlay.show_overlays=False
        v.shading.type='SOLID';v.shading.color_type='TEXTURE' if a.mode!='city' else 'SINGLE'
        v.shading.show_cavity=True;v.shading.cavity_type='SCREEN'
        reg=v.region_3d
        reg.view_rotation=Vector((-.32,.65,-1)).to_track_quat('-Z','Y')
        reg.view_location=center;reg.view_distance=distance;reg.view_perspective='ORTHO'
    file=OUT/(name+'.blend')
    before=summary()
    bpy.context.preferences.filepaths.save_version=1
    bpy.ops.wm.save_as_mainfile(filepath=str(file),compress=True)
    if a.mode!='city':
        bpy.ops.wm.open_mainfile(filepath=str(file),load_ui=False)
        assert before==summary()
    audit=dict(file=file.name,stats=stats,counts=before,reopened=a.mode!='city',bytes=file.stat().st_size)
    (OUT/(name+'.json')).write_text(json.dumps(audit,indent=2))
    print(audit,flush=True)

mats={};stats=Counter()
if __name__=='__main__':main()
