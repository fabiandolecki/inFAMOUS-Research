"""Resolve only verified static sections, reusing existing PNGs and manifests."""
import json
import numpy as np
import ec_materials as M
from ec_scene import OUT, ROOT, NAMES, read
DEST=OUT/'unified'
def main():
    DEST.mkdir(exist_ok=True)
    sources=json.loads((OUT/'sources.json').read_bytes())
    core_path=M.EXP/'core.xpp'
    assert core_path.is_file()
    M.source=lambda c: core_path if c=='core' else ROOT/sources[c]['file']
    core=M.Package('core',NAMES)
    for c in sorted(sources):
        a=read(c)
        if a['center'] is None:continue
        target=DEST/(c+'.json')
        if target.exists():continue
        p=M.Package(c,NAMES)
        assert p.info['sha256']==a['sha256']==sources[c]['sha256']
        g,=[x for x in p.pkg.chunks if x.type_tag==M.mesh.GEOMETRY_HEAP_CHUNK]
        bindings={}
        for off in sorted({str(i[0]) for i in a['instances'] if i[5]=='static'}):
            s=a['sections'][off]
            mat=M.material(p.d,s['material'],NAMES,g.offset,g.offset+g.size)
            oid=(M.primary(mat) or {}).get('texture_oid')
            banks=[b for b in (p,core) if oid in b.recs]
            uv=np.ndarray((s['vertices'],2),'>f2',p.d,s['uv'],(s['uv_stride'],2))
            valid=bool(np.isfinite(uv).all() and np.abs(uv).max()<1024)
            png=banks[0].png(oid) if valid and len(banks)==1 else None
            bindings[off]=dict(oid=oid,png=png,valid=valid,material=mat['material_oid'])
        temp=target.with_suffix('.tmp')
        temp.write_text(json.dumps(dict(sha256=a['sha256'],sections=bindings)))
        temp.replace(target)
if __name__=='__main__':main()
