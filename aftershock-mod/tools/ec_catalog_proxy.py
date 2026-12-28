"""Decode EMPIRE's imposter shader mesh set and optional repeated instances."""
import argparse
import json
import math
import os
import re
import struct
import tempfile
from collections import Counter
from pathlib import Path
import numpy as np

if __package__:
    from .ec_catalog import EMPIRE, INDEX, MANIFEST, OUT, PROBE, checked_bytes, children, read, stamp, u32, write
else:
    from ec_catalog import EMPIRE, INDEX, MANIFEST, OUT, PROBE, checked_bytes, children, read, stamp, u32, write


def tables(raw, names):
    root, = [o for o in children(raw,0,names) if o["name"]=="empire_hexmap" and o["tag"]==0x1a1]
    ptr=root["offset"]
    rows={}
    for name,field,size in [("instance",144,10),("matrix",152,48),("section",168,96)]:
        offset,count=struct.unpack_from(">2I",raw,ptr+field)
        if not count or offset+size*count>len(raw):
            raise ValueError(f"Invalid {name} count")
        rows[name]=dict(descriptor=ptr+field,offset=offset,count=count,stride=size)
    return rows


def mesh(raw,at,names):
    w=struct.unpack_from(">24I",raw,at)
    m,vb,ib=w[2],w[13],w[19]
    nv,nt=w[21],w[1]>>16
    if not (nv and nt and w[1]&65535==3 and w[3] in (0x6060000,0x5060000)
            and w[14]==vb and w[20]==ib and w[15:19]==(0,0xffffffff,0,0xffffffff)
            and vb+16*nv<=len(raw) and ib+6*nt<=len(raw)):
        raise ValueError(f"Unrecognized imposter section {at:#x}")
    if not (u32(raw,m)==0x15f and names[u32(raw,m+12)]=="imposter_shader"
            and names[u32(raw,m+16)]=="imposter_prelit" and u32(raw,m+36)==1):
        raise ValueError(f"Unexpected imposter shader {m:#x}")
    params=u32(raw,m+32)
    tex=u32(raw,params)
    if u32(raw,params+8)!=m:
        raise ValueError("Material backlink mismatch")
    cell=re.fullmatch(r"imposter-([ABC]\d+)\.bmp",names[tex])
    if not cell:
        raise ValueError(f"Unexpected texture {names[tex]}")
    xyz=np.ndarray((nv,3),dtype=">f4",buffer=raw,offset=vb,strides=(16,4)).astype("f8")
    uv=np.ndarray((nv,2),dtype=">f2",buffer=raw,offset=vb+12,strides=(16,2)).astype("f8")
    idx=np.frombuffer(raw,dtype=">u2",count=nt*3,offset=ib).reshape(-1,3).astype("i8")
    lo,hi,center=np.array(struct.unpack_from(">9f",raw,at+16)).reshape(3,3)
    if not (np.isfinite(xyz).all() and np.isfinite(center).all() and
            (xyz>=lo).all() and (xyz<=hi).all() and (uv>=0).all() and (uv<=1).all() and idx.max()<nv):
        raise ValueError(f"Bounds, UV or index mismatch {at:#x}")
    slack=float(max((xyz.min(0)-lo).max(),(hi-xyz.max(0)).max()))
    tri=xyz[idx]
    cross=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
    degenerate=int((np.linalg.norm(cross,axis=1)==0).sum())
    row=dict(offset=at,oid=w[0],name=names[w[0]],vertex_count=nv,triangle_count=nt,
             material_offset=m,position_offset=vb,index_offset=ib,format=hex(w[3]),
             texture_oid=tex,texture_name=names[tex],texture_cell=cell[1],center=center.tolist(),
             bounds_min=lo.tolist(),bounds_max=hi.tolist(),bounds_slack=slack,zero_area=degenerate)
    return row,(xyz+center,uv,idx)


def variants(index):
    variants={}
    for i,arc in enumerate(index["archive_index"],1):
        for entry in arc["entries"]:
            m=re.fullmatch(r"/imposter-([ABC]\d+)\(([A-Za-z]+),(on|off)\)\.xpp",entry["name"])
            if m:
                key=f"{m[2]},{m[3]}"
                variants.setdefault(key,dict(install=i,cells=[]))["cells"].append(m[1])
    return variants


def decode(raw,names):
    layout=tables(raw,names)
    mat=layout["matrix"]
    matrices=np.frombuffer(raw,dtype=">f4",offset=mat["offset"],count=mat["count"]*12).reshape(-1,3,4).astype("f8")
    if not np.isfinite(matrices).all() or not (matrices[:,:,:3]==np.eye(3)).all() or matrices[0,:,3].any():
        raise ValueError("Expected identity and translation-only matrices")
    sections=[]
    arrays=[]
    for i in range(layout["section"]["count"]):
        row,buffers=mesh(raw,layout["section"]["offset"]+i*96,names)
        sections.append(row)
        arrays.append(buffers)
    instances=[]
    used=set()
    nv=nt=0
    for i in range(layout["instance"]["count"]):
        off=layout["instance"]["offset"]+10*i
        a,m,s,b,tail=struct.unpack_from(">5H",raw,off)
        if a or b or m>=len(matrices) or s>=len(sections) or (m,s) in used:
            raise ValueError(f"Unexpected instance {i}")
        used.add((m,s))
        r=sections[s]
        name=f'{r["name"].upper()}_s{s:04d}_m{m:02d}_i{i:04d}'
        instances.append(dict(name=name,offset=off,section=s,matrix=m,texture_cell=r["texture_cell"],
                              first_vertex=nv,first_face=nt,vertex_count=r["vertex_count"],
                              triangle_count=r["triangle_count"],unknown_8=tail))
        nv+=r["vertex_count"]
        nt+=r["triangle_count"]
    if any((0,i) not in used for i in range(len(sections))):
        raise ValueError("Missing base instance")
    summary=dict(unique_sections=len(sections),instances=len(instances),translated_instances=len(instances)-len(sections),
                 base_triangles=sum(x["triangle_count"]for x in sections),base_vertices=sum(x["vertex_count"]for x in sections),
                 all_triangles=nt,all_vertices=nv,zero_area_base=sum(x["zero_area"] for x in sections),
                 zero_area_expanded=sum(sections[x["section"]]["zero_area"] for x in instances),
                 non_tight_bounds=[i for i,r in enumerate(sections) if r["bounds_slack"]>0],
                 formats=Counter(x["format"] for x in sections),texture_cells=sorted({x["texture_cell"]for x in sections}))
    return dict(schema="ec-proxy-v1",tables=layout,summary=summary,sections=sections,matrices=matrices.tolist(),
                instances=instances),arrays


def write_obj(file,report,arrays):
    matrices=np.array(report["matrices"])
    file.write("# BCUS98119 EMPIRE imposter_shader. Native XYZ and raw UV. See proxy.json\n")
    for obj in report["instances"]:
        xyz,uv,idx=arrays[obj["section"]]
        mat=matrices[obj["matrix"]]
        verts=xyz@mat[:,:3].T+mat[:,3]
        file.write(f'o {obj["name"]}\n')
        file.writelines("v %.12g %.12g %.12g\n"%tuple(v) for v in verts)
        file.writelines("vt %.10g %.10g\n"%tuple(t) for t in uv)
        file.writelines(f"f {a}/{a} {b}/{b} {c}/{c}\n" for a,b,c in idx+obj["first_vertex"]+1)


def run(force=False):
    OUT.mkdir(parents=True,exist_ok=True)
    cache_path=OUT/"proxy_cache.json"
    inputs=[EMPIRE,INDEX,MANIFEST,PROBE,Path(__file__),Path(__file__).with_name("ec_catalog.py")]
    outputs=[OUT/"proxy.json",OUT/"empire_proxy.obj"]
    status=lambda: {path.name:stamp(path) for path in inputs+outputs if path.is_file()}
    if not force and cache_path.exists() and read(cache_path)==status():
        print("proxy cached")
        return
    digest=read(PROBE)["sha256"]
    raw=checked_bytes(EMPIRE,digest)
    base=u32(raw,40)
    names=MANIFEST.read_text(encoding="utf-8-sig").splitlines()
    report,arrays=decode(raw[base:],names)
    report.update(sha256=digest,payload_file_offset=base,archive_variants=variants(read(INDEX)))
    with tempfile.NamedTemporaryFile(mode="w",encoding="ascii",dir=OUT,delete=False) as f:
        write_obj(f,report,arrays)
    os.replace(f.name,OUT/"empire_proxy.obj")
    write(OUT/"proxy.json",report)
    write(cache_path,status())
    print({k:v if k!="texture_cells" else len(v) for k,v in report["summary"].items()})


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--force",action="store_true",help="Revalidate staged EMPIRE and re-export all objects")
    run(ap.parse_args().force)

