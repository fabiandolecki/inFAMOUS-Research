"""PPC 0x113b54 mesh selector, plus conservative gate classification."""
from ec_visibility import *
def link_pass(word,a,b,cap,seed,mask,level,offset=0):
    selector=(word>>11)&15
    if selector==2:selector=14
    z=(seed+offset)&255
    threshold=(min(a,b)*z+max(a,b)*(256-z))>>8
    return not word&32768 and (not selector or bool(selector&mask)) and ((b<a)!= (threshold<=level and z<=cap))
def gate_kind(word,a,b,cap):
    if word&32768:return 'forced_off'
    if word&0x7800:return 'mask'
    if a==b==0 and cap==255:return 'unconditional'
    return 'threshold'
def main():
    codes={};overall=Counter();observed=Counter();limits={};pairs=Counter()
    classes=gz('review_class.json.gz');evidence=load('two_stage.json')
    for c in classes:
        a=read(c);d=checked(c)[a['payload']:];w=gz('linked/'+c+'.json.gz')
        vals=[];draws={x[5] for x in evidence if x[4]==c}
        legal=np.ones((256,256),bool);levels=np.arange(256)[:,None];offsets=np.arange(256)[None,:]
        constrained=0;thresholds=[]
        for j,(o,path,q,h,ix,mode,t) in enumerate(w['instances']):
            l=a['nodes'][str(q)]['links']+h*10
            word=struct.unpack_from('>H',d,l)[0];u,v,cap,z=d[l+6:l+10]
            kind=gate_kind(word,u,v,cap)
            vals.append([word,u,v,cap,z])
            if str(j) in classes[c]:overall[kind]+=1
            if j not in draws:continue
            observed[kind]+=1
            if path==[-1] and kind!='unconditional':
                k=(offsets+z)&255
                need=(min(u,v)*k+max(u,v)*(256-k))>>8
                legal&=((levels>=need)&(k<=cap))!=(v<u)
                constrained+=1
                if not v<u:thresholds.append(int(need[0,0]))
            if word&0x7800:
                pairs[(word,u,v,cap)]+=1
        codes[c]=vals
        if constrained:
            ys,xs=np.where(legal)
            limits[c]=dict(links=constrained,solutions=len(xs),offsets=len(set(xs)),min_level=int(min(ys)) if len(ys) else None,zero_offset_min=max(thresholds,default=None) if legal[:,0].any() else None)
    (DEST/'gate_bytes.json.gz').write_bytes(gzip.compress(json.dumps(codes).encode(),1))
    result=dict(review=overall,observed=observed,merged=limits,observed_masks={str(k):v for k,v in pairs.items()})
    (DEST/'gate_results.json').write_text(json.dumps(result,indent=1))
    print(result)
if __name__=='__main__':main()
