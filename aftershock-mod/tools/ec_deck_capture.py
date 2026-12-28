"""Test exact span, index extent, bounds and placement for missing C18 merged sections."""
from ec_shared import *
from ec_validate import solve
import ec_capture as cap
def main():
    a=read('C18');d=checked('C18')[a['payload']:]
    n=a['nodes']['1063008']
    refs=defaultdict(list);sizes=defaultdict(set)
    for h in range(n['link_count']):
        off,m=link(d,n,h)
        if a['unavailable'].get(str(off))!='no_local_buffers':continue
        refs[off].append((h,m));sizes[(u32(d,off+4)>>16)*6].add(off)
    frames=json.loads((OUT/'draw_validation.json').read_bytes())['frames']
    for f in frames:
        dest=DEST/('deck_'+f['sha256'][:12]+'.json')
        if dest.exists():continue
        path=ROOT/f['source']
        assert cap.digest(path)==f['sha256']
        data=gzip.decompress(path.read_bytes());frame=cap.index_capture(data)
        sets=defaultdict(set)
        for cmd in frame['commands']:
            if cmd['command']!=0x41808 or cmd['argument']:continue
            for k in cmd['memory_refs']:
                p=frame['payloads'][frame['memory_blocks'][k]['data_state']]
                if p['bytes'] not in sizes:continue
                idx=np.frombuffer(data,'>u2',p['bytes']//2,p['capture_offset'])
                nv=int(idx.max())+1
                for off in sizes[p['bytes']]:
                    if u32(d,off+84)==nv:sets[cmd['index']].add((off,k))
        matches=[]
        for cmd,state in cap.draw_states(frame,set(sets)).items():
            reg=state[0];fmt=reg.get(0x1740,0)&0xffff
            if fmt&255!=0x32:continue
            stride=fmt>>8;addr=reg.get(0x1680,0)&0x7fffffff
            if stride<12:continue
            for off,k in sets[cmd]:
                nv=u32(d,off+84)
                lo,hi=np.array(struct.unpack_from('>6f',d,off+16)).reshape(2,3)
                for key_id in frame['commands'][cmd]['memory_refs']:
                    b=frame['memory_blocks'][key_id];p=frame['payloads'][b['data_state']]
                    delta=addr-b['offset']
                    if not 0<=delta<=p['bytes']-(nv-1)*stride-12:continue
                    v=np.ndarray((nv,3),'>f4',data,p['capture_offset']+delta,(stride,4))
                    if not np.isfinite(v).all():continue
                    extent=max(abs(v.min(0)-lo).max(),abs(v.max(0)-hi).max())
                    if extent>.1:continue
                    mat=cap.position_matrix(state);fits=[]
                    if mat:
                        obs=solve(np.array(f['camera']),np.array(mat[1]).T)
                        for h,m in refs[off]:
                            t,e=differences(obs,m)
                            if t<.05 and e<.0001:fits.append([h,t,e])
                    matches.append(dict(cmd=cmd,off=off,name=NAMES[u32(d,off)],error=float(extent),stride=stride,fits=fits))
        dest.write_text(json.dumps(dict(candidates=len(sets),matches=matches)))
        print(len(sets),len(matches),sum(bool(m['fits']) for m in matches),Counter(x['name'] for x in matches).most_common(4),flush=True)
        del frame,data
if __name__=='__main__':main()
