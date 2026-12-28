"""Parse the documented C18 merged_phys fixed-size hull record array."""
import argparse
import json
import math
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'vendor/infamous-xpp-textures/src'))
from infamous_xpp_textures.xpp import parse_xpp

RECORD_SIZE = 112
RECORDS_AT = 0x250
RECORD_COUNT_AT = 0x220
PHYS_CHUNK_SIZE = 0x103800

def parse(raw):
    xpp = parse_xpp(raw, len(raw)); base = xpp.data_offset
    chunk = next((c for c in xpp.chunks if c.type_tag == 0x01100000 and
                  c.offset == 0 and c.size == PHYS_CHUNK_SIZE), None)
    if chunk is None:
        raise ValueError('documented merged_phys chunk not found')
    records_at, count = struct.unpack_from('>II', raw, base + RECORD_COUNT_AT)
    if records_at != RECORDS_AT or count != 106:
        raise ValueError('documented record pointer/count mismatch')
    hulls = []
    for index in range(count):
        off = base + records_at + index * RECORD_SIZE
        r = struct.unpack_from('>28I', raw, off)
        vertex_at, vertex_count, plane_at, plane_count, oid = r[4], r[5], r[12], r[14], r[23]
        # Some early records use another representation; leave them opaque instead of guessing.
        if not (0 < vertex_count <= 4096 and 0 < plane_count <= 4096 and
                vertex_at + vertex_count*12 <= chunk.size and plane_at + plane_count*16 <= chunk.size):
            hulls.append(dict(index=index, oid=oid, status='unsupported-record-layout'))
            continue
        verts = [struct.unpack_from('>3f', raw, base+vertex_at+i*12) for i in range(vertex_count)]
        planes = [struct.unpack_from('>4f', raw, base+plane_at+i*16) for i in range(plane_count)]
        if not all(math.isfinite(v) for p in verts for v in p): raise ValueError('nonfinite vertex')
        active = [p for p in planes if math.hypot(*p[:3]) > 0.5]
        top = [p for p in active if abs(p[2]) >= 0.98]
        # Report a conservative XY bounding rectangle only when the top plane supports vertices.
        topareas=[]
        for nx,ny,nz,d in top:
            support=[v for v in verts if abs(nx*v[0]+ny*v[1]+nz*v[2]-d)<0.01]
            if len(support)>=3:
                xs=[v[0] for v in support]; ys=[v[1] for v in support]
                topareas.append((max(xs)-min(xs))*(max(ys)-min(ys)))
        hulls.append(dict(index=index, oid=oid, vertex_offset=vertex_at, vertex_count=vertex_count,
                          plane_offset=plane_at, plane_count=plane_count,
                          bounds=[[min(v[a] for v in verts) for a in range(3)],
                                  [max(v[a] for v in verts) for a in range(3)]],
                          flat_top_xy_bbox_area=max(topareas, default=0.0)))
    return hulls

if __name__ == '__main__':
    ap=argparse.ArgumentParser(); ap.add_argument('file',type=Path); ap.add_argument('--json',type=Path)
    a=ap.parse_args(); out=parse(a.file.read_bytes())
    text=json.dumps(out,indent=2)
    if a.json: a.json.write_text(text+'\n')
    print(text)
