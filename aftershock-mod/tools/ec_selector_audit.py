"""Verify per-command identity, deduplication and coverage in the reopened project."""
from ec_gate import *
def main():
    a=load('gate_selection.json');gaps=load('selector_gaps.json');old=load('runtime_audit.json')
    scene=ROOT/'exports/empire/scene';file=scene/'Empire_Selectors_99.blend'
    meta=json.loads(file.with_suffix('.json').read_bytes());assert meta['reopened']
    prior={ (r['frame'],r['cmd']) for r in load('residuals.json') }
    keys=[(x[0],x[1]) for category in ['graph_matches','cutout_matches','equivalent'] for x in a[category]]
    assert len(keys)==len(set(keys)) and set(keys)<=prior
    assert len(prior)-len(keys)==sum(a['unresolved'].values())
    stations=load('stations.json')['stations']['C18_576']['rows']
    dup=json.loads((scene/'Empire_Unified_99_Stations.json').read_bytes())['station_duplicates']['C18_576']
    pairs=Counter()
    for x in load('residuals.json'):
        if not x['hits']:continue
        j,k=sorted(hit[1] for hit in x['hits'])
        assert stations[j][2:]==stations[k][2:] and dup[str(k)]==j
        pairs[f'{j}/{k}']+=1
    assert sum(pairs.values())==len(a['equivalent'])
    errs=np.array([x[-2:] for x in a['graph_matches']+a['cutout_matches']])
    assert errs.max(0)[0]<.05 and errs.max(0)[1]<.0001
    counts=Counter(x['cell'] for x in gaps['samples'] if x['distance']<=100)
    result=dict(file=file.name,bytes=file.stat().st_size,verified=meta['verified'],selector=load('gate_results.json'),
        hidden_gate_faces=meta['hidden_gate_faces'],visible_added=meta['verified']['visible_faces']-old['verified']['visible_faces'],
        gap_samples=dict(before=617,after=gaps['remaining'],resolved=counts,remaining_c10=gaps['by_cell']['C10']),
        earlier=old['total_without_new_anchor'],new_unique=len(errs),total_unique=old['total_without_new_anchor']+len(errs),
        equivalent_only=pairs,remaining=a['unresolved'],max_error=errs.max(0).tolist(),cutouts=load('cutout_retest.json')['stats'],
        movement_controls=a['translation_controls'])
    (DEST/'selector_audit.json').write_text(json.dumps(result,indent=2))
    print(result['gap_samples'],pairs,result['max_error'])
if __name__=='__main__':main()
