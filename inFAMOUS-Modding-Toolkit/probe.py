from pathlib import Path as P
import hashlib,json,sys
root=P('../aftershock-mod')
x=root/'vendor/infamous-xpp-textures'
tree=json.load(open('checks.json'))['results']['tree']
def match(p):
 b=p.read_bytes().replace(b"\r\n",b"\n")
 return hashlib.sha1(b'blob %d\0'%len(b)+b).hexdigest()==tree.get(p.relative_to(x).as_posix())
files=list((x/'src').rglob('*.py'))
print(len(files),[p.name for p in files if not match(p)])
a=root/'staging/A16/original/A16.xpp'
b=a.read_bytes()
assert hashlib.sha256(b).hexdigest()==json.loads(a.with_name('source.json').read_text())['package_sha256']
sys.path.insert(0,str(x/'src'))
from infamous_xpp_textures.mesh import parse_xpp,find_mesh_sections,iter_textures
p=parse_xpp(b,len(b))
print(len(find_mesh_sections(b,p)),len(list(iter_textures(b,p))))

import tempfile,struct
from infamous_xpp_textures.mesh import export_glb
with tempfile.TemporaryDirectory(dir='.') as tmp:
 out=P(tmp)/'test.glb'
 export_glb(b,out,record_offsets={find_mesh_sections(b,p)[0].record_offset},texture_path=None)
 raw=out.read_bytes()
 assert struct.unpack_from('<4sII',raw)==(b'glTF',2,len(raw))
 doc=json.loads(raw[20:20+struct.unpack_from('<I',raw,12)[0]])
 print('meshes',len(doc['meshes']),'images',len(doc.get('images',[])))
