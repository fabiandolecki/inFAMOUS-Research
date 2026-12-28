"""Measure visual agreement with separate EMPIRE proxy vertices, in unscaled XYZ."""
import json,hashlib
import numpy as np
from ec_scene import OUT,ROOT,checked,read
from ec_validate import affine,root

def distances(points,target):
    best=[]
    for i in range(0,len(points),64):
        delta=points[i:i+64,None,:]-target
        best.append(np.sqrt(np.einsum('ijk,ijk->ij',delta,delta).min(1)))
    x=np.concatenate(best)
    return dict(under_01=int(sum(x<.1)),under_10=int(sum(x<10)),median=float(np.median(x)))

def main():
    proxy=json.loads((OUT.parent/'catalog/proxy.json').read_text())
    raw=(ROOT/'staging/EMPIRE/original/EMPIRE.xpp').read_bytes()
    assert hashlib.sha256(raw).hexdigest()==proxy['sha256']
    d=memoryview(raw)[proxy['payload_file_offset']:]
    report={}
    for c,ids in [('A32',[868,870,878]),('C18',[567,568,578]),('C14',[546]),('C15',[761]),('A16',[1641])]:
        target=np.unique(np.concatenate([np.ndarray((s['vertex_count'],3),'>f4',d,s['position_offset'],(16,4))+s['center']
             for s in proxy['sections'] if s['texture_cell']==c]),axis=0)
        v=read(c)
        buf=memoryview(checked(c))[v['payload']:]
        for j in ids:
            pts=[]
            for a in v['instances']:
                if a[1][:1]!=[j] or a[5]!='static':continue
                s=v['sections'][str(a[0])]
                xyz=np.ndarray((s['vertices'],3),'>f4',buf,s['position'],(s['stride'],4))
                mat=affine(a)
                pts.append(xyz@mat[:3,:3].T+mat[:3,3])
            if not pts:continue
            xy=np.unique(np.concatenate(pts).round(4),axis=0)
            m=root(v,j)
            local=(xy-m[:3,3])@np.linalg.inv(m[:3,:3]).T
            # Reverse direction keeps cost bounded and gives the same proxy reference set.
            sample=target-v['center']
            controls={'native':xy,'raw':local,'transpose':local@m[:3,:3]+m[:3,3],'no_grid':xy-v['center']}
            counts={k:distances(sample,t) for k,t in controls.items()}
            report[f'{c}/{j}']=dict(points=len(xy),proxy_points=len(target),controls=counts)
            print(c,j,[(x['under_01'],x['under_10']) for x in counts.values()],flush=True)
    (OUT/'landmarks.json').write_text(json.dumps(report,indent=2))
if __name__=='__main__':main()
