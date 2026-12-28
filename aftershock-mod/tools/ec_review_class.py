"""Conservative promotion and classification of linked Review placements."""
from ec_visibility import *
def main():
    remaining=load('remaining_probe.json')
    a32=load('a32_final.json')
    requests=defaultdict(dict);extras=defaultdict(list)
    for row in remaining:
        if 'probes' not in row:continue
        c=row['cell'];p=row['probes']
        vertices=p[1:4];j=vertices[0][0]
        if len({v[0] for v in vertices})!=1:continue
        if p[0][0]==j and p[0][1]<=100 and max(x[1] for x in vertices)<10 and max(x[2] for x in vertices)>.9:
            requests[c][j]='corners'
        if c=='A32' and max(x[1] for x in vertices)<20 and min(x[2] for x in vertices)>.65 and sum(x[0]==j and x[1]<10 for x in p[4:])>=2 and a32[row['sample']]['collision'][0]<5:
            extras[j].append(row['sample'])
    for j,rows in extras.items():
        if len(set(rows))>=2:requests['A32'][j]='collision_edges'
    codes=gz('visibility_codes.json.gz');selection=gz('placement.json.gz')
    stats=Counter();categories=Counter();examples=Counter();out={};pairing=Counter()
    for c,group in selection.items():
        w=gz('linked/'+c+'.json.gz');rows=w['instances'];s=w['sections']
        visible={};out[c]=visible;peers=defaultdict(list)
        for j in group['Review']:
            i=rows[j];v=s[str(i[0])]
            peers[tuple(i[-1])].append(j)
        for pose,ids in peers.items():
            names={s[str(rows[i][0])]['name'] for i in ids}
            for j in ids:
                i=rows[j];v=s[str(i[0])];name=v['name'];shader=v['shader']
                bits,flag,packed,field,alpha=codes[c][j]
                category='Unresolved'
                if name in ('hero_good','hero_evil') and flag==2048:
                    category='Hero variants'
                    pairing['hero']+=1
                    if {'hero_good','hero_evil'}<=names:pairing['paired']+=1
                    if field==(114 if name=='hero_evil' else 0):pairing['selector']+=1
                elif flag==4096 and name=='gang_atlas_poster':category='Gang atlas'
                elif flag:category='Other flags'
                elif 'decal' in shader or 'atlas' in shader or 'translucent' in shader or 'glass' in shader:category='Layered'
                elif 'light_on' in name.lower() or 'light_off' in name.lower() or name.lower() in ('lit','unlit'):category='Lighting'
                elif j in requests[c] and i[5]=='static' and v['flags'] in (1,3,33,35) and v['png']:
                    category='Corroborated'
                    examples[name]+=1
                visible[j]=category;categories[category]+=1
                stats['inside_some' if bits else 'outside_all']+=1
                if bits==127:stats['inside_all']+=1
    (DEST/'review_class.json.gz').write_bytes(gzip.compress(json.dumps(out).encode(),1))
    summary=dict(groups=categories,pairs=pairing,requests={c:v for c,v in requests.items() if v},names=examples,projection=stats)
    (DEST/'review_evidence.json').write_text(json.dumps(summary,indent=1))
    print(categories,pairing,examples.most_common(10),requests['A32'])
if __name__=='__main__':main()
