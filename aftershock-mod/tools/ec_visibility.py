"""Classify visibility evidence without inferring inactivity from absent draws."""
from ec_shared import *
def load(f):return json.loads((DEST/f).read_bytes())
def gz(f):return json.loads(gzip.decompress((DEST/f).read_bytes()))
def masks(poses,bb,cams):
    center=(bb[:,:3]+bb[:,3:])*.5
    ext=(bb[:,3:]-bb[:,:3])*.5
    xyz=(poses[:,:,:3]@center[:,:,None])[:,:,0]+poses[:,:,3]
    bits=np.zeros(len(poses),'i4')
    for j,cam in enumerate(cams):
        planes=np.stack((cam[3]+cam[0],cam[3]-cam[0],cam[3]+cam[1],cam[3]-cam[1],cam[3]))
        radius=np.sum(abs(planes[:,:3]@poses[:,:,:3])*ext[:,None,:],2)
        bits|=np.all((xyz@planes[:,:3].T+planes[:,3]+radius)>=-.1,1).astype('i4')<<j
    return bits
def main():
    sel=gz('placement.json.gz');ref=read('C18')['center']
    frames=json.loads((OUT/'draw_validation.json').read_bytes())['frames']
    cams=np.array([f['camera'] for f in frames]);captured=defaultdict(list)
    for j,f in enumerate(frames):
        for x in load('linked_runtime_'+f['sha256'][:12]+'.json')['rows']:
            for tag,i,*_ in x['fits']:
                if tag.endswith('-linked'):captured[tag.split('-')[0]].append((j,i))
    out={};stats=Counter();examples=defaultdict(Counter);flags=defaultdict(Counter)
    for c,groups in sel.items():
        a=read(c);d=checked(c)[a['payload']:];w=gz('linked/'+c+'.json.gz');rows=w['instances']
        bb=np.array([struct.unpack_from('>6f',d,i[0]+16) for i in rows])
        if not len(rows):continue
        poses=np.array([r[-1] for r in rows]).reshape(-1,3,4)
        poses[:,:,3]+=np.array(a['center'])-ref
        bits=masks(poses,bb,cams)
        for j,i in captured[c]:stats['draws']+=1;stats['draw_outside']+=int(not bits[i]&(1<<j))
        codes=[];review=set(groups['Review']);seen=set(groups.get('Captured',[]))
        for i,(o,path,q,h,ix,mode,t) in enumerate(rows):
            s=w['sections'][str(o)];n=a['nodes'][str(q)]
            x=struct.unpack_from('>5H',d,n['links']+10*h)
            code=(x[0],x[2]>>13,x[3]>>8,x[4]>>8)
            codes.append([int(bits[i]),*code])
            kind='draw' if i in seen else 'review' if i in review else mode
            for j,v in enumerate([*code,s['flags']]):flags[kind+str(j)][v]+=1
            if i not in review:continue
            stats['review']+=1
            stats['outside' if not bits[i] else 'intersect']+=1
            examples['word0_'+str(code[0])][s['name']]+=1
            examples['packed_'+str(code[1])][s['name']]+=1
            examples['flags_'+str(s['flags'])][s['name']]+=1
        out[c]=codes
    (DEST/'visibility_codes.json.gz').write_bytes(gzip.compress(json.dumps(out).encode(),1))
    (DEST/'visibility_stats.json').write_text(json.dumps(dict(stats=stats,flags=flags,examples={k:v.most_common(10) for k,v in examples.items()}),indent=1))
    print(stats)
    for k in ('review','draw'):print(k,[flags[k+str(j)].most_common(5) for j in range(5)])
    print([(k,v.most_common(3)) for k,v in examples.items() if k.startswith(('word','packed'))][:10])
if __name__=='__main__':main()
