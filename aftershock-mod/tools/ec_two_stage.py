"""Match a second native vertex program family: model affine then view projection."""
from ec_extra_draws import *
def chain(prog):
    temps={}
    for a,b,d,e in prog:
        op=(b>>22)&31;slot=(b>>12)&1023;inp=(b>>8)&15
        dest=(a>>15)&63
        u,v,w=((b&255)<<9|d>>23,(d>>6)&0x1ffff,(d&63)<<11|e>>21)
        result=None
        if (a>>10)&7==7 and (e>>13)&15==15 and not e&2:
            prev=temps.get((w>>2)&63) if w&0x1ff03==0x1b01 else None
            if op in (2,4) and v==0x1b03:
                mask=u&0x1ff03;reg=(u>>2)&63
                if mask in (2,0x5502,0xaa02) and inp==0 and reg==0:
                    axis=mask>>8;stage=256
                elif mask in (1,0x5501,0xaa01,0xff01) and temps.get(reg)==(256,15):
                    axis=mask>>8;stage=263
                else:stage=None
                if stage and slot==stage+axis//85 and (op==2 or prev and prev[0]==stage):
                    result=(stage,(0 if op==2 else prev[1])|(1<<(axis//85)))
            if op==3 and slot==259 and u==0x1b03 and prev==(256,7):result=(256,15)
            if op==1 and u&0x1ff03==0x1b01:result=temps.get((u>>2)&63)
        if a&(1<<30) and (e>>2)&31==0:return result==(263,15)
        if dest!=63:temps[dest]=result
    return False
def main():
    _,__,bank=inputs();stats=Counter();out=[];sigstats=Counter()
    for f in json.loads((OUT/'draw_validation.json').read_bytes())['frames']:
        old={x['command'] for x in f['draws']}
        old.update(x['cmd'] for x in load('linked_runtime_'+f['sha256'][:12]+'.json')['rows'])
        a=gz('main_'+f['sha256'][:12]+'.json.gz');cam=np.array(f['camera'])
        for cmd,sig,opts,cs,target,legacy in a['rows']:
            if cmd in old:continue
            if not chain(a['programs'][sig]):
                sigstats[sig]+=1;continue
            m=np.array([cs[str(i)] for i in range(256,260)]).T
            proj=np.array([cs[str(i)] for i in range(263,267)]).T
            if np.linalg.norm(proj[:,:3]-cam[:,:3])>.0001:
                stats['other_camera']+=1;continue
            obs=solve(cam,proj@m)
            hits=[]
            for k in set(opts):
                mats,items=bank[k]
                dist=np.linalg.norm(mats[:,:3,3]-obs[:,3],axis=1)
                for idx in np.flatnonzero(dist<.05):
                    c,j,t=items[idx];err=differences(obs,t)
                    if err[1]<.0001:hits.append([c,j,*err])
            stats[(target,len(hits))]+=1
            if len(hits)==1:out.append([f['sha256'],cmd,target,sig,*hits[0]])
    (DEST/'two_stage.json').write_text(json.dumps(out))
    print(stats,len(out),len(set((x[4],x[5]) for x in out)),sigstats.most_common(3))
if __name__=='__main__':main()
