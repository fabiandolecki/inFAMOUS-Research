"""Reopen a generated scene with Blender in background mode, optionally render a review image."""
import bpy, sys, json
from pathlib import Path
from mathutils import Vector
file=Path(bpy.data.filepath)
audit=file.with_suffix('.json')
meta=json.loads(audit.read_text())
sc=bpy.context.scene
objects=[o for o in sc.objects if o.type=='MESH']
assert len(objects)==meta['counts']['objects']
assert sum(len(o.data.polygons) for o in objects)==meta['counts']['faces']
assert sum(len(o.data.vertices) for o in objects)==meta['counts']['vertices']
assert sum(bool(i.packed_file) for i in bpy.data.images)==meta['counts']['packed_images']
meta['reopened']=True
audit.write_text(json.dumps(meta,indent=2))
print('Verified',file.name,meta['counts'],flush=True)
if '--' in sys.argv:
    mode=sys.argv[sys.argv.index('--')+1]
    if mode=='A32':
        center=Vector((0,-12124,500));span=19500
    elif mode=='C18':
        center=Vector((0,48497,1000));span=20500
    else:
        center=Vector((-56000,35000,1400));span=221000
    rot=Vector((.18,-.45,.9)).to_track_quat('Z','Y')
    cam=bpy.data.cameras.new('Review')
    ob=bpy.data.objects.new('Review',cam)
    sc.collection.objects.link(ob)
    sc.camera=ob
    if mode=='Distant':
        pts=[rot.inverted()@(o.matrix_world@Vector(pt)) for o in objects if o['matrix_index']==0 for pt in o.bound_box]
        low=Vector(map(min,zip(*pts)))
        high=Vector(map(max,zip(*pts)))
        center=rot@((low+high)*.5)
        span=max(high.x-low.x,(high.y-low.y)*1.25)*1.075
    ob.location=center+rot@Vector((0,0,span))
    ob.rotation_euler=rot.to_euler()
    cam.type='ORTHO';cam.ortho_scale=span;cam.clip_end=span*4;cam.clip_start=5
    sc.render.resolution_x=1280;sc.render.resolution_y=1024;sc.render.resolution_percentage=100
    sc.render.engine='BLENDER_WORKBENCH'
    sc.display.shading.color_type='TEXTURE'
    sc.display.shading.light='FLAT' if mode=='Distant' else 'STUDIO'
    sc.display.shading.show_cavity=False
    sc.display.shading.cavity_type='SCREEN'
    sc.display.shading.show_specular_highlight=False
    sc.display.render_aa='5'
    sc.world=bpy.data.worlds.new('Background')
    sc.world.color=(.038,.068,.094)
    sc.view_settings.view_transform='Standard'
    sc.render.filepath=str(file.with_name(mode+'.png'))
    bpy.ops.render.render(write_still=True)

