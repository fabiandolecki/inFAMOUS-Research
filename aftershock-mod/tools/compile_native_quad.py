"""Explicit same-allocation GLB adapter. Does not create native object instances."""
import hashlib
import json
import struct
from world_census import ROOT
from infamous_xpp_textures.compile import compile_glb
from infamous_xpp_textures.mesh import find_mesh_sections
from infamous_xpp_textures.xpp import parse_xpp

def main():
    folder=ROOT/'staging/v0.2.0/custom-quad'; raw=(folder/'custom_quad.glb').read_bytes()
    json_length=struct.unpack_from('<I',raw,12)[0]; doc=json.loads(raw[20:20+json_length]); tail=raw[20+json_length:]
    primitives=[p for m in doc['meshes'] for p in m['primitives']]; assert len(primitives)==1
    primitive=primitives[0]; primitive['extras']={'if1RecordOffset':0x234f20}; primitive['attributes'].pop('TEXCOORD_0',None)
    js=json.dumps(doc,separators=(',',':')).encode(); js+=b' '*((-len(js))%4)
    adapted=struct.pack('<4sII',b'glTF',2,20+len(js)+len(tail))+struct.pack('<II',len(js),0x4e4f534a)+js+tail
    (folder/'custom_quad_adapted.glb').write_bytes(adapted)
    source=(ROOT/'staging/A16/original/A16.xpp').read_bytes(); result,metadata=compile_glb(source,adapted)
    parsed=parse_xpp(source,len(source)); target=next(s for s in find_mesh_sections(source,parsed) if s.record_offset==0x234f20)
    allowed=set(range(parsed.data_offset+target.record_offset+16,parsed.data_offset+target.record_offset+40))
    for index in range(target.vertex_count):
        address=parsed.data_offset+target.position_offset+index*(12 if target.split_streams else 26); allowed.update(range(address,address+12))
    allowed.update(range(parsed.data_offset+target.index_offset,parsed.data_offset+target.index_offset+12))
    changed={i for i,(a,b) in enumerate(zip(source,result,strict=True)) if a!=b}; assert changed and changed<=allowed
    after=parse_xpp(result,len(result)); assert parsed.chunks==after.chunks and parsed.fixups==after.fixups
    assert len(find_mesh_sections(source,parsed))==len(find_mesh_sections(result,after))
    (folder/'A16.xpp').write_bytes(result)
    report={'status':'offline-conversion-pass','original_mesh_created_in_blender':True,'restriction':'4 vertices / 2 triangles in existing native facade allocation','changed_bytes':len(changed),'byte_range_audit':True,'package_size_preserved':len(source)==len(result),'native_object_count_increased':False,'collision_modified':False,'runtime_verified':False,'candidate_sha256':hashlib.sha256(result).hexdigest(),'compiler':metadata}
    (folder/'conversion-audit.json').write_text(json.dumps(report,indent=2)+'\n'); print(json.dumps(report,indent=2))

if __name__=='__main__': main()
