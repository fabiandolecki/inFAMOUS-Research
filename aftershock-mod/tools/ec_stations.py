"""Trace station components through native root slots. Audit shared duplicates and material identities."""
import ec_scene
from ec_shared import *
from ec_cross import material_id

def station_data(p):
    d=p.d
    g,=[ch for ch in p.pkg.chunks if ch.type_tag==0xb800000]
    hi=max(ch.offset+ch.size for ch in p.pkg.chunks if ch.type_tag in (0xd800000,0x9100000))
    station={};bank={};excluded=Counter()
    parents={}
    for ch in p.pkg.chunks:
        b=ch.offset
        if ch.type_tag!=0x1100000 or u32(d,b+16)!=0x228:continue
        oid=u32(d,b+28)
        if oid in (46358,53944):parents[oid]=(b,ch.size)
        elif NAMES[oid] not in ('EL_Train_station','el_train_track_station_stairs','el_train_track_station_stairs_002'):continue
        station[oid]=[]
        for j in range(u32(d,b+36)):
            q=u32(d,u32(d,u32(d,b+32)+4*j))
            if u32(d,q) not in CLASSES:continue
            n=NAMES[u32(d,q+12)]
            if oid in parents:assert n in ('Station_north_bound','Station_south_bound')
            tab=table(d,q,b,b+ch.size)
            for h,row in enumerate(tab[6]):
                o=tab[4]+96*(int(row[2])&8191)
                if o not in bank:
                    s=section(d,o,g.offset,hi)
                    if not isinstance(s,dict):excluded[s]+=1;continue
                    m=M.material(d,s['material'],NAMES,g.offset,g.offset+g.size)
                    tex=(M.primary(m) or {}).get('texture_oid')
                    uv=np.ndarray((s['vertices'],2),'>f2',d,s['uv'],(s['uv_stride'],2))
                    assert np.isfinite(uv).all() and np.abs(uv).max()<1024
                    s.update(texture=tex,png=p.png(tex) if tex in p.recs else None)
                    bank[o]=s
                t=IDENTITY.copy();t[:3]=tab[7][int(row[1])]
                station[oid].append((q,h,o,comp(d,b,j)@t))
    for oid,(b,size) in parents.items():
        for idx,(_,_,child,parent,pose) in enumerate(proxy_rows(d,b,b+size)):
            if child not in station or child in parents:continue

            for q,h,o,m in station[child]:
                station[oid].append((q,[idx,h],o,comp(d,b,parent)@pose@m))
    return {k:station[k] for k in parents},bank,excluded

def main():
    assert (M.EXP/'core.xpp').is_file()
    p=M.Package('core',NAMES)
    original=ec_scene.layout
    try:
        ec_scene.layout=lambda shader,split: (16,16,'p',12) if split and shader=='deferred_normal_specular_cutout_hsv_shift' else original(shader,split)
        station,bank,excluded=station_data(p)
    finally:ec_scene.layout=original
    core=json.loads(gzip.decompress((DEST/'shared.json.gz').read_bytes()))
    result=dict(bank=bank,stations={},excluded=excluded,duplicates={},material={},sha256=p.info['sha256'])
    g,=[ch for ch in p.pkg.chunks if ch.type_tag==0xb800000]
    cm={int(o):material_id(p.d,s['material'],g) for o,s in core['bank'].items()}
    for c,rows in core['cells'].items():
        a=read(c);raw=checked(c);d=memoryview(raw)[a['payload']:]
        geo,=[ch for ch in parse_xpp(raw).chunks if ch.type_tag==0xb800000]
        for j in range(a['stats']['root_records']):
            o=a['root_start']+76*j;oid=u32(d,o+4)
            if oid not in station:continue
            assert u32(d,o+68)>>16==NULL and str(oid) in a['missing']
            root=proxy_matrix(struct.unpack_from('>12f',d,o+20))
            tag=f'{c}_{j}'
            result['stations'][tag]=dict(oid=oid,root=root.tolist(),rows=[[q,h,k,(root@m)[:3].ravel().tolist()] for q,h,k,m in station[oid]])
        seen={};dup={};material={};counts=Counter()
        for j,(off,k,path,q,h,t) in enumerate(rows):
            if q==26501472 and c=='C18':continue
            if off not in material:material[off]=material_id(d,u32(d,off+8),geo)
            state='exact' if material[off]==cm[k] else 'slots_only' if material[off][1:]==cm[k][1:] else 'different'
            counts[state]+=1
            ident=(k,material[off],tuple(t))
            if ident in seen:dup[j]=seen[ident]
            else:seen[ident]=j
        result['duplicates'][c]=dup
        result['material'][c]=counts
    (DEST/'stations.json').write_text(json.dumps(result))
    print(len(bank),excluded,list(result['stations']),sum(map(len,result['duplicates'].values())),sum(result['material'].values(),Counter()))
if __name__=='__main__':main()

