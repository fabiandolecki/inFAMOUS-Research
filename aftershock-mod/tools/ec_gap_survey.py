from ec_shared import *
owners=defaultdict(set);missing=Counter();terrain=Counter();examples={}
for c in json.loads((OUT/'sources.json').read_bytes()):
    a=read(c);d=checked(c)[a['payload']:]
    for o,s in a['sections'].items():
        owners[key(d,int(o))].add(c)
        text=s['shader']+' '+s['name']
        if any(x in text.lower() for x in ('terrain','ground','landscape','cliff','shore','grass','dirt','rock','landmass')):
            terrain[s['name']]+=1
    for o,v in a['unavailable'].items():
        if v!='no_local_buffers':continue
        o=int(o);k=key(d,o);missing[k]+=1;examples[k]=NAMES[u32(d,o)]
print(len(missing),sum(v for k,v in missing.items() if k in owners),terrain.most_common(12))
print([(examples[k],n,len(owners[k])) for k,n in missing.most_common(12)])
print([NAMES.index(n) for n in NAMES if 'terrain' in n.lower()])
