"""Offline BCUS98119 catalogue from existing census reports and staged originals."""
from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import math
import os
import re
import sqlite3
import struct
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports/empire/catalog"
MANIFEST = ROOT / "staging/disc-files/PS3_GAME/USRDIR/cache/oid_manifest.txt"
EMPIRE = ROOT / "staging/EMPIRE/original/EMPIRE.xpp"
CENSUS = ROOT / "reports/v0.2.0/world-census.json"
INDEX = ROOT / "reports/v0.3.1/archive-resource-index.json"
COMPARISON = ROOT / "reports/v0.3.1/disc-installed-archive-comparison.json"
TRACE = ROOT / "reports/v0.3.2/baseline-source-requests.json"
PROBE = ROOT / "reports/v0.2.0/empire-reference-probe.json"
STAGED = {n: ROOT / "staging" / folder / n / "original" / (n + ".xpp")
          for n, folder in [("A16",""), ("A32","v0.3.0"), ("C14","v0.3.2"),
                            ("C15","v0.3.2"), ("C18","v0.3.2")]}
CELL = re.compile(r"^/([ABC]\d+)\.xpp$")
DIRS = ((1,0),(-1,0),(0,1),(0,-1),(1,-1),(-1,1))


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write(path, obj):
    with tempfile.NamedTemporaryFile("w", dir=path.parent, encoding="utf-8", delete=False) as f:
        json.dump(obj, f, indent=2, allow_nan=False)
        f.write("\n")
    os.replace(f.name, path)


def checked_bytes(path, digest):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError(f"Input digest differs from cached reference for {path}")
    return raw


def u32(raw, offset):
    return struct.unpack_from(">I", raw, offset)[0]


def children(raw, offset, names):
    """Return payload-relative offsets reached through both pointer tables."""
    if u32(raw, offset+16) != 0x228:
        raise ValueError("Proxy wrapper marker missing")
    start, count = struct.unpack_from(">2I", raw, offset+32)
    base = names.index("CID_Basic")
    if count > 10000 or start+4*count > len(raw):
        raise ValueError("Invalid pointer table")
    for i in range(count):
        slot = start + i*4
        link = u32(raw, slot)
        addr = u32(raw, link)
        tag = u32(raw, addr)
        oid = u32(raw, addr+12)
        if base+tag >= len(names) or oid >= len(names):
            raise ValueError("Invalid child identity")
        yield dict(slot=slot, link=link, offset=addr, tag=tag, class_candidate=names[base+tag],
                   oid=oid, name=names[oid])


def srt(raw, offset):
    return dict(scale=struct.unpack_from(">3f",raw,offset+64),
                quaternion_candidate=struct.unpack_from(">4f",raw,offset+80),
                translation=struct.unpack_from(">3f",raw,offset+96))


def decode_grid(raw, names, file_base, expected):
    objects = list(children(raw,0,names))
    maps = [o for o in objects if o["name"]=="empire_hexmap" and o["tag"]==0x1a1]
    if len(maps)!=1:
        raise ValueError("Expected one named empire_hexmap")
    warps = {o["name"].upper():dict(**o,**srt(raw,o["offset"])) for o in objects if o["tag"]==0x1d0}
    field = maps[0]["offset"]+0x1f0
    start, count = struct.unpack_from(">2I",raw,field)
    if count!=len(expected) or start+count*32>len(raw):
        raise ValueError("Grid count or bounds mismatch")
    cells, coords, edges = {}, {}, []
    for index in range(count):
        at = start + 32*index
        x,y,z,w,q,r,level,other,regular,tail,oid = struct.unpack_from(">4fhhHHB3sI",raw,at)
        if oid>=len(names) or not all(math.isfinite(t) for t in (x,y,z)) or w!=1 or regular not in (0,1):
            raise ValueError(f"Bad grid entry at {at:#x}")
        n = names[oid].upper()
        if n in cells or n not in expected:
            raise ValueError(f"Unexpected or duplicate grid entry {n}")
        err = None
        if regular:
            err = math.dist((x,y,z),(10500*q,3500*math.sqrt(3)*(q+2*r),600*level))
            if err>.01 or (q,r) in coords:
                raise ValueError(f"Unexpected or duplicate lattice coordinate for {n}")
            coords[q,r] = n
        cells[n] = dict(index=index, oid=oid, file_offset=file_base+at, center=[x,y,z],
                        axial=[q,r] if regular else None, raw_qr=[q,r], elevation_field=level,
                        unknown_22=other, regular=regular, unknown_25=tail.hex(), lattice_error=err,
                        warp=warps.get(n), neighbors=[])
    for (q,r),n in coords.items():
        neighbors=sorted(coords[q+dq,r+dr] for dq,dr in DIRS if (q+dq,r+dr) in coords)
        cells[n]["neighbors"]=neighbors
        edges += [[n,m] for m in neighbors if n<m]
    return dict(schema="ec-grid-v1", payload_file_offset=file_base, root=maps[0],
                descriptor_payload_offset=field, table_payload_offset=start,
                classification="CONFIRMED regular hex lattice. Grid adjacency is geometric only. Warp records are separate.",
                regular_count=len(coords), exceptional_count=count-len(coords), warp_count=len(warps),
                edge_count=len(edges), max_error=max(cells[n]["lattice_error"] for n in coords.values()),
                cells=cells, edges=sorted(edges))


def bridges(raw,names,probe,grid,entries):
    wrappers={w["name"]:w["offset"] for w in probe["resource_wrappers"]}
    root=wrappers["empire_bridges_lod6"]
    objs=list(children(raw,root,names))
    for obj in objs:
        if obj["tag"] not in (0x166,0x168):
            continue
        obj.update(srt(raw,obj["offset"]))
        m=re.fullmatch(r"xfm_drawbridge_lod6_([ABC]\d+)_(down|midway|up)", obj["name"])
        if m:
            center=grid["cells"][m[1]]["center"]
            obj.update(cell=m[1],state=m[2],delta_from_center=[a-b for a,b in zip(obj["translation"],center)])
    start,count=struct.unpack_from(">2I",raw,root+40)
    rows=[]
    for i in range(count):
        pos=start+i*76
        inst,oid=struct.unpack_from(">2I",raw,pos)
        key=names[oid]
        if key not in wrappers or u32(raw,wrappers[key]+28)!=oid:
            raise ValueError("Bridge resource identity mismatch")
        rows.append(dict(record=i,offset=pos,instance_oid=inst,resource_oid=oid,name=key,
                         basis_translation=struct.unpack_from(">12f",raw,pos+20),
                         wrapper_offset=wrappers[key],wrapper_arrays=struct.unpack_from(">4I",raw,wrappers[key]+32)))
    skies={e[1:-4]:{k:v for k,v in wrappers.items() if k.startswith(e[1:-4]+".")} for e in entries if e.startswith("/skybox_")}
    for row in rows:
        actor=u32(raw,row["offset"]+68)>>16
        if actor>=len(objs) or objs[actor]["tag"]!=0x168:
            raise ValueError("Unresolved LOD6 parent")
        row.update(parent_index=actor,parent_name=objs[actor]["name"])
    pairs=[]
    anchors={o["cell"]:o for o in objs if o.get("state")=="down"}
    for a,b in grid["edges"]:
        if a not in anchors or b not in anchors:
            continue
        d1,d2=anchors[a]["delta_from_center"],anchors[b]["delta_from_center"]
        if math.hypot(d1[0]+d2[0],d1[1]+d2[1])<1:
            pairs.append([a,b])
    for cell,anchor in anchors.items():
        obj=next(o for o in objs if o["name"]=="obj_drawbridge_lod6_"+cell)
        anchor["matching_object"]=obj["name"]
        anchor["position_error"]=math.dist(anchor["translation"],obj["translation"])
        anchor["quaternion_error"]=math.dist(anchor["quaternion_candidate"],obj["quaternion_candidate"])
    return dict(paired_neighbors=pairs,bridge_wrapper=root,objects=objs,records=rows,skyboxes=skies,
                scope="Named LOD6 bridge states and proxy links. Neither active draws nor sky selection is established.")


def road_samples(name, package):
    """Follow the *_Hex resource reference and only use indexed, census-listed vertices."""
    import numpy as np
    file=checked_bytes(STAGED[name],package["sha256"])
    raw=file[package["data_offset"]:]
    wrappers=package["identity_wrappers"]
    root=next(w["offset"] for w in wrappers if w["name"].upper()==name)
    start,count,end=struct.unpack_from(">3I",raw,root+40)
    if end!=start+76*count:
        raise ValueError("Unrecognized counted scene")
    by_oid={w["oid"]:w for w in wrappers if w["name"].lower().startswith("hex_")}
    matches=[(i,by_oid[oid]) for i in range(count) if (oid:=u32(raw,start+i*76+4)) in by_oid]
    if len(matches)!=1:
        raise ValueError(f"Ambiguous hex instance in {name}")
    instance,w=matches[0]
    pos=start+instance*76
    matrix=np.array(struct.unpack_from(">12f",raw,pos+20)).reshape(4,3)
    if u32(raw,pos+68)>>16!=65535:
        raise ValueError("Unresolved hex parent")
    stop=min(v["offset"] for v in wrappers if v["offset"]>w["offset"])
    samples={}
    for s in package["static_sections"]:
        if not w["offset"]<=s["record_offset"]<stop:
            continue
        r=s["record_offset"]
        if (s["oid"],s["position_offset"],s["index_offset"],s["vertex_count"])!=tuple(u32(raw,r+i) for i in [0,52,76,84]):
            raise ValueError("Cached mesh and staged record disagree")
        indices=struct.unpack_from(f'>{s["triangle_count"]*3}H',raw,s["index_offset"])
        if max(indices)>=s["vertex_count"]:
            raise ValueError("Invalid triangle index")
        for i in sorted(set(indices)):
            at=s["position_offset"]+(12 if s["split_streams"] else 26)*i
            xyz=struct.unpack_from(">3f",raw,at)
            if not all(s["bounds"][k]-.05<=v<=s["bounds"][k+3]+.05 for k,v in enumerate(xyz)):
                raise ValueError("Vertex outside census bounds")
            samples.setdefault(xyz,(r,i,at))
    vertices=np.array(list(samples))
    controls={"stored_rows":vertices@matrix[:3]+matrix[3],
              "stored_columns":vertices@matrix[:3].T+matrix[3],"no_basis":vertices+matrix[3]}
    # Probe only aligned float triples in the named physics interval, no hull assumption.
    if wrappers[0]["name"]!=name+".merged_phys":
        raise ValueError("First wrapper must be merged_phys")
    with np.errstate(invalid="ignore"):
        f=np.frombuffer(raw[:wrappers[1]["offset"]],dtype=">f4").astype("f8")
        candidate=np.stack((f[:-2],f[1:-1],f[2:]),axis=1)
        mask=((abs(candidate[:,0])>50)&(abs(candidate[:,1])>50)&(abs(candidate[:,0])<8000)
              &(abs(candidate[:,1])<8000)&(abs(candidate[:,2])<1000)
              &((abs(candidate[:,2])>.01)|(candidate[:,2]==0)))
    bins=defaultdict(list)
    for index in np.where(mask)[0]:
        xyz=candidate[index]
        bins[tuple(np.floor(xyz*10).astype(int))].append((int(index*4),xyz))
    hits={}
    for key,xyz in controls.items():
        matches=[]
        for i,p in enumerate(xyz):
            buckets=itertools.product(*(range(k-1,k+2) for k in np.floor(p*10).astype(int)))
            best=min(((math.dist(p,q),off) for slot in buckets for off,q in bins.get(slot,())),default=(1,None))
            if best[0]<.1:
                matches.append(dict(render_sample=i,phys_offset=best[1],distance=best[0]))
        hits[key]=dict(count=len(matches),examples=matches[:6])
    result=dict(sha256=package["sha256"],hex_resource=w["name"],wrapper=w["offset"],scene_record=instance,
                basis_translation=matrix.tolist(),unique_indexed_xyz=len(vertices),
                sample_fields=["section_payload_offset","vertex_index","vertex_payload_offset"],
                samples=list(samples.values()),phys_float_matches=hits)
    return result,controls


def seam(a,b,delta):
    """Near-bisector, distinct one-to-one matches within 0.1 native unit."""
    import numpy as np
    d=np.asarray(delta)
    length=np.linalg.norm(d)
    unit=d/length
    left=np.flatnonzero(np.abs(a@unit-length/2)<.1)
    right=np.flatnonzero(np.abs(b@unit+length/2)<.1)
    distances=np.linalg.norm(a[left,None]-d-b[right][None],axis=-1)
    matches=[]
    seen_a=set()
    seen_b=set()
    for residual,i,j in sorted((float(distances[i,j]),int(left[i]),int(right[j])) for i,j in zip(*np.where(distances<.1))):
        if i not in seen_a and j not in seen_b:
            matches.append([i,j,residual])
            seen_a.add(i)
            seen_b.add(j)
    return matches


def validate(grid,packages):
    import numpy as np
    results,controls={},{}
    for n in STAGED:
        results[n],controls[n]=road_samples(n,packages[n])
    cells=grid["cells"]
    scores={}
    examples={}
    for one,two in (("C14","C15"),("C14","C18"),("C15","C18")):
        pair=f"{one}-{two}"
        center=lambda n:np.asarray(cells[n]["center"])
        delta=center(two)-center(one)
        warp=lambda n:np.asarray(cells[n]["warp"]["translation"])
        for key,a in controls[one].items():
            b=controls[two][key]
            for source,d in [("grid",delta),("warp",warp(two)-warp(one))]:
                for axes in ("xy","yx"):
                    for sign1,sign2 in itertools.product((1,-1),repeat=2):
                        dx,dy=(d[0],d[1]) if axes=="xy" else (d[1],d[0])
                        label=f"{source}/{key}/{sign1:+}{axes[0]},{sign2:+}{axes[1]}"
                        points=seam(a,b,(sign1*dx,sign2*dy,d[2]))
                        scores.setdefault(label,{})[pair]=len(points)
                        if label=="grid/stored_rows/+1x,+1y":
                            examples[pair]=points
    return dict(scope="Static hex road seams and aligned merged_phys float triples. No runtime or hull identification.",
                tolerance=.1,source=results,scorecard=scores,matched_sample_indices_and_residuals=examples)


def catalogue(db,arcs,comparison,grid,packages,trace):
    db.executescript("""
    CREATE TABLE archive(install INTEGER PRIMARY KEY, path, sha256, bytes, version, compression, block_size);
    CREATE TABLE entry(name TEXT PRIMARY KEY,install, path_md5, offset, decoded_bytes, first_block);
    CREATE TABLE cell(cell TEXT PRIMARY KEY, name, sha256, data_offset, x,y,z,q,r,oid,regular);
    CREATE TABLE adjacent(a,b, PRIMARY KEY(a,b));
    CREATE TABLE wrapper(cell,offset,oid,name, PRIMARY KEY(cell,offset));
    CREATE INDEX wrapper_oid ON wrapper(oid,cell);
    CREATE TABLE section(cell,offset,oid,name,owner_candidate,material,position,indices,vertices,triangles, PRIMARY KEY(cell,offset));
    CREATE TABLE request_head(line, entry, offset_in_read, length);
    CREATE VIEW shared_names AS
      SELECT oid,name,count(DISTINCT cell) AS cells FROM wrapper GROUP BY oid,name HAVING cells>1;
    CREATE VIEW common_wrappers AS
      SELECT a.cell AS a,b.cell AS b,count(DISTINCT a.oid) AS shared
      FROM wrapper a JOIN wrapper b ON a.oid=b.oid AND a.cell<b.cell GROUP BY a.cell,b.cell;
    """)
    offset={}
    for i,arc in enumerate(arcs,1):
        prior=next(a for a in comparison["archives"] if a["installed"]==arc["path"])
        h=arc["header"]
        if not prior["identical"] or len(arc["entries"])+1!=h["entry_count"]:
            raise ValueError("Cached archive comparison or entry count mismatch")
        db.execute("INSERT INTO archive VALUES (?,?,?,?,?,?,?)",(i,arc["path"],prior["installed_sha256"],
                   prior["installed_bytes"],h["version"],h["compression"],h["block_size"]))
        for e in arc["entries"]:
            name=e["name"]
            if hashlib.md5(name.upper().encode(),usedforsecurity=False).hexdigest()!=e["stored_md5"]:
                raise ValueError("Path ID mismatch")
            offset[name]=e["offset"]
            db.execute("INSERT INTO entry VALUES (?,?,?,?,?,?)",(name,i,e["stored_md5"],e["offset"],
                        e["decompressed_bytes"],e["first_block"]))
    db.executemany("INSERT INTO adjacent VALUES (?,?)",grid["edges"])
    for n,p in packages.items():
        c=grid["cells"][n]
        if db.execute("SELECT decoded_bytes FROM entry WHERE name=?",(p["entry"],)).fetchone()!=(p["bytes"],):
            raise ValueError("Archive and census sizes differ")
        db.execute("INSERT INTO cell VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                   (n,p["entry"],p["sha256"],p["data_offset"],*c["center"],*(c["axial"] or [None,None]),c["oid"],c["regular"]))
        wraps=p["identity_wrappers"]
        db.executemany("INSERT INTO wrapper VALUES (?,?,?,?)",((n,w["offset"],w["oid"],w["name"])for w in wraps))
        for s in p["static_sections"]:
            owner=max((w["offset"] for w in wraps if w["offset"]<=s["record_offset"]),default=None)
            db.execute("INSERT INTO section VALUES (?,?,?,?,?,?,?,?,?,?)",
                       (n,s["record_offset"],s["oid"],s["name"],owner,s["material_offset"],s["position_offset"],
                        s["index_offset"],s["vertex_count"],s["triangle_count"]))
    for r in trace["absolute_seek_read_requests"]:
        for name in r["overlapping_entries"]:
            at=offset[name]-r["requested_offset"]
            if 0<=at<r["requested_bytes"]:
                db.execute("INSERT INTO request_head VALUES (?,?,?,?)",(r["line"],name,at,r["requested_bytes"]))
    count=lambda table:db.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
    stats={k:count(k) for k in ["entry","cell","wrapper","section","shared_names","adjacent","request_head"]}
    stats["shared_pair_count"]=count("common_wrappers")
    stats["requested_cell_starts"]=[list(t) for t in db.execute(
        "SELECT line,cell FROM request_head JOIN cell ON entry=cell.name ORDER BY line")]
    stats["matched_upper_path_md5"]=len(offset)
    stats["archive_header_counts"]=[len(a["entries"]) for a in arcs]
    stats["duplicate_payload_sha_groups"]=db.execute(
        "SELECT group_concat(cell) FROM cell GROUP BY sha256 HAVING count(*)>1").fetchall()
    stats["integrity_check"]=db.execute("PRAGMA integrity_check").fetchone()[0]
    return stats


def draw_map(grid,lod):
    """Coordinate plot of metadata. Y increases up. Only the 99 axial rows."""
    cells=grid["cells"]
    def xy(n):
        x,y,z=cells[n]["center"]
        return 725+x*.0053, 590-y*.0053
    result=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1030 1100" width="1030" height="1100">',
            '<rect width="1030" height="1100" fill="#101922"/>',
            '<g font-family="Segoe UI, sans-serif" fill="#f4f8fb">',
            '<text x="40" y="49" font-size="28" font-weight="bold">EMPIRE   /   Hex map</text>',
            '<text x="40" y="76" font-size="15">BCUS98119     •     99 regular cells     •     Native +Y up, +X right</text>']
    for n,c in cells.items():
        if not c["regular"]:
            continue
        x,y=xy(n)
        color={"A":"#8adaed","B":"#ffd093","C":"#ace5bc"}[n[0]]
        vertices=" ".join(f"{x+36.2*math.cos(i*math.pi/3):.2f},{y+36.2*math.sin(i*math.pi/3):.2f}" for i in range(6))
        result.append(f'<polygon points="{vertices}" fill="{color}" fill-opacity=".13" stroke="{color}" stroke-width="1.2"/>')
        result.append(f'<text x="{x}" y="{y+5}" font-size="15" font-weight="600" text-anchor="middle" fill="{color}">{n}</text>')
        if c["center"][2]==600:
            result.append(f'<circle cx="{x}" cy="{y+15}" r="2.2" fill="{color}"/>')
    for a,b in lod["paired_neighbors"]:
        x,y=xy(a)
        u,v=xy(b)
        result.append(f'<line x1="{.65*x+.35*u}" y1="{.65*y+.35*v}" x2="{.35*x+.65*u}" y2="{.35*y+.65*v}" stroke="#ff785f" stroke-width="5"/>')
    for i,s in enumerate(["REGULAR HEX GRID","X = 10,500 q","Y = 3,500 √3 (q + 2r)","Dot marks Z = 600","Other cells have Z = 0","","DRAWBRIDGE PAIRS","A6  /  B39","A21  /  C13","B37  /  C3","","EXCLUDED","12 non-grid rows"]):
        color="#ff937f" if 6<=i<=9 else "#e1edf3"
        result.append(f'<text x="822" y="{165+i*25}" fill="{color}" font-size="15">{s}</text>')
    result.extend(['<text x="40" y="1053" font-size="15">Center coordinates from empire_hexmap. Outlines follow the regular lattice.</text>',
                   '<text x="40" y="1076" font-size="15">Red links mark opposed drawbridge anchors. Runtime loading boundaries remain untested.</text>','</g></svg>'])
    return "\n".join(result)


def stamp(path):
    info=path.stat()
    return [info.st_size,info.st_mtime_ns]


def run(force=False):
    OUT.mkdir(parents=True,exist_ok=True)
    cache_path=OUT/"cache.json"
    cache=read(cache_path) if not force and cache_path.is_file() else {}
    def pending(task,inputs,outputs):
        sources=[Path(__file__),*inputs]
        metadata={str(p.relative_to(ROOT)):stamp(p) for p in sources}
        prior=cache.get(task,{})
        fresh=(prior.get("inputs")==metadata and all((OUT/name).is_file() and
               prior.get("outputs",{}).get(name)==stamp(OUT/name) for name in outputs))
        print(task,"cached" if fresh else "rebuilding")
        if not fresh:
            cache[task]={"inputs":metadata,"outputs":{}}
        return not fresh
    def commit(task,outputs):
        cache[task]["outputs"]={name:stamp(OUT/name) for name in outputs}
        write(cache_path,cache)
    grid_files=["grid.json","lod.json","hexmap.svg"]
    if pending("grid",[MANIFEST,EMPIRE,PROBE,INDEX],grid_files):
        probe=read(PROBE)
        raw=checked_bytes(EMPIRE,probe["sha256"])
        if raw[:6]!=b"PACK\0\x08":
            raise ValueError("Expected PACK v8")
        base=u32(raw,40)
        payload=raw[base:]
        names=MANIFEST.read_text(encoding="utf-8-sig").splitlines()
        entries=[e["name"]for a in read(INDEX)["archive_index"]for e in a["entries"]]
        g=decode_grid(payload,names,base,{m[1]for n in entries if (m:=CELL.fullmatch(n))})
        g["empire_sha256"]=probe["sha256"]
        lod=bridges(payload,names,probe,g,entries)
        write(OUT/"grid.json",g)
        write(OUT/"lod.json",lod)
        (OUT/"hexmap.svg").write_text(draw_map(g,lod),encoding="utf-8")
        commit("grid",grid_files)
    else:
        g=read(OUT/"grid.json")
    catalog_files=["resources.sqlite","summary.json"]
    refresh_db=pending("catalogue",[OUT/"grid.json",CENSUS,INDEX,TRACE,COMPARISON],catalog_files)
    refresh_seams=pending("seams",[OUT/"grid.json",CENSUS,*STAGED.values()],["seams.json"])
    if refresh_db or refresh_seams:
        packages={p["entry"][1:-4]:p for p in read(CENSUS)["packages"]}
        if packages.keys()!=g["cells"].keys():
            raise ValueError("Grid and census coverage differ")
    if refresh_db:
        with tempfile.NamedTemporaryFile(dir=OUT,delete=False) as f:
            target=f.name
        db=sqlite3.connect(target)
        try:
            with db:
                stats=catalogue(db,read(INDEX)["archive_index"],read(COMPARISON),g,packages,read(TRACE))
        finally:
            db.close()
        os.replace(target,OUT/"resources.sqlite")
        write(OUT/"summary.json",stats)
        commit("catalogue",catalog_files)
    if refresh_seams:
        report=validate(g,packages)
        write(OUT/"seams.json",report)
        commit("seams",["seams.json"])


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--force",action="store_true",help="Rebuild all outputs and recheck staged input SHA-256 digests")
    run(ap.parse_args().force)

