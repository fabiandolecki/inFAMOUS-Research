"""Coverage audit against the previous immutable city, plus A32 missing OBB attribution."""
from ec_shared import *
def load(name):return json.loads((DEST/name).read_bytes())
def missing_bounds(points):
    a=read('A32');d=checked('A32')[a['payload']:]
    n=a['nodes']['1205376'];out=defaultdict(list)
    for h in range(n['link_count']):
        off,m=link(d,n,h)
        if a['unavailable'].get(str(off))!='no_local_buffers':continue
        lo,hi=np.array(struct.unpack_from('>6f',d,off+16)).reshape(2,3)
        if max(hi-lo)<300 or abs(np.linalg.det(m[:3,:3]))<1e-8:continue
        xyz=(points-a['center']-m[:3,3])@np.linalg.inv(m[:3,:3]).T
        for j in np.flatnonzero(np.all((xyz>=lo-10)&(xyz<=hi+10),axis=1)):
            out[int(j)].append([off,h,NAMES[u32(d,off)]])
    return out
def main():
    baseline=json.loads((OUT/'draw_validation.json').read_bytes())['frames']
    st=load('stations.json');support=load('station_support.json')
    shared=json.loads(gzip.decompress((DEST/'shared.json.gz').read_bytes()))
    audit=json.loads((ROOT/'exports/empire/scene/Empire_Unified_99_Stations.json').read_bytes())
    assert audit['reopened']
    old=sum(f['accepted'] for f in baseline)+len(shared['draws']['resolved'])
    cmd=Counter();unique=set();errs=[];gaps=load('surface_gaps.json')
    for f in baseline:
        evidence=load('station_runtime_'+f['sha256'][:12]+'.json')
        assert evidence['sha']==f['sha256']
        existing={r['command'] for r in f['draws']}
        for row in evidence['rows']:
            if len(row['fits'])!=1:
                cmd['unresolved']+=1;continue
            tag,j,t,b=row['fits'][0]
            if row['cmd'] in existing:
                cmd['overlap']+=1;continue
            assert t<.05 and b<.0001
            cmd[tag]+=1;unique.add((tag,j));errs.append([t,b])
    result=dict(runtime=dict(previous=old,by_tag=cmd,new=len(errs),total=old+len(errs),distinct_instances=len(unique),max_errors=np.max(errs,0).tolist()),verified=audit['verified'])
    probe=load('a32_probe.json')
    bounds=missing_bounds(np.array([i['world'] for i in probe]))
    coverage={}
    for tag in st['stations']:
        c=tag.split('_')[0]
        near=np.min([i['distances'] for k,i in support.items() if k.startswith(tag+'_')],axis=0)
        coverage[c]=dict(before=len(near),within10=int(sum(near<10)),within100=int(sum(near<=100)),remaining=int(sum(near>100)))
        if c=='A32':
            for j,(row,dist) in enumerate(zip(probe,near)):
                row.update(station_distance=dist,missing_bounds=bounds[j])
                row['verdict']='covered' if dist<=100 else 'collision_and_deck' if row['class']=='collision_supported' and any('deck' in i[2].lower() for i in bounds[j]) else 'collision_only' if row['class']=='collision_supported' else 'indeterminate'
    result.update(gaps=coverage,a32=Counter(x['verdict'] for x in probe))
    (DEST/'a32_evidence.json').write_text(json.dumps(probe,indent=1))
    cross=load('cross.json')
    result['cross']=Counter('exceptional' if not t['regular'] else 'core_overlap' if t['core'] else 'multiple_streams' if t['streams']!=1 else 'material_mismatch' if not t['agree'] else 'same_cell' if t['same'] else 'external' for t in cross)
    result['materials']=sum((Counter(v) for v in st['material'].values()),Counter())
    result['dedup']=dict(shared=sum(map(len,st['duplicates'].values())),shared_faces=audit['removed_shared_faces'],station=sum(map(len,audit['station_duplicates'].values())))
    counts=Counter();samples={}
    for c,rows in shared['cells'].items():
        a=read(c);d=checked(c)[a['payload']:]
        roots=defaultdict(list)
        for j in range(a['stats']['root_records']):
            o=a['root_start']+76*j
            m=proxy_matrix(struct.unpack_from('>12f',d,o+20))
            roots[tuple(np.round(m[:3,3],1))].append((j,m))
        for j,row in enumerate(rows):
            if str(j) in st['duplicates'][c] or (row[3]==26501472 and c=='C18'):continue
            mat=affine(row);slot=tuple(np.round(mat[:3,3],1))
            hits=[i for i,m in roots[slot] if np.linalg.norm(m[:3,3]-mat[:3,3])<.05 and np.linalg.norm(m[:3,:3]-mat[:3,:3])<.0001]
            if len(hits)==1 and np.linalg.norm(mat[:3,3])>1:
                counts['unique_pose']+=1;samples.setdefault(c,[]).append([j,hits[0]])
            else:counts['unconfirmed']+=1
    result['shared_root_check']=counts
    (DEST/'root_matches.json').write_text(json.dumps(samples))
    (DEST/'coverage_audit.json').write_text(json.dumps(result,indent=2))
    print(result['runtime'],result['cross'],result['a32'],counts,coverage)
if __name__=='__main__':main()
