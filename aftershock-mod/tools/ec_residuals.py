"""Classify secondary draw residuals once, keeping numeric transforms and source keys."""
from ec_secondary import *
def residuals():
    models,items,sections=build()
    prior=load('two_stage.json')+load('secondary_models.json')['rows']
    results=[]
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
            results.append(dict(frame=sha,cmd=cmd,streams=opts,pose=obs.tolist(),hits=hits,target=target))
    assert len(results)==562 and sum(bool(r['hits']) for r in results)==34
    return results
if __name__=='__main__':
    rows=residuals();used={k for x in rows for k in x['streams']};names=defaultdict(set)
    for file in (DEST/'linked').glob('*.gz'):
        a=json.loads(gzip.decompress(file.read_bytes()))
        for s in a['sections'].values():
            if s['hash'] in used:names[s['hash']].add(s['name'])
    for x in rows:x['names']=sorted(set.union(*(names[k] for k in x['streams'])))
    (DEST/'residuals.json').write_text(json.dumps(rows))
    print(Counter((tuple(x['names']),len(x['hits'])) for x in rows).most_common(22))
    print(next(x['hits'] for x in rows if x['hits'])[:3])
