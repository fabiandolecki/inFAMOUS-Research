"""Retest the earlier bounds failures without replacing cached cell files."""
from ec_linked import *
from ec_visibility import load,gz
def main():
    src=json.loads((OUT/'sources.json').read_bytes())
    cp=M.EXP/'core.xpp'
    M.source=lambda c:cp if c=='core' else ROOT/src[c]['file']
    r=Resolver(Package('core',NAMES));out={};stats=Counter()
    original=scene.layout
    scene.layout=lambda shader,split:(16,16,'p',12) if split and shader=='deferred_normal_specular_cutout_hsv_shift' else original(shader,split)
    try:
        for c in gz('placement.json.gz'):
            old=gz('linked/'+c+'.json.gz')
            if not old['issues'].get('bounds_failure'):continue
            a=read(c);p=Package(c,NAMES)
            assert a['sha256']==p.info['sha256']
            new=r.decode(p,a)
            delta={o:s for o,s in new['sections'].items() if str(o) not in old['sections']}
            stats['prior']+=old['issues']['bounds_failure'];stats['added']+=len(delta)
            assert all(s['shader']=='deferred_normal_specular_cutout_hsv_shift' and s['stride']==16 for s in delta.values())
            if delta:out[c]=dict(sections=delta,instances=[i for i in new['instances'] if i[0] in delta])
    finally:scene.layout=original
    origin=np.array(read('C18')['center']);hits=[]
    for c,v in out.items():
        shift=np.array(read(c)['center'])-origin
        for j,row in enumerate(v['instances']):
            s=v['sections'][row[0]];m=affine(row);m[:3,3]+=shift
            for x in res.get(s['hash'],[]):
                t,e=differences(np.array(x['pose']),m)
                if t<.05 and e<.0001:hits.append([x['frame'],x['cmd'],c,j,t,e])
    print(stats,len(out),len(hits))
    (DEST/'cutout_retest.json').write_text(json.dumps(dict(cells=out,hits=hits,stats=stats)))
if __name__=='__main__':
    res=defaultdict(list)
    for x in load('residuals.json'):
        for h in x['streams']:res[h].append(x)
    main()
