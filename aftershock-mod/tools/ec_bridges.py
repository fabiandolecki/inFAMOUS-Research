from ec_shared import *
raw=(ROOT/'staging/EMPIRE/original/EMPIRE.xpp').read_bytes()
p=parse_xpp(raw);d=memoryview(raw)[p.data_offset:]
report=json.loads((OUT.parent/'catalog/proxy.json').read_bytes())
assert hashlib.sha256(raw).hexdigest()==report['sha256']
M.source=lambda c:ROOT/'staging/EMPIRE/original/EMPIRE.xpp'
bank=M.Package('EMPIRE',NAMES)
rows=[]
b=2152864
for j in range(15,29):
    q=u32(d,u32(d,u32(d,b+32)+4*j))
    n=dict(links=u32(d,q+144),matrices=u32(d,q+152),sections=u32(d,q+168))
    assert u32(d,q+148)==u32(d,q+156)==u32(d,q+172)==1
    o,m=link(d,n,0)
    s=section(d,o,0,len(d))
    mat=M.material(d,s['material'],NAMES,0,len(d))
    s.update(label=NAMES[u32(d,q+12)],offset=o,matrix=(comp(d,b,j)@m)[:3].tolist(),texture=M.primary(mat)['texture_oid'])
    s['png']=bank.png(s['texture'])
    rows.append(s)
(DEST/'bridges.json').write_text(json.dumps(dict(payload=p.data_offset,sha256=report['sha256'],rows=rows),indent=2))

