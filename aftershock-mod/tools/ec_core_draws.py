from pathlib import Path
"""Exact core buffer spans and independent anchor-based placement tests."""
from ec_shared import *
import ec_capture as cap

from ec_validate import solve
from types import SimpleNamespace

def spans(buf,frame,sections,raw,data):
    by_hash=defaultdict(list)
    base=data['core_payload']
    for s in sections:
        off=base+s.index_offset
        ix=raw[off:off+s.triangle_count*6]
        size=int(np.frombuffer(ix,'>u2').max())*s.stride+12
        start=base+s.position_offset
        by_hash[hashlib.sha256(ix).hexdigest()].append((s,raw[start:start+size],ix))
    addr=None;matches=defaultdict(list)
    for cmd in frame['commands']:
        if cmd['command']==0x41680:addr=cmd['argument']&0x7fffffff
        if cmd['command']!=0x41808 or cmd['argument'] or addr is None:continue
        blocks=[frame['memory_blocks'][k] for k in cmd['memory_refs']]
        for block in blocks:
            for s,pos,ix in by_hash.get(frame['payloads'][block['data_state']]['sha256'],()):
                for b in blocks:
                    pay=frame['payloads'][b['data_state']];delta=addr-b['offset']
                    if 0<=delta<=pay['bytes']-len(pos) and buf.startswith(pos,pay['capture_offset']+delta):
                        matches[cmd['index']].append((s,pos,ix,s.stride,addr))
                        break
    return matches

def main(linked=False):
    data=json.loads(gzip.decompress((DEST/'shared.json.gz').read_bytes()))
    raw=(ROOT/'exports/empire/materials/core.xpp').read_bytes()
    assert hashlib.sha256(raw).hexdigest()==data['sha256']
    station=json.loads((DEST/'stations.json').read_bytes())
    data['bank'].update({o:dict(s,offset=int(o)) for o,s in station['bank'].items()})
    sections=[SimpleNamespace(record_offset=s['offset'],index_offset=s['indices'],triangle_count=s['triangles'],position_offset=s['position'],vertex_count=s['vertices'],stride=s['stride']) for s in data['bank'].values()]
    poses=defaultdict(list)
    center=np.array(read('C18')['center'])
    for c,rows in data['cells'].items():
        shift=np.array(read(c)['center'])-center
        for j,row in enumerate(rows):
            m=affine(row);m[:3,3]+=shift
            poses[row[1]].append((c,j,m))
    for tag,st in station['stations'].items():
        shift=np.array(read(tag.split('_')[0])['center'])-center
        for j,row in enumerate(st['rows']):
            m=affine(row);m[:3,3]+=shift
            poses[row[2]].append((tag,j,m))
    if linked:
        for file in sorted((DEST/'linked').glob('*.json.gz')):
            a=json.loads(gzip.decompress(file.read_bytes()));c=a['cell']
            shift=np.array(read(c)['center'])-center
            for j,row in enumerate(a['instances']):
                s=a['sections'][str(row[0])]
                key=s['hash']
                if key not in poses:
                    sections.append(SimpleNamespace(record_offset=key,index_offset=s['indices'],triangle_count=s['triangles'],position_offset=s['position'],vertex_count=s['vertices'],stride=s['stride']))
                m=affine(row);m[:3,3]+=shift
                poses[key].append((c+'-linked',j,m))
    bank={k:(np.stack([i[-1] for i in v]),v) for k,v in poses.items()}
    frames=json.loads((OUT/'draw_validation.json').read_bytes())['frames']
    for f in frames:
        path=ROOT/f['source']
        target=DEST/(('linked_runtime_' if linked else 'station_runtime_')+f['sha256'][:12]+'.json')
        if target.exists() and target.stat().st_mtime>max(Path(__file__).stat().st_mtime,(DEST/'stations.json').stat().st_mtime):continue
        assert cap.digest(path)==f['sha256']
        buf=gzip.decompress(path.read_bytes())
        frame=cap.index_capture(buf)
        matches=spans(buf,frame,sections,raw,data)
        states=cap.draw_states(frame,set(matches))
        rows=[]
        for cmd,options in matches.items():
            if cmd not in states:continue
            regs=states[cmd][0];st=cap.state_summary(regs)
            if st['targets']!=19 or st['viewport_x']>>16!=1280 or st['viewport_y']>>16!=720:continue
            m=cap.position_matrix(states[cmd])
            if not m:continue
            obs=solve(np.array(f['camera']),np.array(m[1]).T)
            fits=[];valid=[]
            for sec,_,__,stride,address in options:
                if regs.get(0x1680,0)&0x7fffffff!=address or regs.get(0x1740,0)&0xffff!=stride*256+0x32:continue
                k=sec.record_offset;valid.append(k)
                mats,v=bank[k]
                dist=np.linalg.norm(mats[:,:3,3]-obs[:,3],axis=1)
                for i in np.flatnonzero(dist<.05):
                    c,j,t=v[i];err=differences(obs,t)
                    if err[1]<.0001:fits.append([c,j,*err])
            if valid:rows.append(dict(cmd=cmd,sections=valid,fits=fits,observed=obs.tolist()))
        target.write_text(json.dumps(dict(sha=f['sha256'],rows=rows,checked=len(sections))))
        print(len(rows),Counter(len(x['fits']) for x in rows),flush=True)
        del frame,buf,states
if __name__=='__main__':main('--linked' in __import__('sys').argv)



