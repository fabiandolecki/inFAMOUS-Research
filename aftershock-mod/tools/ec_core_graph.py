"""Follow previously unresolved sector proxy visits into the native core wrapper graph."""
from ec_secondary import *
from ec_visibility import load,gz
def wrappers(pkg,d):
    return {u32(d,ch.offset+28):ch for ch in pkg.chunks if ch.type_tag==0x1100000 and ch.size>=80 and u32(d,ch.offset+16)==0x228}
def main(base_only=False):
    p=M.Package('core',NAMES);d=p.d
    bank,_=directory(p);lookup={(v[0],v[3]):k.hex() for k,v in bank.items()}
    core=wrappers(p.pkg,d);g,=[ch for ch in p.pkg.chunks if ch.type_tag==0xb800000]
    origin=np.array(read('C18')['center']);models=defaultdict(list);sections={};items=[];stats=Counter()
    cache={};proxies={}
    def links(oid):
        if oid in cache:return cache[oid]
        ch=core[oid];b=ch.offset;out=[]
        for j in range(u32(d,b+36)):
            q=u32(d,u32(d,u32(d,b+32)+4*j))
            if not q or u32(d,q) not in (CLASSES if base_only else CLASSES|{0x1a3,0x1a4,0x17f,0x183,0x1a5}):continue
            try:tab=table(d,q,b,b+ch.size)
            except ValueError:stats['invalid_table']+=1;continue
            if not tab:continue
            base=comp(d,b,j)
            for h,row in enumerate(tab[6]):
                o=tab[4]+96*(int(row[2])&8191)
                if o not in sections:
                    s=section(d,o,g.offset,len(d))
                    if not isinstance(s,dict):continue
                    tex=(M.primary(M.material(d,s['material'],NAMES,g.offset,g.offset+g.size)) or {}).get('texture_oid')
                    s['texture']=tex;s['hash']=lookup.get((s['position'],s['indices']))
                    sections[o]=s
                m=IDENTITY.copy();m[:3]=tab[7][int(row[1])]
                out.append((q,h,o,base@m))
        cache[oid]=out;return out
    def visit(oid,pose,path,seen):
        if oid in seen or len(path)>10:return
        external=oid not in local
        if external and oid not in core:return
        ch=core[oid] if external else local[oid];b=ch.offset;buf=d if external else data
        if external:
            for q,h,o,m in links(oid):
                t=pose@m;k=sections[o]['hash']
                if k:models[k].append((len(items),t))
                items.append([c,path,oid,q,h,o,t[:3].ravel().tolist()])
        key=(c,oid)
        if key not in proxies:
            sub=[]
            for i,(_,_,child,parent,m) in enumerate(proxy_rows(buf,b,b+ch.size)):
                if child in core or child in local:sub.append((i,child,comp(buf,b,parent)@m))
            proxies[key]=sub
        for i,child,m in proxies[key]:visit(child,pose@m,path+[i],seen+(oid,))
    grid=json.loads((OUT.parent/'catalog/grid.json').read_bytes())['cells']
    for c,entry in grid.items():
        if not entry['regular']:continue
        shift=np.array(entry['center'])-origin

        raw=checked(c);pkg=parse_xpp(raw);data=memoryview(raw)[pkg.data_offset:]
        local=wrappers(pkg,data)
        root,=[k for k in local if NAMES[k].lower()==c.lower()]
        pose=IDENTITY.copy();pose[:3,3]=shift
        visit(root,pose,[],())
    residuals=load('residuals.json');matched=[]
    for r in residuals:
        hits=[];best=None
        for k in set(r['streams']):
            for j,m in models[k]:
                t,e=differences(np.array(r['pose']),m)
                if t<.05 and e<.0001:hits.append([j,t,e])
                if best is None or t+e*100<best[1]+best[2]*100:best=[j,t,e]
        r.update(candidates=hits,best=best)
        if len(hits)==1:matched.append(hits[0][0])
    for s in sections.values():
        tex=s['texture'];s['png']=p.png(tex) if tex in p.recs else None

    result=dict(items=items,sections=sections,rows=residuals,stats=stats)
    (DEST/('city_graph.json.gz' if base_only else 'typed_graph.json.gz')).write_bytes(gzip.compress(json.dumps(result).encode(),1))
    print(len(items),len(set(matched)),Counter((x['names'][0],len(x['candidates'])) for x in residuals))
    print([(k,None if not x['best'] else [round(v,3) for v in x['best'][1:]]) for k,x in {r['names'][0]:r for r in residuals if not r['candidates']}.items()])
if __name__=='__main__':main('--base' in __import__('sys').argv)



