"""Compare scene transforms with independently decoded collision points and faces."""
from collections import defaultdict
import json
import struct

import numpy as np

from ec_collision import SOURCES, REPORT, names, parse, require, write_json
from native_scene import parse_records
from world_census import find_mesh_sections

ID = 19036
RADIUS = .01
GRID = 256


def transforms(local, record):
    basis = np.array(record.basis).reshape(3,3)
    return {'stored_row': local @ basis + record.translation,
            'transposed_row': local @ basis.T + record.translation,
            'translation_only': local + record.translation, 'raw': local}


def transfer(model, records, physics):
    """Choose candidate by minimax ordered vertex error, without fitting the test set."""
    candidates = [(r['index'],np.asarray(r['vertices'])) for r in physics
                  if r['oid']==ID and len(r['vertices'])==len(model)]
    result = []
    for rec in records:
        if rec.resource_oid != ID:
            continue
        scores = {}
        for key, vertices in transforms(model,rec).items():
            matches = sorted((float(np.linalg.norm(vertices-cloud,axis=1).max()),idx)
                             for idx,cloud in candidates)
            scores[key] = dict(best_max_distance=matches[0][0], best_record=matches[0][1],
                               second_max_distance=matches[1][0] if len(matches)>1 else None)
        result.append(dict(scene=rec.index,instance_oid=rec.instance_oid,scores=scores))
    return result


class SurfaceTest:
    """Collision coincidence tests on explicitly closed native n-gons only."""

    def __init__(self,physics):
        points, planes, polygons, low, high, owners = [], [], [], [], [], []
        grid = defaultdict(list)
        for r in physics:
            v = np.array(r['vertices'])
            points.extend(v)
            implicit = set(r['implicit_closure'])
            for face, idx in zip(r['faces'], r['face_ids']):
                if idx in implicit:
                    continue
                poly = v[face]
                a,b = poly.min(0)-RADIUS, poly.max(0)+RADIUS
                start,end = np.floor(a[:2]/GRID).astype(int), np.floor(b[:2]/GRID).astype(int)
                for i in range(start[0],end[0]+1):
                    for j in range(start[1],end[1]+1):
                        grid[i,j].append(len(planes))
                planes.append(r['planes'][idx])
                polygons.append(poly)
                low.append(a)
                high.append(b)
                owners.append((r['index'],idx))
        self.points = np.array(sorted(points,key=lambda x:x[0]))
        self.planes,self.polygons,self.owners = np.array(planes),polygons,owners
        self.low,self.high = np.array(low),np.array(high)
        self.grid = {k:np.asarray(ids) for k,ids in grid.items()}

    def coincident(self, verts):
        x = self.points[:,0]
        starts = x.searchsorted(verts[:,0]-RADIUS)
        ends = x.searchsorted(verts[:,0]+RADIUS,side='right')
        hits = []
        for i in np.flatnonzero(starts<ends):
            cloud = self.points[starts[i]:ends[i]]
            distance = np.linalg.norm(cloud-verts[i],axis=1).min()
            if distance <= RADIUS:
                hits.append((int(i),float(distance)))
        return hits

    def inside(self, point, k):
        # Odd/even crossings on the dominant-axis projection, including 3D edges.
        poly = self.polygons[k]
        u = poly-point
        segment = np.roll(poly,-1,axis=0)-poly
        t = np.clip(-(u*segment).sum(1)/np.maximum((segment**2).sum(1),1e-18),0,1)
        if np.linalg.norm(u+t[:,None]*segment,axis=1).min() <= RADIUS:
            return True
        x,y = np.delete(u,np.argmax(abs(self.planes[k,:3])),axis=1).T
        xx,yy = np.roll(x,-1),np.roll(y,-1)
        mask = (y>0) != (yy>0)
        cross = x[mask]-y[mask]*(xx-x)[mask]/(yy-y)[mask]
        return bool((cross>0).sum()%2)

    def measure(self, verts):
        hits = self.coincident(verts)
        supported = []
        bins = defaultdict(list)
        for i,cell in enumerate(np.floor(verts[:,:2]/GRID).astype(int)):
            bins[tuple(cell)].append(i)
        for cell,indices in bins.items():
            if cell not in self.grid:
                continue
            candidates = self.grid[cell]
            low,high = self.low[candidates], self.high[candidates]
            for i in indices:
                p = verts[i]
                ids = candidates[np.all((low<=p)&(p<=high),axis=1)]
                planes = self.planes[ids]
                distances = abs(planes[:,:3] @ p - planes[:,3])
                for j in np.argsort(distances):
                    if distances[j] > RADIUS:
                        break
                    if self.inside(p,ids[j]):
                        supported.append((i, *self.owners[ids[j]],float(distances[j])))
                        break
        return dict(vertex_hits=len(hits), closed_face_hits=len(supported),
                    max_vertex_hit_error=max((d for i,d in hits),default=None),
                    first_face_examples=supported[:6])


def visual(raw, parsed, labels, sector, scene, physics):
    d = memoryview(raw)[parsed.data_offset:]
    sections = list(find_mesh_sections(raw,parsed))
    test = SurfaceTest(physics)
    for c in parsed.chunks:
        if c.type_tag != 0x01100000 or c.size<32:
            continue
        oid = struct.unpack_from('>I', d,c.offset+28)[0]
        if oid>=len(labels):
            continue
        name = labels[oid]
        sec = [s for s in sections if c.offset<=s.record_offset<c.offset+c.size]
        if not sec:
            continue
        clouds = [np.ndarray((s.vertex_count,3),'>f4',d,offset=s.position_offset,
                            strides=(12 if s.split_streams else 26,4)).astype(float) for s in sec]
        local = np.unique(np.vstack(clouds), axis=0)
        info = dict(wrapper=name, wrapper_offset=c.offset, section_count=len(sec),
                    unique_positions=len(local))
        if name.lower() == (sector+'.merged_geom').lower():
            yield dict(**info, scene=None, scores={'raw':test.measure(local)})
        for rec in scene:
            if rec.resource_oid != oid:
                continue
            scores = {key:test.measure(verts) for key,verts in transforms(local,rec).items()}
            yield dict(**info, scene=rec.index, scores=scores)


def run():
    labels = names()
    anchor = SOURCES['A16'].read_bytes()
    _, records = parse_records(anchor,labels,'A16')
    seed = records[1579]
    source = parse(anchor,'A16',labels)['records'][248]
    require(source['oid']==seed.resource_oid==ID,'Wrong anchor')
    model = (np.array(source['vertices'])-seed.translation) @ np.linalg.inv(
        np.array(seed.basis).reshape(3,3))
    result = dict(template=dict(sector='A16',scene=1579,physics=248,oid=ID,local=model.tolist()),
                  tolerance=RADIUS,sectors={})
    for sector,path in SOURCES.items():
        raw = path.read_bytes()
        parsed,records = parse_records(raw,labels,sector)
        collision = parse(raw,sector,labels)
        physics = collision['records']
        matches = transfer(model,records,physics)
        visual_matches = list(visual(raw,parsed,labels,sector,records,physics))
        selected = [r for r in matches if sector!='A16' or r['scene']!=1579]
        counts = {method:sum(o['scores'][method]['best_max_distance']<=RADIUS for o in selected)
                  for method in matches[0]['scores']} if selected else {}
        best = [o['scores']['stored_row'] for o in selected]
        summary = dict(held_out=len(selected), pass_counts=counts,
                       distinct_best=len(set(z['best_record'] for z in best)),
                       max_row_error=max((z['best_max_distance'] for z in best),default=None))
        result['sectors'][sector] = dict(source_sha256=collision['source_sha256'],summary=summary,
                                         template_matches=matches, visual=visual_matches)
        print(sector,json.dumps(summary))
        for row in visual_matches:
            if row['unique_positions']>300:
                print(row['wrapper'],row['scene'],row['unique_positions'],
                      [(s['vertex_hits'],s['closed_face_hits']) for s in row['scores'].values()])
    write_json(REPORT/'alignment.json',result)


if __name__ == '__main__':
    run()
