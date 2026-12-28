"""Test one capture-calibrated gurney pose against untouched frames and link transforms."""
from ec_shared import *
def run():
    p=M.Package('core',NAMES);b=25058400;q=25061536
    assert NAMES[u32(p.d,b+28)]=='male_ped_on_low_gurney'
    assert NAMES[u32(p.d,q+12)]=='GURNEY_OBJECT'
    t=table(p.d,q,b,b+14256);models={};rows=[]
    for h,row in enumerate(t[6]):
        o=t[4]+96*(int(row[2])&8191)
        m=IDENTITY.copy();m[:3]=t[7][int(row[1])]
        models.setdefault(o,[]).append((h,comp(p.d,b,0)@m))
    ordered=json.loads((OUT/'draw_validation.json').read_bytes())['frames']
    for j,f in enumerate(ordered):
        evidence=json.loads((DEST/('linked_runtime_'+f['sha256'][:12]+'.json')).read_bytes())
        group=[v for v in evidence['rows'] if not v['fits']]
        assert len(group)==4
        if not j:
            anchor,=[x for x in group if x['sections'][0]==25067776]
            base=IDENTITY.copy();base[:3]=anchor['observed']
            pose=base@np.linalg.inv(models[25067776][0][1])
        for v in group:
            o=v['sections'][0]
            (h,m),=models[o]
            obs=np.array(v['observed'])
            err=differences(obs,pose@m)
            assert err[0]<.05 and err[1]<.0001
            rows.append(dict(frame=j,command=v['cmd'],section=o,link=h,model=(pose@m)[:3].tolist(),error=err,omit_link=differences(obs,pose),calibration=j==0 and o==25067776))
    result=dict(pose=pose.tolist(),rows=rows)
    (DEST/'gurney_pose.json').write_text(json.dumps(result,indent=1))
    print(np.max([x['error'] for x in rows],0),np.min([x['omit_link'] for x in rows],0))
if __name__=='__main__':run()
