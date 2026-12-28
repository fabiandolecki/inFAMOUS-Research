"""Resolve remaining two-stage candidates via nested rail props and gurney templates."""
from ec_two_stage import *
from ec_linked import directory
def build():
    p=M.Package('core',NAMES);d=p.d
    bank,_=directory(p);lookup={(v[0],v[3]):k.hex() for k,v in bank.items()}
    station=load('stations.json');origin=np.array(read('C18')['center'])
    models=defaultdict(list);sections={};items=[]
    def add(tag,j,o,m,s):
        k=lookup.get((s['position'],s['indices']))
        if k is None:return
        models[k].append((tag,j,o,m))
        if tag in ('Gurney','Fixture'):sections[o]=s
    for tag,st in station['stations'].items():
        shift=np.array(read(tag.split('_')[0])['center'])-origin
        for j,row in enumerate(st['rows']):
            m=affine(row);m[:3,3]+=shift
            add(tag,j,row[2],m,station['bank'][str(row[2])])
    g,=[x for x in p.pkg.chunks if x.type_tag==0xb800000]
    def part(b,size,tag,pose,path):
        for j in range(u32(d,b+36)):
            q=u32(d,u32(d,u32(d,b+32)+4*j))
            if u32(d,q) not in CLASSES:continue
            tab=table(d,q,b,b+size)
            if not tab:continue
            for h,row in enumerate(tab[6]):
                o=tab[4]+96*(int(row[2])&8191)
                s=section(d,o,g.offset,len(d))
                if not isinstance(s,dict):continue
                mat=M.material(d,s['material'],NAMES,g.offset,g.offset+g.size)
                tex=(M.primary(mat) or {}).get('texture_oid')
                s['png']=p.png(tex) if tex in p.recs else None
                m=IDENTITY.copy();m[:3]=tab[7][int(row[1])]
                m=pose@comp(d,b,j)@m
                add(tag,len(items),o,m,s)
                items.append([tag,path,q,h,o,m[:3].ravel().tolist()])
    part(25058400,14256,'Gurney',np.array(load('gurney_pose.json')['pose']),[])
    wrappers={u32(d,ch.offset+28):ch for ch in p.pkg.chunks if ch.type_tag==0x1100000 and u32(d,ch.offset+16)==0x228}
    def visit(oid,pose,path):
        if oid not in wrappers or len(path)>4:return
        ch=wrappers[oid];b=ch.offset
        if len(path)>1 and NAMES[oid] not in ('EL_Train_station','el_train_track_station_stairs','el_train_track_station_stairs_002'):
            part(b,ch.size,'Fixture',pose,path)
        for ix,(_,_,child,parent,t) in enumerate(proxy_rows(d,b,b+ch.size)):
            if child in wrappers and u32(d,wrappers[child].offset+36):
                visit(child,pose@comp(d,b,parent)@t,path+[ix])
    st=station['stations']['C18_576'];visit(st['oid'],np.array(st['root']),[576])
    return models,items,sections
def main():
    models,items,sections=build();rows=[];stats=Counter()
    prior=load('two_stage.json')
    for f in json.loads((OUT/'draw_validation.json').read_bytes())['frames']:
        sha=f['sha256'];cam=np.array(f['camera']);a=gz('main_'+sha[:12]+'.json.gz')
        old={x['command'] for x in f['draws']}|{x['cmd'] for x in load('linked_runtime_'+sha[:12]+'.json')['rows']}|{x[1] for x in prior if x[0]==sha}
        for cmd,sig,opts,cs,target,legacy in a['rows']:
            if cmd in old or not chain(a['programs'][sig]):continue
            proj=np.array([cs[str(i)] for i in range(263,267)]).T
            if np.linalg.norm(proj[:,:3]-cam[:,:3])>.0001:continue
            obs=solve(cam,proj@np.array([cs[str(i)] for i in range(256,260)]).T)
            hits=[]
            for k in set(opts):
                for tag,j,o,m in models[k]:
                    t,e=differences(obs,m)
                    if t<.05 and e<.0001:hits.append([tag,j,o,t,e])
            if len(hits)==1:rows.append([sha,cmd,*hits[0]]);stats[hits[0][0]]+=1
            else:stats['ambiguous' if hits else 'missing']+=1
    result=dict(rows=rows,items=items,sections=sections,stats=stats)
    (DEST/'secondary_models.json').write_text(json.dumps(result))
    print(stats,len(items),Counter(t for t,j in {(x[2],x[3]) for x in rows}))
if __name__=='__main__':main()
