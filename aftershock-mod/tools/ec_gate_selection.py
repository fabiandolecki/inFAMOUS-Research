"""Generate immutable selections and coverage data for the native-gate project."""
from ec_gate import *
def identity(x):return (x[5],tuple(x[6]))
def main():
    g=gz('typed_graph.json.gz');old=gz('city_graph.json.gz')
    index={str(i):j for j,i in enumerate(g['items'])}
    selected={};commands=[];ambiguity=[];unresolved=Counter();tire=defaultdict(list)
    cut=load('cutout_retest.json');cut_hits={(x[0],x[1]):x for x in cut['hits']}
    assert len(cut_hits)==len(cut['hits'])
    for x in g['rows']:
        hits=x['candidates'];key=(x['frame'],x['cmd'])
        if x['hits']:
            assert len(hits)==2 and len({identity(g['items'][i]) for i,*_ in hits})==1
            ambiguity.append([*key,[i for i,*_ in hits]]);continue
        if len(hits)==1:
            j,t,e=hits[0];selected[j]='Capture';commands.append([*key,j,t,e])
        elif key not in cut_hits:
            unresolved[x['names'][0]]+=1
            tire[x['names'][0],x['frame']].append(np.array(x['pose'])[:,3])
    controls={}
    for k in unresolved:
        pts=[np.array(tire[k,f]) for f in sorted(f for name,f in tire if name==k)]
        controls[k]=dict(per_frame=[len(x) for x in pts],first_frame_translation_repeats=[int((np.linalg.norm(pts[0][:,None]-x,axis=2).min(1)<.05).sum()) for x in pts[1:]])
    for c,sample,idx,d,n,name in load('graph_support.json'):
        if d>=10 or n<=.9:continue
        j=index[str(old['items'][idx])]
        selected.setdefault(j,'Surface')
    assert len({identity(g['items'][i]) for i in selected})==len(selected)
    rows=[]
    origin=np.array(read('C18')['center'])
    for j,reason in selected.items():
        c,path,oid,q,h,o,t=g['items'][j];s=g['sections'][str(o)]
        assert s['png']
        rows.append(dict(source='graph',index=j,reason=reason,cell=c,path=path,component=q,link=h,section=s,matrix=t))
    for c,j in sorted({(x[2],x[3]) for x in cut['hits']}):
        a=cut['cells'][c];o,path,q,h,ix,mode,t=a['instances'][j]
        assert mode=='static'
        m=np.reshape(t,(3,4));m[:,3]+=np.array(read(c)['center'])-origin
        rows.append(dict(source='cutout',index=j,reason='Capture',cell=c,path=path,component=q,link=h,section=a['sections'][str(o)],matrix=m.ravel().tolist()))
    final=dict(rows=rows,origin=origin.tolist(),graph_matches=commands,cutout_matches=cut['hits'],equivalent=ambiguity,unresolved=unresolved,translation_controls=controls)
    (DEST/'gate_selection.json').write_text(json.dumps(final))
    print(Counter((r['reason'],r['cell']) for r in rows),len(commands),len(ambiguity),unresolved)
if __name__=='__main__':main()
