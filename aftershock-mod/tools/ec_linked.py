"""Use the native ILNK external hashes to resolve local descriptor +52 stream groups."""
from ec_shared import *
import ec_scene as scene
from ec_materials import Package
D=DEST/'linked'
def directory(p):
    for ch in p.pkg.chunks:
        if ch.type_tag!=0x2040000 or bytes(p.d[ch.offset:ch.offset+4])!=b'ILNK':continue
        start=ch.offset+16+u32(p.d,ch.offset+4)
        if start==ch.offset+ch.size:continue
        n,k=struct.unpack_from('>II',p.d,start)
        base=start+8
        end=base+32*n+20*k
        if end>ch.offset+ch.size or bytes(p.d[end:end+4]) not in (b'SPLP',b'END '):continue
        hashes=[bytes(p.d[base+i*16:base+i*16+16]) for i in range(n+k)]
        assert len(set(hashes[:n]))==n
        bank={h:struct.unpack_from('>4I',p.d,base+(n+k+i)*16) for i,h in enumerate(hashes[:n])}
        refs={u32(p.d,base+(2*n+k)*16+i*4)-52:h for i,h in enumerate(hashes[n:])}
        assert len(refs)==k
        return bank,refs
    raise ValueError(p.cell)

class Resolver:
    def __init__(self,core):
        self.core=core
        self.bank,refs=directory(core)
        assert len(self.bank)==1843 and not refs
        self.hi=max(ch.offset+ch.size for ch in core.pkg.chunks if ch.type_tag in (0x9100000,0xd800000))
        self.lo=next(ch.offset for ch in core.pkg.chunks if ch.type_tag==0xb800000)
        self.buf=bytearray(core.d[:self.hi])+bytearray(144)
        self.original=scene.section
    def decode(self,p,a):
        d=p.d;local,refs=directory(p)
        g,=[ch for ch in p.pkg.chunks if ch.type_tag==0xb800000]
        result={};issues=Counter()
        for off,h in refs.items():
            if a['unavailable'].get(str(off))!='no_local_buffers':
                issues['outside_tables']+=1;continue
            if h not in self.bank:
                issues['no_hash']+=1;continue
            pos,att,pad,ix=self.bank[h]
            assert pad==0xffffffff and u32(d,off+52)==u32(d,off+76)==0
            mat=u32(d,off+8)
            assert g.offset<=mat<=g.offset+g.size-48
            # Scratch copies of the descriptor and material header for the existing validator.
            b=self.buf;o=self.hi
            b[o:o+96]=d[off:off+96];b[o+96:o+144]=d[mat:mat+48]
            struct.pack_into('>I',b,o+8,o+96)
            struct.pack_into('>4I',b,o+52,pos,pos,0 if att==0xffffffff else att,att)
            struct.pack_into('>II',b,o+76,ix,ix)
            s=self.original(b,o,self.lo,len(b))
            if not isinstance(s,dict):
                issues[s]+=1;continue
            assert pos+s['stride']*s['vertices']<=o and ix+6*s['triangles']<=o
            assert s['uv']+(s['vertices']-1)*s['uv_stride']+4<=o
            uv=np.ndarray((s['vertices'],2),'>f2',self.core.d,s['uv'],(s['uv_stride'],2))
            if not np.isfinite(uv).all() or np.abs(uv).max()>=1024:
                issues['uv']+=1;continue
            m=M.material(d,mat,NAMES,g.offset,g.offset+g.size)
            oid=(M.primary(m) or {}).get('texture_oid')
            banks=[src for src in [p,self.core] if oid in src.recs]
            png=banks[0].png(oid) if len(banks)==1 else None
            s.update(material=mat,material_oid=m['material_oid'],hash=h.hex(),texture=oid,png=png)
            result[off]=s
        assert all(int(o) in refs for o,v in a['unavailable'].items() if v=='no_local_buffers')
        def overlay(buf,off,lo,hi):
            if off in result:return result[off]
            return self.original(buf,off,lo,hi)
        current=scene.layout
        try:
            scene.layout=M.layout
            scene.section=overlay
            decoded=scene.decode(p.cell,p.raw,dict(center=a['center'],regular=True))
        finally:scene.section=self.original;scene.layout=current
        assert [x for x in decoded['instances'] if x[0] not in result]==a['instances']
        rows=[x for x in decoded['instances'] if x[0] in result]
        return dict(cell=p.cell,sha256=p.info['sha256'],core=M.CORE_SHA,refs=len(refs),sections=result,issues=issues,instances=rows)
def main():
    D.mkdir(exist_ok=True)
    src=json.loads((OUT/'sources.json').read_bytes())
    cp=M.EXP/'core.xpp'
    assert cp.exists()
    M.source=lambda c:cp if c=='core' else ROOT/src[c]['file']
    resolver=Resolver(Package('core',NAMES))
    original=scene.layout
    scene.layout=lambda shader,split:(16,16,'p',12) if split and shader=='deferred_normal_specular_cutout_hsv_shift' else original(shader,split)
    for f in sorted(DEST.glob('[ABC]*.json')):
        if f.stem not in src:continue
        c=f.stem;target=D/(c+'.json.gz')
        if target.exists() and target.stat().st_mtime>Path(__file__).stat().st_mtime:continue
        a=read(c);p=Package(c,NAMES)
        assert a['sha256']==p.info['sha256']
        out=resolver.decode(p,a)
        target.write_bytes(gzip.compress(json.dumps(out).encode(),1))
        if c in ('A32','C18','A1'):print(c,len(out['sections']),out['issues'],len(out['instances']),flush=True)
if __name__=='__main__':
    from pathlib import Path
    main()



