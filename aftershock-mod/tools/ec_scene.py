"""Decode Empire City proxy hierarchies into per-cell, source-addressed instance manifests.

Column convention. Every mesh matrix maps native XYZ to the sector's frame.
The separate grid center may be applied once for regular cells.
"""
import argparse
from collections import Counter, defaultdict
import gzip
import hashlib
import json
import struct
import numpy as np
from ec_sources import NAMES, ROOT, OUT, checked, census
from ec_materials import layout
from infamous_xpp_textures.xpp import parse_xpp

TABLES = OUT/'cells'
GRID = OUT.parent/'catalog/grid.json'
NULL=0xffff
IDENTITY=np.eye(4)
CLASSES={0x168,0x17d,0x1a6}

def proxy_matrix(values):
    m=IDENTITY.copy()
    m[:3,:3]=np.array(values[:9]).reshape(3,3).T
    m[:3,3]=values[9:]
    return m

def component_matrix(d,o):
    scale=struct.unpack_from('>3f',d,o+64)
    x,y,z,w=struct.unpack_from('>4f',d,o+80)
    if abs(x*x+y*y+z*z+w*w-1)>.001: raise ValueError('Non-unit component quaternion')
    m=IDENTITY.copy()
    m[:3,:3]=np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],
                       [2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],
                       [2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]])*scale
    m[:3,3]=struct.unpack_from('>3f',d,o+96)
    if not np.isfinite(m).all(): raise ValueError('Non-finite component transform')
    return m

def proxy_rows(d,base,end):
    start,n,other,other_n=struct.unpack_from('>4I',d,base+40)
    if not n: return []
    if not (base+72<=start and start+76*n<=end and n<=100000):
        raise ValueError('Proxy array leaves chunk')
    if other_n and other!=start+76*n:
        raise ValueError('Unexpected secondary array')
    rows=[]
    for j in range(n):
        o=start+76*j
        a,b=struct.unpack_from('>II',d,o)
        v=struct.unpack_from('>12f',d,o+20)
        parent=struct.unpack_from('>H',d,o+68)[0]
        if max(a,b)>=len(NAMES) or not np.isfinite(v).all():
            raise ValueError('Invalid proxy record')
        rows.append((o,a,b,parent,proxy_matrix(v)))
    return rows

def u32(d,o):
    return struct.unpack_from('>I',d,o)[0]

def section(d,o,lo,hi):
    w=struct.unpack_from('>24I',d,o)
    mat,pos,att,idx,n,tri=w[2],w[13],w[15],w[19],w[21],w[1]>>16
    if not pos and not idx: return 'no_local_buffers'
    if not (0<n<=65535 and tri and w[1]&3 in (1,3) and not w[3]&65535 and
            pos==w[14] and idx==w[20] and w[16]==(att or 0xffffffff) and
            w[17:19]==(0,0xffffffff) and w[22:]==(0,0) and
            lo<=mat<=hi-48 and lo<=idx<=hi-6*tri and lo<=pos<hi and
            (not att or lo<=att<hi) and u32(d,mat) in (0x15f,0x161)):
        return 'unknown_descriptor'
    shader_id=u32(d,mat+16)
    shader=NAMES[shader_id] if shader_id<len(NAMES) else ''
    fmt=layout(shader,bool(att))
    if not fmt: return 'shader:'+shader
    stride,step,stream,offset=fmt
    uv=(pos if stream=='p' else att)+offset
    if pos+stride*n>hi or uv+(n-1)*step+4>hi: return 'heap_extent'
    xyz=np.ndarray((n,3),dtype='>f4',buffer=d,offset=pos,strides=(stride,4))
    f=np.frombuffer(d,'>u2',3*tri,idx).reshape(-1,3)
    bounds=np.array(struct.unpack_from('>6f',d,o+16))
    if not np.isfinite(bounds).all() or not np.isfinite(xyz).all() or f.max()>=n:
        return 'nonfinite_or_bad_index'
    if np.any(xyz.min(0)<bounds[:3]-.05) or np.any(xyz.max(0)>bounds[3:]+.05):
        return 'bounds_failure'
    repeated=int(np.sum((f[:,0]==f[:,1])|(f[:,1]==f[:,2])|(f[:,0]==f[:,2])))
    return dict(oid=w[0],name=NAMES[w[0]] if w[0]<len(NAMES) else str(w[0]),position=pos,
        stride=stride,vertices=n,indices=idx,triangles=tri,repeated_index_triangles=repeated,
        material=mat,shader=shader,uv=uv,uv_stride=step,flags=w[1]&65535)

def table(d,q,base,end):
    i,n,t,k,_,_,s,l=struct.unpack_from('>8I',d,q+144)
    if not l: return
    if not (n and k and base<=i and i+10*n<=t and t+48*k==s and s+96*l<=end):
        raise ValueError(f'Invalid render ranges at {q:#x}')
    rows=np.frombuffer(d,'>u2',5*n,i).reshape(-1,5)
    matrices=np.frombuffer(d,'>f4',12*k,t).reshape(-1,3,4)
    if not np.isfinite(matrices).all() or rows[:,1].max()>=k or (rows[:,2]&8191).max()>=l:
        raise ValueError('Invalid render index or matrix')
    return i,n,t,k,s,l,rows,matrices

def decode(c,raw,grid):
    p=parse_xpp(raw)
    d=memoryview(raw)[p.data_offset:]
    geo,=[ch for ch in p.chunks if ch.type_tag==0xb800000]
    wrappers={}; nodes={}; tables={}; resources={}; reasons={}; issues=Counter()
    for ch in p.chunks:
        if ch.type_tag!=0x1100000 or ch.size<80:continue
        base=ch.offset
        if u32(d,base+16)!=0x228: continue
        oid=u32(d,base+28)
        if oid>=len(NAMES):continue
        end=base+ch.size
        if oid in wrappers: raise ValueError('Duplicate local proxy OID')
        link,n=struct.unpack_from('>II',d,base+32)
        if n and not (base<=link and link+4*n<=end):raise ValueError('Invalid child list')
        children={}
        for j in range(n):
            ref=u32(d,link+4*j)
            if ref+4>len(d) or not ref:continue
            q=u32(d,ref)
            if not base<=q<=end-112:continue
            cls=u32(d,q)
            children[j]=(q,cls)
            if cls not in CLASSES or q+176>end:continue
            try:tab=table(d,q,base,end)
            except ValueError as e:
                issues[f'{q:#x} {e}']+=1
                continue
            if tab is None:continue
            i,num,t,k,s,l,rows,matrices=tab
            tables[q]=tab
            label=u32(d,q+12)
            nodes[q]=dict(wrapper=base,resource=oid,slot=j,tag=cls,oid=label,
                name=NAMES[label] if label<len(NAMES) else str(label),
                links=i,link_count=num,matrices=t,matrix_count=k,sections=s,section_count=l)
            for off in range(s,s+96*l,96):
                result=section(d,off,geo.offset,geo.offset+geo.size)
                if isinstance(result,str):reasons[off]=result
                else:resources[off]=result
        wrappers[oid]=(base,children,proxy_rows(d,base,end))
    roots=[o for o in wrappers if NAMES[o].casefold()==c.lower()]
    if len(roots)!=1:raise ValueError('No unique root')
    root=roots[0]
    merged=[o for o in wrappers if NAMES[o].lower()==c.lower()+'.merged_geom']
    placed=[]; missing=Counter(); component_cache={}
    def component(oid,j,seen=()):
        if j==NULL:return IDENTITY,False
        if (oid,j) in component_cache:return component_cache[oid,j]
        if j in seen or j not in wrappers[oid][1]:raise ValueError('Bad component parent')
        q,cls=wrappers[oid][1][j]
        parent=struct.unpack_from('>H',d,q+36)[0]
        m,alt=component(oid,parent,seen+(j,))
        name=nodes.get(q,{}).get('name','').upper()
        alt=alt or (name=='BROKEN' or name.endswith('_BROKEN')) or name=='PROXIES'
        result=m@component_matrix(d,q),alt
        component_cache[oid,j]=result
        return result
    def visit(oid,m,path,alt,seen):
        if oid in seen:
            issues['proxy_cycle']+=1;return
        if oid not in wrappers:
            missing[oid]+=1;return
        base,children,entries=wrappers[oid]
        if not entries and not any(q in tables for q,_ in children.values()):
            missing[oid]+=1;return
        for j,(q,cls) in children.items():
            if q not in tables:continue
            local,broken=component(oid,j)
            obj=m@local
            i,num,t,k,s,l,links,mats=tables[q]
            for h,row in enumerate(links):
                ix,packed=int(row[1]),int(row[2])
                off=s+96*(packed&8191)
                if off not in resources:continue
                matrix=IDENTITY.copy()
                matrix[:3]=mats[ix]
                mode='imposter' if resources[off]['shader']=='imposter' else 'alternate' if alt or broken else 'static'
                placed.append([off,path,q,h,ix,mode,(obj@matrix)[:3].reshape(-1).tolist()])
        for j,(o,a,b,parent,f) in enumerate(entries):
            if b not in wrappers:
                missing[b]+=1;continue
            local,broken=component(oid,parent)
            visit(b,m@local@f,path+[j],alt or broken,seen+(oid,))
    visit(root,IDENTITY,[],False,())
    for oid in merged:visit(oid,IDENTITY,[-1],False,())
    rows=wrappers[root][2]
    axes=np.array([x[4][:3,:3] for x in rows]).reshape(-1,3,3)
    gram=axes.transpose(0,2,1)@axes
    norms=np.linalg.norm(axes,axis=1)
    old={x['record_offset'] for x in census()[c]['static_sections']}
    active=Counter(x[0] for x in placed if x[5]=='static')
    stat=dict(root_records=len(rows),proxy_rows=sum(len(v[2]) for v in wrappers.values()),
            root_secondary_count=u32(d,wrappers[root][0]+52),
            nonorthogonal=int(np.any(abs(gram[:,[0,0,1],[1,2,2]])>.001,axis=1).sum()),
            degenerate=int(np.any(norms<1e-5,axis=1).sum()),
            components=len(nodes),links=sum(x['link_count'] for x in nodes.values()),
            matrices=sum(x['matrix_count'] for x in nodes.values()),sections=len(resources),
            unavailable=len(reasons),legacy=len(old),additional=len(resources.keys()-old),legacy_omitted=len(old-resources.keys()),
            reached_sections=len(set(x[0] for x in placed)),static_sections=len(active),
            static_instances=sum(active.values()),alternate=sum(x[5]=='alternate' for x in placed),
            imposter=sum(x[5]=='imposter' for x in placed),unresolved_visits=sum(missing.values()),
            static_triangles=sum(v*resources[o]['triangles'] for o,v in active.items()),
            static_vertices=sum(v*resources[o]['vertices'] for o,v in active.items()))
    return dict(cell=c,payload=p.data_offset,center=grid['center'] if grid['regular'] else None,
        root_wrapper=wrappers[root][0],root_start=u32(d,wrappers[root][0]+40),
        nodes=nodes,sections=resources,instances=placed,unavailable=reasons,
        missing={o:[NAMES[o],n] for o,n in missing.items()},issues=issues,stats=stat)

def path(c):
    return TABLES/(c+'.json.gz')

def read(c):
    with gzip.open(path(c),'rt',encoding='utf8') as f:return json.load(f)

def build(c,grid,force=False):
    raw=checked(c)
    h=hashlib.sha256(raw)
    h.update(json.dumps(grid[c]['center'] if grid[c]['regular'] else None).encode())
    for f in (__file__,ROOT/'tools/ec_materials.py',ROOT/'tools/ec_sources.py'):
        from pathlib import Path
        h.update(Path(f).read_bytes())
    h.update(census()[c]['sha256'].encode())
    if path(c).exists() and not force:
        old=read(c)
        if old['signature']==h.hexdigest():return old
    result=decode(c,raw,grid[c])
    result.update(signature=h.hexdigest(),sha256=census()[c]['sha256'])
    tmp=path(c).with_suffix('.tmp')
    tmp.write_bytes(gzip.compress(json.dumps(result,separators=(',',':'),allow_nan=False).encode(),compresslevel=2,mtime=0))
    tmp.replace(path(c))
    return result

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('cells',nargs='+',help='Names such as A32 C18, or ALL')
    ap.add_argument('--force',action='store_true')
    a=ap.parse_args()
    grid=json.loads(GRID.read_text())['cells']
    cells=list(census()) if a.cells==['ALL'] else a.cells
    TABLES.mkdir(parents=True,exist_ok=True)
    results={};failed={};totals=Counter();skips=Counter()
    for c in cells:
        try:
            obj=build(c,grid,a.force)
        except (ValueError,IndexError,KeyError,struct.error) as e:
            print(c,str(e),flush=True)
            failed[c]=str(e)
            continue
        results[c]=obj['stats']
        totals.update(obj['stats'])
        skips.update(obj['unavailable'].values())
        if len(cells)<10:print(c,obj['stats'],flush=True)
    print(len(results),dict(totals),flush=True)
    out=OUT/('coverage.json' if a.cells==['ALL'] else 'subset.json')
    out.write_text(json.dumps(dict(totals=totals,skipped=skips,by_cell=results,failures=failed),indent=2))
    if failed:raise SystemExit(1)
