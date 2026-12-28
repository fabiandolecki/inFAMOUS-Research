"""Compare cross-cell stream bytes and material identities against null-buffer rows."""
from ec_shared import *
def material_id(d,m,g):
    mat=M.material(d,m,NAMES,g.offset,g.offset+g.size)
    return (mat['material_oid'],mat['shader_oid'],tuple((s['texture_oid'],s['flags']) for s in mat['slots']))
def main():
    missing=defaultdict(list);donors=defaultdict(list)
    core=core_index(M.Package('core',NAMES))
    for c in json.loads((OUT/'sources.json').read_bytes()):
        a=read(c);raw=checked(c);d=memoryview(raw)[a['payload']:]
        g,=[x for x in parse_xpp(raw).chunks if x.type_tag==0xb800000]
        for off,reason in a['unavailable'].items():
            if reason!='no_local_buffers':continue
            o=int(off);k=key(d,o)
            try:mat=material_id(d,u32(d,o+8),g)
            except ValueError:mat=None
            missing[k].append((c,o,mat,a['center'] is not None))
        for off,s in a['sections'].items():
            o=int(off);k=key(d,o)
            att=u32(d,o+60)
            chunks=[d[s['position']:s['position']+s['stride']*s['vertices']],d[s['indices']:s['indices']+6*s['triangles']]]
            if att:chunks.append(d[att:att+s['vertices']*s['uv_stride']])
            dig=hashlib.sha256(b''.join(chunks)).hexdigest()
            donors[k].append((c,o,material_id(d,s['material'],g),dig))
    rows=[]
    for k,entries in missing.items():
        if not donors[k]:continue
        for c,o,m,reg in entries:
            agree=[(cell,x,h) for cell,x,mat,h in donors[k] if m and mat==m]
            rows.append(dict(cell=c,offset=o,regular=reg,core=len(core.get(k,{})),same=any(t[0]==c for t in donors[k]),streams=len({t[-1] for t in donors[k]}),agree=agree))
    assert len(rows)==1768
    (DEST/'cross.json').write_text(json.dumps(rows))
    print(Counter((x['regular'],x['core'],x['streams']==1,bool(x['agree']),x['same']) for x in rows).most_common(14))
if __name__=='__main__':main()
