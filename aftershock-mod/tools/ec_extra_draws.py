"""Cache only exact ILNK buffer draws and executed shader data absent from prior evidence."""
from ec_core_draws import *
from ec_visibility import load,gz
def program(state):
    regs,constants,prog=state
    start=regs.get(0x1ea0,0);rows=[]
    for i in range(start,start+512):
        w=[prog.get(i*4+j) for j in range(4)]
        if None in w:break
        rows.append(w)
        if w[3]&1:break
    return rows
def inputs():
    raw=(M.EXP/'core.xpp').read_bytes()
    assert hashlib.sha256(raw).hexdigest()==M.CORE_SHA
    bank={};poses=defaultdict(list);ref=read('C18')['center']
    for path in sorted((DEST/'linked').glob('*.gz')):
        a=json.loads(gzip.decompress(path.read_bytes()));c=a['cell']
        shift=np.array(read(c)['center'])-ref
        for j,row in enumerate(a['instances']):
            s=a['sections'][str(row[0])];k=s['hash']
            if k not in bank:
                bank[k]=SimpleNamespace(record_offset=k,index_offset=s['indices'],triangle_count=s['triangles'],position_offset=s['position'],vertex_count=s['vertices'],stride=s['stride'])
            m=affine(row);m[:3,3]+=shift
            poses[k].append((c,j,m))
    return raw,list(bank.values()),{k:(np.stack([i[-1] for i in v]),v) for k,v in poses.items()}
def build(f,raw,sections):
    path=ROOT/f['source'];dest=DEST/('main_'+f['sha256'][:12]+'.json.gz')
    if dest.exists():return
    assert cap.digest(path)==f['sha256']
    buf=gzip.decompress(path.read_bytes());frame=cap.index_capture(buf)
    matches=spans(buf,frame,sections,raw,dict(core_payload=parse_xpp(raw).data_offset))
    states=cap.draw_states(frame,set(matches));rows=[];programs={}
    for cmd,opts in matches.items():
        if cmd not in states:continue
        state=states[cmd];regs,cs,_=state;st=cap.state_summary(regs)
        if st['targets'] not in (19,23,1) or st['viewport_x']>>16!=1280 or st['viewport_y']>>16!=720:continue
        valid=[]
        for sec,_,ix,stride,addr in opts:
            if regs.get(0x1680,0)&0x7fffffff!=addr or regs.get(0x1740,0)&0xffff!=stride*256+0x32:continue
            for key in frame['commands'][cmd]['memory_refs']:
                b=frame['memory_blocks'][key];p=frame['payloads'][b['data_state']]
                if b['offset']==regs.get(0x181c) and len(ix)==p['bytes'] and buf.startswith(ix,p['capture_offset']):
                    valid.append(sec.record_offset);break
        if not valid:continue
        prog=program(state);sig=hashlib.sha256(str(prog).encode()).hexdigest()[:16];programs[sig]=prog
        slots={(w[1]>>12)&1023 for w in prog}
        values={j:[cs[j*4+k] for k in range(4)] for j in slots if all(j*4+k in cs for k in range(4))}
        rows.append([cmd,sig,valid,values,st['targets'],bool(cap.position_matrix(state))])
    dest.write_bytes(gzip.compress(json.dumps(dict(rows=rows,programs=programs)).encode(),1))
if __name__=='__main__':
    raw,sections,poses=inputs()
    for f in json.loads((OUT/'draw_validation.json').read_bytes())['frames']:
        build(f,raw,sections)
