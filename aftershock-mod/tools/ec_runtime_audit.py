"""Disjoint command accounting and independent visibility controls."""
from ec_visibility import *
def main():
    frames=json.loads((OUT/'draw_validation.json').read_bytes())['frames']
    codes=gz('visibility_codes.json.gz');v=load('two_stage.json');g=load('gurney_pose.json')
    sec=load('secondary_models.json');stats=load('visibility_stats.json');review=load('review_evidence.json')
    root=ROOT/'exports/empire/scene'
    current=json.loads((root/'Empire_Runtime_99.json').read_bytes())
    original=json.loads((root/'Empire_Connected_99.json').read_bytes())
    assert current['reopened']
    prior=load('connected_audit.json')['runtime']['total']
    extra=set();matched=Counter();controls=Counter();posters=Counter();sources={}
    for j,f in enumerate(frames):
        sha=f['sha256'];old={x['command'] for x in f['draws']}
        linked=load('linked_runtime_'+sha[:12]+'.json')
        old.update(x['cmd'] for x in linked['rows'] if x['fits'])
        old.update(x['cmd'] for x in load('station_runtime_'+sha[:12]+'.json')['rows'] if x['fits'])
        gr={x['command'] for x in g['rows'] if x['frame']==j}
        assert gr=={x['cmd'] for x in linked['rows'] if not x['fits']} and not gr&old
        assert len(gr)==4
        for command in gr:extra.add((sha,command))
        for x in v+sec['rows']:
            if x[0]!=sha:continue
            assert x[1] not in old and (sha,x[1]) not in extra
            extra.add((sha,x[1]))
            assert x[-2]<.05 and x[-1]<.0001
            if len(x)!=8:
                matched[x[2]]+=1;continue
            _,cmd,target,sig,c,i,*_=x
            matched['target_'+str(target)]+=1
            bits,flag,packed,field,alpha=codes[c][i]
            if not bits&(1<<j):controls['submitted_outside']+=1
            if flag==2048:
                if c not in sources:sources[c]=gz('linked/'+c+'.json.gz')
                a=sources[c];row=a['instances'][i]
                name=a['sections'][str(row[0])]['name']
                assert field==0 and name=='hero_good'
                alt=[k for k,y in enumerate(a['instances']) if row[-1]==y[-1] and a['sections'][str(y[0])]['name']=='hero_evil']
                assert len(alt)==1 and codes[c][alt[0]][3]==114
                posters[c+':'+str(i)]+=1
    rem=load('runtime_gaps.json');prev=load('remaining_probe.json')
    audit=dict(file='Empire_Runtime_99.blend',verified=current['verified'],faces=current['faces_by_group'],placements=current['instances_by_group'],
        visible_added=current['verified']['visible_faces']-original['verified']['visible_faces'],
        baseline=prior,additional=len(extra),new_calibrations=sum(x['calibration'] for x in g['rows']),
        total_without_new_anchor=prior+len(extra)-1,two_stage=matched,max_error=np.max([x[-2:] for x in v+sec['rows']],0).tolist(),
        max_gurney_error=np.max([x['error'] for x in g['rows']],0).tolist(),gurney_omit_min=min(x['omit_link'][0] for x in g['rows']),
        second_pass_unresolved=sec['stats']['missing'],second_pass_ambiguous=sec['stats']['ambiguous'],
        posters=posters,pairs=review['pairs'],outside_by_group=rem['outside'],projection_controls=controls,earlier_controls=stats['stats'],
        gaps=dict(original=len(prev),neighbor_hits=sum(x['distance']<=100 for x in prev),remaining=rem['remaining'],a32=rem['by_cell'].get('A32',0),most=Counter(rem['by_cell']).most_common(6)))
    (DEST/'runtime_audit.json').write_text(json.dumps(audit,indent=2))
    print(audit['total_without_new_anchor'],matched,controls,audit['gaps'])
if __name__=='__main__':main()
