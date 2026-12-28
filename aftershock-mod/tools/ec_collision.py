"""Extract native merged_phys polygons and validate edge and tree topology.

Run python tools/ec_collision.py [C18 A16 A32 C14 C15] from the project root.
No archive access. Inputs are staged original XPPs. Requires NumPy.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import struct

import numpy as np

from world_census import ROOT, parse_xpp

MANIFEST = ROOT / 'staging/disc-files/PS3_GAME/USRDIR/cache/oid_manifest.txt'
SOURCES = {key: ROOT / 'staging' / sub / 'original' / f'{key}.xpp'
           for key, sub in [('C18','v0.3.2/C18'), ('A16','A16'), ('A32','v0.3.0/A32'),
                            ('C14','v0.3.2/C14'), ('C15','v0.3.2/C15')]}
REPORT = ROOT / 'reports/empire/collision'
EXPORT = ROOT / 'exports/empire/collision'
EPS = 0.002


def require(condition, error):
    if not condition:
        raise ValueError(error)


def write_json(path, obj):
    path.parent.mkdir(exist_ok=True, parents=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, allow_nan=False,
                               separators=(',', ':')) + '\n', encoding='utf-8')


def names():
    return MANIFEST.read_text(errors='replace').splitlines()


def parse(raw, sector, labels, *, partial=False):
    parsed = parse_xpp(raw, len(raw))
    d = memoryview(raw)[parsed.data_offset:]
    wrappers = [c for c in parsed.chunks if c.type_tag == 0x01100000 and c.size >= 0x250
                and struct.unpack_from('>I', d, c.offset+16)[0] == 0x228
                and (oid := struct.unpack_from('>I', d, c.offset+28)[0]) < len(labels)
                and labels[oid].lower() == (sector + '.merged_phys').lower()]
    require(len(wrappers) == 1, 'Expected one sector merged_phys wrapper')
    c = wrappers[0]
    start, count, _, _, following = struct.unpack_from('>5I', d, c.offset + 0x220)
    end = c.offset + c.size
    # B36 has one record, no following array and immediate vertex data.
    if count==1 and following==0 and start==c.offset+0x250 and start+112<=end:
        following=struct.unpack_from('>I',d,start+16)[0]
    require(start == c.offset + 0x250 and count > 0 and start+112*count == following <= end,
            'Invalid 112-byte record partition')
    records, unsupported = [], []
    cursor = following
    for i in range(count):
        try:
            rec = decode(d, start+112*i, i, cursor, end, labels)
        except ValueError as exc:
            if not partial:
                raise
            unsupported.append(dict(index=i,offset=start+112*i,reason=str(exc)))
            continue
        records.append(rec)
        cursor = rec['array_end']
    require(records, 'No supported records')
    return dict(sector=sector, source_sha256=hashlib.sha256(raw).hexdigest(),
                frame='native sector XYZ, no world offset', payload_file_offset=parsed.data_offset,
                wrapper_offset=c.offset, wrapper_size=c.size, records=records, unsupported=unsupported)


def decode(d, off, index, lower, upper, labels):
    r = struct.unpack_from('>28I', d, off)
    center = np.array(struct.unpack_from('>4f', d, off))
    va, nv, ea, ne, fa, nf, sa, ns, pa, np_, active, pa2, layout, ta, nt = r[4:19]
    oid = r[23]
    require(oid < len(labels) and nv > 0 and 0 < active < 0x8000 and ns > 0 and nt >= 3,
            'Unknown counts or identity')
    require(nf == active+1 and np_ == active+2 and pa == pa2
            and layout == (np_ << 16 | 16) and nt == r[20], 'Descriptor count mismatch')
    require(lower <= va and va + 12*nv == ea and ea + 4*ne == fa
            and (fa + 6*nf + 3) & ~3 == sa and (sa + 28*ns + 15) & ~15 == pa
            and pa + 16*np_ == ta and ta + 6*nt <= upper, 'Array range or stride error')

    def array(offset, rows, width, dtype):
        return np.frombuffer(d, dtype, rows*width, offset).reshape(rows,width).astype(
            float if dtype == '>f4' else int)

    v = array(va,nv,3,'>f4')
    edges = array(ea,ne,2,'>u2')
    desc = array(fa,nf,3,'>u2')
    planes = array(pa,np_,4,'>f4')
    tree = array(ta,nt,3,'>u2')
    require(np.isfinite(v).all() and np.isfinite(planes).all(), 'Nonfinite collision data')
    low, high = v.min(0), v.max(0)
    mid_error = float(np.linalg.norm((low + high)/2 - center[:3]))
    radius_error = float(abs(np.linalg.norm(v-center[:3], axis=1).max() - center[3]))
    require(mid_error <= EPS and radius_error <= EPS, 'Invalid stored center or radius')
    require(desc[0,0] == 0 and desc[-1,0] == ne and np.all(np.diff(desc[:,0]) >= 0)
            and np.all(edges[:,0] < nv) and np.all(desc[:-1,1] < nv)
            and np.all(desc[:-1,2] < ns), 'Invalid face descriptor')
    require(np.max(abs(np.linalg.norm(planes[:active,:3],axis=1)-1)) < 1e-5
            and not planes[active:,:3].any(), 'Plane count mismatch')
    face_ids = np.repeat(np.arange(active),np.diff(desc[:,0]))
    incident = planes[face_ids]
    edge_res = abs((v[edges[:,0]] * incident[:,:3]).sum(1) - incident[:,3])
    anchor_res = abs((v[desc[:-1,1]]*planes[:active,:3]).sum(1) - planes[:active,3])
    distance = float(max(edge_res.max(initial=0),anchor_res.max()))
    require(distance <= EPS, 'Vertex or anchor off stored plane')
    # Each non-sentinel edge arrives at the vertex in this entry.
    valid = np.flatnonzero(edges[:,1] != 0xffff)
    require(not len(valid) or (valid[0] > 0 and np.all(face_ids[valid] == face_ids[valid-1])),
            'Missing first edge sentinel')
    destinations, tags = edges[valid].T
    sources = edges[valid-1,0]
    neighbors = tags & 0x7fff
    owners = face_ids[valid]
    require(np.all(neighbors < active), 'Out of range adjacent face')
    table = Counter(zip(sources,destinations,owners,neighbors,tags>>15))
    require(all(table[(b,a,k,j,h)] == q for (a,b,j,k,h),q in table.items()),
            'Nonreciprocal edge')
    sign = (np.cross(planes[owners,:3],planes[neighbors,:3]) *
            (v[destinations]-v[sources])).sum(1)
    require(np.all(np.where(tags>>15,sign<0,sign>0)), 'Wrong signed dihedral bit')
    require(np.all(tree[:,0] < np_) and tree[:2].tolist() ==
            [[active,65535,65535],[active+1,65535,65535]], 'Invalid plane tree')
    children = tree[:,1:]
    branches = children != 65535
    require(np.all(~branches | (children > np.arange(nt)[:,None])) and
            np.array_equal(np.sort(children[branches]),np.arange(3,nt)), 'Invalid tree branches')
    # No synthetic caps on unsupported faces. Retain raw arrays for every plane.
    vertices = v.tolist()
    faces, ids, omitted, implicit = [], [], [], []
    for j, (a,b) in enumerate(zip(desc[:-1,0],desc[1:,0])):
        polygon = edges[a:b,0].tolist()
        if len(polygon)<3:
            omitted.append([j,'insufficient vertices'])
            continue
        closed = polygon[-1] == polygon[0]
        if closed:
            polygon.pop()
        if len(set(polygon)) != len(polygon):
            omitted.append([j,'multiple loops or repeated vertices'])
            continue
        if not closed:
            implicit.append(j)
        faces.append(polygon)
        ids.append(j)
    # Winding must agree with the independent plane normal, even for open runs.
    if faces:
        indices = np.concatenate(faces)
        starts = np.cumsum([0] + [len(face) for face in faces[:-1]])
        ends = np.roll(starts,-1)-1
        after = np.roll(indices,-1)
        after[ends] = indices[starts]
        areas = np.add.reduceat(np.cross(v[indices],v[after]),starts,axis=0)
        require(((areas*planes[ids,:3]).sum(1) > 0).all(), 'Winding or zero area')
    surfaces = []
    for s in range(ns):
        words = struct.unpack_from('>7I', d, sa+28*s)
        surfaces.append(dict(words=words, name=labels[words[0]] if words[0]<len(labels) else None))
    return dict(index=index, oid=oid, name=labels[oid], offset=off, array_end=ta+6*nt,
                offsets=dict(vertices=va,edges=ea,descriptors=fa,surface_table=sa,planes=pa,tree=ta),
                bounds=[low.tolist(), high.tolist()], center_radius=center.tolist(),
                vertices=vertices, faces=faces, face_ids=ids, surfaces=desc[ids,2].tolist(),
                surface_table=surfaces, implicit_closure=implicit, omitted=omitted,
                planes=planes.tolist(), descriptors=desc.tolist(), edges=edges.tolist(), tree=tree.tolist(),
                stats=dict(vertices=nv, active_planes=active, exported_faces=len(ids), omitted=len(omitted),
                           implicit_closures=len(implicit), tree_nodes=nt, directed_edges=len(valid),
                           negative_dihedral_edges=int((tags>>15).sum()), surface_slots=ns,
                           max_plane_error=distance, max_center_error=mid_error, max_radius_error=radius_error))


def summary(result):
    rows = result['records']
    stats = {key: (max if key.startswith('max_') else sum)(r['stats'][key] for r in rows)
             for key in rows[0]['stats']}
    return dict(sector=result['sector'], source_sha256=result['source_sha256'], records=len(rows),
                rejected_records=len(result['unsupported']), **stats)


def export(result):
    sector = result['sector']
    write_json(EXPORT / (sector + '.json'), result)
    with (EXPORT / (sector + '.obj')).open('w',encoding='utf-8') as fp:
        fp.write('# Raw XYZ. In Blender choose -Y forward and Z up. Units unchanged.\n')
        base = 1
        for r in result['records']:
            safe = re.sub(r'[^A-Za-z0-9_.-]', '_', r['name'])
            fp.write(f"o {sector}_phys_{r['index']:03d}_{safe}\n")
            for x,y,z in r['vertices']:
                fp.write(f'v {x:.9g} {y:.9g} {z:.9g}\n')
            for face in r['faces']:
                fp.write('f ' + ' '.join(str(i+base) for i in face) + '\n')
            base += len(r['vertices'])
    write_json(REPORT / (sector + '.json'), dict(summary=summary(result),unsupported=result['unsupported'],
               records=[{k:r[k] for k in ('index','name','oid','offset','offsets','bounds','stats',
                                           'surface_table','omitted')} for r in result['records']]))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('sectors', nargs='*', help='C18, A16, A32, C14, C15. Defaults to all five.')
    opts = parser.parse_args()
    labels = names()
    for sector in opts.sectors or SOURCES:
        if sector not in SOURCES:
            parser.error(f'Unknown staged sector {sector}')
        result = parse(SOURCES[sector].read_bytes(),sector,labels)
        export(result)
        print(json.dumps(summary(result)))
