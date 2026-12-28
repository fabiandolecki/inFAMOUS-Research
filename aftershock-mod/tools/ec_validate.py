"""Independent draw comparisons, with a single preregistered road anchor per frame."""
import json
from collections import Counter,defaultdict
from itertools import permutations, product
import numpy as np
from ec_scene import read, OUT, checked, proxy_matrix, NAMES
from ec_capture import CAPTURES, STAGED

def affine(a):
    return np.vstack((np.reshape(a[-1],(3,4)),[0.,0.,0.,1.]))

def differences(actual,model):
    return (float(np.linalg.norm(actual[:,3]-model[:3,3])),
            float(np.linalg.norm(actual[:,:3]-model[:3,:3])))

def solve(cam,observed):
    # Use x, y, w to avoid amplifying subtraction of nearly parallel z and w planes.
    return np.linalg.solve(cam[[0,1,3],:3],observed[[0,1,3]]-cam[[0,1,3],3:4]*[0,0,0,1])

def root(v,index):
    raw=checked(v['cell'])
    o=v['payload']+v['root_start']+76*index
    return proxy_matrix(np.frombuffer(raw,'>f4',12,o+20).astype(float))

def frame(x,vs,by):
    draws=[d for d in x['draws'] if d['matrix'] and d['state']['targets']==19
        and d['state']['viewport_x']>>16==1280 and d['state']['viewport_y']>>16==720]
    anchor,=[d for d in draws if any(q['cell']=='C18' and q['offset']==2150832 for q in d['candidates'])]
    instance,=by['C18',2150832]
    if instance[1]!=[578] or instance[4]!=0:raise ValueError('Unexpected road anchor')
    cam=np.array(anchor['matrix']).T@np.linalg.inv(affine(instance))
    result=[];groups=Counter();cells=Counter();excluded=Counter();held=[];residuals=[]
    for d in draws:
        data=solve(cam,np.array(d['matrix']).T)
        cand=[]
        for q in d['candidates']:
            c=q['cell']
            shift=np.array(vs[c]['center'])-vs['C18']['center']
            for a in by[c,q['offset']]:
                model=affine(a)
                model[:3,3]+=shift
                t,b=differences(data,model)
                item=vs[c]['nodes'][str(a[2])]
                cand.append(dict(cell=c,section=q['offset'],path=a[1],component=item['name'],link=a[3],
                    matrix=a[4],position_error=t,basis_error=b,
                    max_clip_difference=float(np.max(abs(cam@model-np.array(d['matrix']).T)))))
        cand.sort(key=lambda p:p['position_error']+1000*p['basis_error'])
        hits=[p for p in cand if p['position_error']<.05 and p['basis_error']<.0001]
        if not hits:excluded['no_fit' if cand else 'unresolved']+=1
        elif len(hits)>1:excluded['ambiguous']+=1
        elif hits[0]['cell']=='C18' and hits[0]['path']==[578]:excluded['anchor_family']+=1
        else:
            h=hits[0]; cells[h['cell']]+=1;groups[h['component']]+=1
            residuals.append([h[k] for k in ('position_error','basis_error','max_clip_difference')])
            if h['path'][:1]==[568] and h['cell']=='C18':held.append(h['position_error'])
        result.append(dict(command=d['cmd'],fits=len(hits),best=cand[:1],observed_in_C18=data.tolist()))
    return dict(source=x['path'],sha256=x['inputs']['capture'],anchor_command=anchor['cmd'],
        camera=cam.tolist(),eligible=len(draws),accepted=len(residuals),cells=cells,components=groups,
        excluded=excluded,max_errors=np.max(residuals,axis=0).tolist() if residuals else None,
        gas_station_commands=len(held),draws=result)

def controls(vs,baseline):
    station=next(x for x in baseline['draws'] if x['command']==94929)
    dest=np.array(station['observed_in_C18'])
    results={}
    for c,j in [('A32',870),('C18',568)]:
        v=vs[c]; local=root(v,j); world=local.copy()
        world[:3,3]+=np.array(v['center'])-vs['C18']['center']
        trans=local.copy();trans[:3,:3]=trans[:3,:3].T
        results[c]=dict(record=j,matrix=local.tolist(),raw=differences(dest,np.eye(4)),
            local=differences(dest,local),world=differences(dest,world),transpose=differences(dest,trans))
    axes=[]
    for perm in permutations(range(3)):
        for signs in product([-1,1],repeat=3):
            m=np.eye(4)
            m[:3,:3]=np.eye(3)[list(perm)]*np.array(signs)[:,None]
            e=differences(dest,m@np.array(results['C18']['matrix']))
            axes.append(dict(perm=perm,signs=signs,translation=e[0],basis=e[1]))
    results['station_axis_controls']=sorted(axes,key=lambda a:a['translation']+1000*a['basis'])
    layout={}
    for c,v in vs.items():
        raw=checked(c)
        for endian in ('>','<'):
            for start in [16,20,24]:
                values=np.ndarray((v['stats']['root_records'],12),endian+'f4',raw,v['payload']+v['root_start']+start,(76,4))
                with np.errstate(all='ignore'):
                    rows=values.astype(float)
                    b=rows[:,:9].reshape(-1,3,3)
                    g=b@b.transpose(0,2,1)
                    valid=np.all(np.isfinite(rows),axis=1)&(np.max(np.abs(rows[:,9:]),axis=1)<1e6)
                    valid&=np.all((np.linalg.norm(b,axis=2)>1e-5)&(np.linalg.norm(b,axis=2)<1e4),axis=1)
                    valid&=np.max(abs(g[:,[0,0,1],[1,2,2]]),axis=1)<.001
                key=endian+str(start)
                layout[key]=layout.get(key,0)+int(valid.sum())
    results['valid_layout_samples']=layout
    return results

def main():
    vs={c:read(c) for c in STAGED};by=defaultdict(list)
    for c,v in vs.items():
        for a in v['instances']:by[c,a[0]].append(a)
    rows=[]
    for f in CAPTURES:
        x=json.loads((OUT/(f.name.split('_')[1]+'.json')).read_text())
        if any(x['inputs']['sources'][c]!=v['sha256'] for c,v in vs.items()):raise ValueError('Capture input mismatch')
        check=frame(x,vs,by);rows.append(check)
        print(f.name,check['accepted'],check['cells'],check['excluded'],check['max_errors'])
    ctr=controls(vs,rows[0])
    print(ctr['valid_layout_samples'],ctr['A32']['world'],ctr['C18']['world'])
    (OUT/'draw_validation.json').write_text(json.dumps(dict(controls=ctr,frames=rows),allow_nan=False))
if __name__=='__main__':main()
