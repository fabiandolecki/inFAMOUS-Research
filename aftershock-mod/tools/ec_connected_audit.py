"""Reconcile inferred rows, runtime captures, cross-cell candidates and saved geometry."""
from ec_shared import *
def load(name):return json.loads((DEST/name).read_bytes())
def gz(name):return json.loads(gzip.decompress((DEST/name).read_bytes()))
def main():
    file=ROOT/'exports/empire/scene/Empire_Connected_99.blend'
    final=json.loads(file.with_suffix('.json').read_bytes())
    assert final['reopened']
    st=load('stations.json');shared=gz('shared.json.gz');placement=gz('placement.json.gz')
    cross=load('cross.json');prior=load('coverage_audit.json')
    core=defaultdict(list);runtime=Counter();accepted=set();errors=[]
    for f in json.loads((OUT/'draw_validation.json').read_bytes())['frames']:
        sha=f['sha256'];old={x['command'] for x in f['draws']}
        earlier=load('station_runtime_'+sha[:12]+'.json')
        old.update(x['cmd'] for x in earlier['rows'] if len(x['fits'])==1)
        data=load('linked_runtime_'+sha[:12]+'.json')
        assert data['sha']==sha
        for x in data['rows']:
            if len(x['fits'])!=1:
                runtime['no_unique_fit']+=1;continue
            if x['cmd'] in old:runtime['overlap']+=1;continue
            tag,j,t,b=x['fits'][0]
            assert tag.endswith('-linked') and t<.05 and b<.0001
            c=tag.split('-')[0]
            assert j in placement[c]['Captured']
            runtime[c]+=1;accepted.add((c,j));errors.append([t,b])
    oldrows=Counter();counts=Counter();issues=Counter();xstats=Counter();groups=Counter();hashes=set()

    for c in placement:
        a=gz('linked/'+c+'.json.gz');s=a['sections'];rows=a['instances']
        hashes.update(v['hash'] for v in s.values())
        counts['refs']+=a['refs'];counts['validated']+=len(s);counts['links']+=len(rows)
        issues.update(a['issues']);p=placement[c]
        for g in ('Captured','Surface','Review','duplicates'):groups[g]+=len(p.get(g,[]))
        visible=set(p.get('Captured',[])+p.get('Surface',[]))
        by={(i[0],tuple(i[1]),i[2],i[3]):j for j,i in enumerate(rows)}
        for o,k,path,q,h,t in shared['cells'][c]:
            if c=='C18' and q==26501472:continue
            j=by.get((o,tuple(path),q,h))
            if j is None:oldrows['missing']+=1;continue
            prev=shared['bank'][str(k)];v=s[str(o)]
            same=all(v[i]==prev[i] for i in ['position','indices','stride','uv','uv_stride'])
            oldrows['same_stream' if same else 'changed_stream']+=1
            oldrows['same_transform' if np.allclose(t,rows[j][-1],atol=.00001,rtol=0) else 'changed_transform']+=1
            oldrows['visible' if j in visible else 'duplicate' if str(j) in p['duplicates'] else 'hidden']+=1
        for x in cross:
            if x['cell']!=c:continue
            v=s.get(str(x['offset']))
            xstats['resolved' if v else 'unsupported']+=1
            if not v or not x['agree'] or x['streams']!=1 or x['core'] or x['same']:continue
            core[v['hash']].append((v,x['agree'][0][2]))
    raw=(M.EXP/'core.xpp').read_bytes()
    d=memoryview(raw)[shared['core_payload']:]
    import ec_linked
    bank,_=ec_linked.directory(M.Package('core',NAMES))
    from types import SimpleNamespace
    for c in {x['cell'] for x in cross if not x['regular']}:
        source=checked(c);pkg=parse_xpp(source)
        item=SimpleNamespace(cell=c,pkg=pkg,d=memoryview(source)[pkg.data_offset:])
        _,refs=ec_linked.directory(item)
        for x in cross:
            if x['cell']==c:
                xstats['exceptional_hash_only' if refs.get(x['offset']) in bank else 'exceptional_missing']+=1
    for k,values in core.items():
        pos,att,_,ix=bank[bytes.fromhex(k)]
        for v,dig in values:
            n=v['vertices']
            chunks=[d[pos:pos+n*v['stride']],d[ix:ix+6*v['triangles']]]
            if att!=0xffffffff:chunks.append(d[att:att+n*v['uv_stride']])
            xstats['same_donor_span' if hashlib.sha256(b''.join(chunks)).hexdigest()==dig else 'different_donor_span']+=1
    gaps=load('gap_readback.json');samples=load('a32_final.json')
    counts['distinct_hashes']=len(hashes)
    result=dict(file=file.name,bytes=file.stat().st_size,verified=final['verified'],linked=counts,issues=issues,placements=groups,previous_inferred=oldrows,
        cross=dict(classification=prior['cross'],native=xstats),runtime=dict(previous=prior['runtime']['total'],new=len(errors),total=prior['runtime']['total']+len(errors),
        distinct_new=len(accepted),by_cell=runtime,max_errors=np.max(errors,0).tolist()),
        gaps=dict(all_before=sum(v['before'] for v in gaps.values()),all_after=sum(v['after'] for v in gaps.values()),a32=gaps['A32'],
        collision_supported=sum(x['class']=='collision_supported' and x['final_distance']<=100 for x in samples),
        unresolved_centers=len(set(tuple(np.round(x['world'],2)) for x in samples if x['final_distance']>100))))
    (DEST/'connected_audit.json').write_text(json.dumps(result,indent=2))
    for k in ['linked','placements','previous_inferred','cross','runtime','gaps']:print(k,result[k])
if __name__=='__main__':main()

