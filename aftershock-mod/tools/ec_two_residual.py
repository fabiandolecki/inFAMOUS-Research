from ec_two_stage import *
_,__,bank=inputs()
f=json.loads((OUT/'draw_validation.json').read_bytes())['frames'][0];cam=np.array(f['camera'])
a=gz('main_'+f['sha256'][:12]+'.json.gz')
known={row[1] for row in load('two_stage.json') if row[0]==f['sha256']}
rows=[]
for cmd,sig,opts,cs,target,legacy in a['rows']:
    if cmd in known or not chain(a['programs'][sig]):continue
    m=np.array([cs[str(i)] for i in range(256,260)]).T
    proj=np.array([cs[str(i)] for i in range(263,267)]).T
    obs=solve(cam,proj@m)
    for k in set(opts):
        mats,items=bank[k]
        ds=np.linalg.norm(mats[:,:3,3]-obs[:,3],axis=1)
        idx=ds.argmin();c,j,t=items[idx]
        rows.append([cmd,k,c,j,round(float(ds[idx]),2),round(differences(obs,t)[1],3),np.round(obs[:,3],1).tolist()])
w={c:gz('linked/'+c+'.json.gz') for c in {x[2] for x in rows}}
print(Counter((w[c]['sections'][str(w[c]['instances'][j][0])]['name'],d,e) for _,k,c,j,d,e,p in rows).most_common(9))
print(Counter((w[c]['sections'][str(w[c]['instances'][j][0])]['name']) for _,k,c,j,d,e,p in rows).most_common(10))
print([(x[0],x[2:]) for x in rows[:3]])
