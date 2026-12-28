"""Supplement cached manifests without modifying the original decoder."""
from ec_scene import *
from ec_bind_city import DEST
from ec_validate import differences, affine
import ec_materials as M

def key(d,o):
    return bytes(d[o:o+6])+bytes(d[o+16:o+40])+bytes(d[o+84:o+88])

def core_index(p):
    d=p.d
    g,=[x for x in p.pkg.chunks if x.type_tag==0xb800000]
    hi=max(x.offset+x.size for x in p.pkg.chunks if x.type_tag in (0xd800000,0x9100000))
    w=np.ndarray(((g.offset-96)//16+1,24),'>u4',d,0,(16,4))
    hits=np.where((w[:,13]>0)&(w[:,13]==w[:,14])&(w[:,19]==w[:,20])&(w[:,19]>0)&(w[:,18]==0xffffffff))[0]
    index=defaultdict(dict)
    for j in hits:
        o=int(j)*16
        s=section(d,o,g.offset,hi)
        if not isinstance(s,dict) or not g.offset<=s['material']<=g.offset+g.size-48:continue
        mat=M.material(d,s['material'],NAMES,g.offset,g.offset+g.size)
        oid=(M.primary(mat) or {}).get('texture_oid')
        uv=np.ndarray((s['vertices'],2),'>f2',d,s['uv'],(s['uv_stride'],2))
        if not np.isfinite(uv).all() or np.abs(uv).max()>=1024:continue
        s.update(offset=o,texture=oid)
        index[key(d,o)].setdefault((s['position'],s['indices'],s['uv'],s['stride'],s['uv_stride']),s)
    return index

def comp(d,b,j):
    m=IDENTITY.copy();seen=set()
    while j!=NULL:
        assert j not in seen and j<u32(d,b+36)
        seen.add(j)
        q=u32(d,u32(d,u32(d,b+32)+4*j))
        m=component_matrix(d,q)@m
        j=u32(d,q+36)>>16
    return m

def link(d,node,h):
    ix,idx=struct.unpack_from('>HH',d,node['links']+10*h+2)
    m=IDENTITY.copy()
    m[:3]=np.frombuffer(d,'>f4',12,node['matrices']+48*ix).reshape(3,4)
    return node['sections']+96*(idx&8191),m

def resolve(c,a,d,index):
    matches={};reasons=Counter()
    for k,reason in a['unavailable'].items():
        if reason!='no_local_buffers':continue
        o=int(k);opts=index.get(key(d,o),{})
        if len(opts)!=1:
            reasons['ambiguous' if opts else 'absent']+=1;continue
        s=next(iter(opts.values()))
        m=u32(d,o+8)
        if not 0<m<len(d)-20 or u32(d,m) not in (0x15f,0x161) or NAMES[u32(d,m+16)]!=s['shader']:
            reasons['shader_mismatch']+=1;continue
        matches[o]=s
    out=[]
    for q,n in a['nodes'].items():
        if not any(n['sections']+96*j in matches for j in range(n['section_count'])):continue
        poses={}
        for i in a['instances']:
            if i[2]!=int(q) or i[5]!='static' or tuple(i[1]) in poses:continue
            _,m=link(d,n,i[3])
            if abs(np.linalg.det(m[:3,:3]))>1e-8:poses[tuple(i[1])]=affine(i)@np.linalg.inv(m)
        if NAMES[n['resource']].lower()==c.lower()+'.merged_geom':
            base=comp(d,n['wrapper'],n['slot'])
            if poses:assert np.allclose(poses[(-1,)],base)
            poses[(-1,)]=base
        for h in range(n['link_count']):
            o,m=link(d,n,h)
            if o not in matches:continue
            for path,pose in poses.items():
                out.append([o,matches[o]['offset'],path,int(q),h,(pose@m)[:3].ravel().tolist()])
    return out,dict(reasons,matched=len(matches))

def draws(p,a,d,index):
    n=a['nodes']['1439008'];b=n['wrapper']
    root=proxy_matrix(struct.unpack_from('>12f',d,a['root_start']+76*567+20))
    lights=[]
    q=26501472
    assert u32(p.d,26501376+28)==11411
    for j in range(510,514):
        o=u32(d,b+40)+76*j
        assert u32(d,o+4)==11411
        pose=root@comp(d,b,u32(d,o+68)>>16)@proxy_matrix(struct.unpack_from('>12f',d,o+20))@comp(p.d,26501376,0)
        for h in range(3):
            off,m=link(p.d,dict(links=u32(p.d,q+144),matrices=u32(p.d,q+152),sections=u32(p.d,q+168)),h)
            lights.append([off,off,[567,j],q,h,(pose@m)[:3].ravel().tolist()])
    s=read('A16')['sections']['2315472']
    raw=checked('A16')[read('A16')['payload']:]
    t=next(iter(index[key(raw,2315472)].values()))
    assert t['offset']==26502944
    for k,size in [('position',s['vertices']*12),('indices',s['triangles']*6)]:
        assert raw[s[k]:s[k]+size]==p.d[t[k]:t[k]+size]
    q=1872896
    end=u32(d,q+200)+u32(d,q+204)
    pivot=np.array(struct.unpack_from('>3f',d,end-12))
    assert np.allclose(pivot,struct.unpack_from('>3f',d,u32(d,q+216)+u32(d,q+220)-12))
    assert np.allclose(-pivot,struct.unpack_from('>3f',d,u32(d,end-16)+224))
    fix=IDENTITY.copy();fix[:3,3]=-pivot
    signs={i[0]:affine(i)@fix for i in a['instances'] if i[2]==q and i[1]==[568,37]}
    assert len(signs)==25
    rows=[];old=0
    for frame in json.loads((OUT/'draw_validation.json').read_bytes())['frames']:
        old+=frame['accepted']
        for r in frame['draws']:
            if r['fits']:continue
            b=r['best'][0];off=b['section']
            opts=[('sign',signs[off])] if off in signs else [(str(i[2]),affine(i)) for i in lights if i[1]==t['offset']]
            hits=[(name,*differences(np.array(r['observed_in_C18']),m)) for name,m in opts]
            hit,=[x for x in hits if x[1]<.05 and x[2]<.0001]
            rows.append([frame['sha256'],r['command'],*hit])
    assert old==1316 and len(rows)==28
    return lights,dict(previous=old,pivot=pivot.tolist(),resolved=rows)

def main():
    assert (M.EXP/'core.xpp').exists()
    p=M.Package('core',NAMES);index=core_index(p)
    bank={s['offset']:s for group in index.values() for s in group.values()}
    result=dict(cells={},stats={},bank={},core_payload=p.pkg.data_offset,sha256=M.CORE_SHA)
    for file in sorted(DEST.glob('[ABC]*.json')):
        c=file.stem;a=read(c);d=checked(c)[a['payload']:]
        extra,stats=resolve(c,a,d,index)
        if c=='C18':
            lights,result['draws']=draws(p,a,d,index)
            extra.extend(lights)
        for row in extra:
            off=row[1]
            if off in result['bank']:continue
            s=bank[off];oid=s['texture']
            s['png']=p.png(oid) if oid in p.recs else None
            result['bank'][off]=s
        result['cells'][c]=extra;result['stats'][c]=stats
    (DEST/'shared.json.gz').write_bytes(gzip.compress(json.dumps(result).encode(),1))
    print(len(bank),len(result['bank']),sum(map(len,result['cells'].values())))
if __name__=='__main__':main()
