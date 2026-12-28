"""Locate embedded polygon records in non-sector resource wrappers and test local alignment."""
from collections import Counter
import json
import struct

import numpy as np

from ec_collision import SOURCES, REPORT, EXPORT, names, decode, require, write_json
from ec_collision_alignment import SurfaceTest, RADIUS
from native_scene import parse_records
from world_census import find_mesh_sections


def embedded(raw,sector,labels):
    parsed,scene = parse_records(raw,labels,sector)
    d = memoryview(raw)[parsed.data_offset:]
    sections = list(find_mesh_sections(raw,parsed))
    for c in parsed.chunks:
        if c.type_tag!=0x01100000 or c.size<112:
            continue
        start,end = c.offset,c.offset+c.size
        words=np.frombuffer(d,'>u4',c.size//4,start)
        oid=int(words[7])
        if words[4]!=0x228 or oid>=len(labels) or labels[oid].lower()==sector.lower()+'.merged_phys':
            continue
        # Discovery filter only. A same-wrapper pointer/count and all native
        # topology, plane, bounds, array and tree validations are also required.
        candidates=np.flatnonzero((words[12:-16]==words[15:-13]) &
                                  (words[13:-15]==words[14:-14]+2) &
                                  ((words[16:-12]&65535)==16) &
                                  (words[18:-10]==words[20:-8]) & (words[5:-23]>0))
        if not len(candidates):
            continue
        offsets=[start+4*int(k) for k in candidates]
        pointers=[]
        for off in offsets:
            for p in np.flatnonzero(words[:-1]==off):
                count=int(words[p+1])
                if 0<count<=len(offsets):
                    pointers.append(dict(at=start+4*int(p), first=off, count=count))
        covered=sorted(p['first']+112*i for p in pointers for i in range(p['count']))
        require(covered==offsets,'Embedded array partition mismatch')
        records=[decode(d,off,i,start,end,labels) for i,off in enumerate(offsets)]
        sec=[s for s in sections if start<=s.record_offset<end]
        overlap=None
        if sec:
            clouds=[np.ndarray((s.vertex_count,3),'>f4',d,offset=s.position_offset,
                               strides=(12 if s.split_streams else 26,4)).astype(float) for s in sec]
            vertices=np.unique(np.vstack(clouds),axis=0)
            test=SurfaceTest(records)
            overlap=dict(unique_positions=len(vertices),**test.measure(vertices))
        yield dict(wrapper=labels[oid],oid=oid,wrapper_offset=start,pointers=pointers,
                   scene_candidates=[s.index for s in scene if s.resource_oid==oid],
                   local_overlap=overlap,records=records)


def run():
    labels=names()
    for sector,path in SOURCES.items():
        wrappers=list(embedded(path.read_bytes(),sector,labels))
        write_json(EXPORT/(sector+'_embedded.json'),
                   dict(sector=sector,frame='resource local, variants not selected', wrappers=wrappers))
        stats=Counter(wrappers=len(wrappers))
        for group in wrappers:
            stats['arrays']+=len(group['pointers'])
            for r in group['records']:
                stats['records']+=1
                stats['faces']+=len(r['faces'])
                for k in list(r):
                    if k not in ('offset','index','oid','name','offsets','stats','bounds'):
                        del r[k]
        write_json(REPORT/(sector+'_embedded.json'),
                   dict(summary=stats,sector=sector,tolerance=RADIUS,wrappers=wrappers))
        print(sector,stats)
        for group in wrappers:
            if group['wrapper'] in ('WF_BFP_G_1001','WF_BFP_G_A_0002_SAW','WF_BFP_EDGE_B_JKB'):
                print(group['wrapper'], group['local_overlap'])


if __name__=='__main__':
    run()
