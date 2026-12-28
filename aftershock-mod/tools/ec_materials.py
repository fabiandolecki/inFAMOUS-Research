"""Build static XPP material bindings and mip-0 PNG previews from local staged data."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import struct
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'vendor/infamous-xpp-textures/src'))
from infamous_xpp_textures import decode, heap, mesh, psarc, xpp

OUT = ROOT / 'reports/empire/materials'
EXP = ROOT / 'exports/empire/materials'
MANIFEST = ROOT / 'staging/disc-files/PS3_GAME/USRDIR/cache/oid_manifest.txt'
STAGED = dict(A32='v0.3.0', C18='v0.3.2', A16='', C14='v0.3.2', C15='v0.3.2')
CORE_SHA = '81d122e87884f459004efcfb79f6b64c196bb81429a125495c73e1e0378b134c'
U32 = struct.Struct('>I')
UV = struct.Struct('>ee')
XYZ = struct.Struct('>fff')
ROW = struct.Struct('>24I')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def save(name, obj):
    OUT.mkdir(parents=True, exist_ok=True)
    target = OUT / (name + '.json')
    temp = target.with_suffix('.tmp')
    temp.write_text(json.dumps(obj, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    temp.replace(target)


def source(cell):
    if cell != 'core':
        return ROOT / 'staging' / STAGED[cell] / cell / 'original' / (cell + '.xpp')
    target = EXP / 'core.xpp'
    if not target.exists():
        catalog = json.loads((ROOT/'reports/v0.3.1/archive-resource-index.json').read_text())
        archive, entry = next((a, e) for a in catalog['archive_index']
                              for e in a['entries'] if e['name'] == '/core.xpp')
        arc = ROOT/'staging/v0.3.2/rpcs3-isolated/dev_hdd0/game/BCUS98119/USRDIR/cache/psarc/install1/infamous1.psarc_s'
        hdr, entries, files, _ = psarc.read_toc(arc)
        rec = entries[files.index('/core.xpp') + 1]
        if (archive['header'] != hdr or rec['length'] != entry['decompressed_bytes']
                or rec['offset'] != entry['offset'] or rec['md5'] != entry['stored_md5']
                or rec['zindex'] != entry['first_block']):
            raise ValueError('Isolated core.xpp entry differs from the cached manifest')
        raw = psarc.extract_entry(arc, '/core.xpp')
        if sha(raw) != CORE_SHA:
            raise ValueError('Unexpected core.xpp digest')
        target.parent.mkdir(parents=True, exist_ok=True)
        temp = target.with_suffix('.tmp')
        temp.write_bytes(raw)
        temp.rename(target)
    return target


def name(names, oid):
    return names[oid] if 0 <= oid < len(names) else None


class Package:
    def __init__(self, cell, names):
        self.cell = cell
        self.names = names
        path = source(cell)
        self.raw = path.read_bytes()
        h = sha(self.raw)
        if cell == 'core' and h != CORE_SHA:
            raise ValueError('Unexpected cached core.xpp digest')
        self.pkg = p = xpp.parse_xpp(self.raw)
        self.d = memoryview(self.raw)[p.data_offset:]
        self.textures = {}
        self.recs = {}
        records = heap.read_records(self.raw, p)
        for r in records:
            oid = U32.unpack_from(r.raw, 32)[0]
            if oid in self.recs:
                raise ValueError(f'Ambiguous texture OID {cell} {oid}')
            self.recs[oid] = r
            self.textures[oid] = dict(
                oid=oid, name=name(names, oid), index=r.index, format=decode.GCM_NAMES[r.format],
                format_byte=r.raw[0x46], mips=r.mips, width=r.width, height=r.height,
                faces=r.faces, payload_offset=r.data_addr, chain_bytes=r.chain_bytes,
                chain_sha256=sha(self.d[r.data_addr:r.data_addr + r.chain_bytes]),
            )
        self.info = dict(path=path.relative_to(ROOT).as_posix(), sha256=h, data_offset=p.data_offset,
                         texture_count=len(records), aligned_pairs=heap.verify_layout(records),
                         formats=dict(Counter(t['format'] for t in self.textures.values())))

    def png(self, oid):
        from PIL import Image
        t, r = self.textures[oid], self.recs[oid]
        if r.faces != 1:
            return None
        rel = Path(self.cell) / f"{oid}-{t['chain_sha256'][:16]}.png"
        path = EXP / rel
        if not path.exists():
            size = heap.level_size(r.format, r.width, r.height, 0)
            src = bytes(self.d[r.data_addr:r.data_addr + size])
            if r.format in (0x86, 0x87, 0x88):
                img = Image.frombytes('RGBA', (r.width, r.height), src, 'bcn', r.format - 0x85)
            else:
                surf = decode.SurfaceRecord(r.raw, 0, 1, '')
                w, h, rgba, _ = decode.decode_level(surf, src, 0, 0)
                img = Image.frombytes('RGBA', (w, h), bytes(rgba))
            path.parent.mkdir(parents=True, exist_ok=True)
            temp = path.with_suffix('.tmp')
            img.save(temp, format='PNG', compress_level=2)
            temp.replace(path)
        t['png'] = path.relative_to(ROOT).as_posix()
        return t['png']


def material(data, m, names, lo, hi):
    """Offsets are relative to the XPP payload. Reject adjacent-record guesses."""
    if not lo <= m <= hi - 48:
        raise ValueError('Material pointer outside geometry heap')
    tag, _, _, oid, shader, _, _, params, start, count = struct.unpack_from('>10I', data, m)
    if tag not in (0x15f, 0x161) or not (0 < count <= 16 and m+48 <= params < start <= hi-28*count):
        raise ValueError(f'Unsupported material at {m:#x}')
    if U32.unpack_from(data, params)[0] != m:
        raise ValueError('Parameter owner mismatch')
    slots = []
    for p in range(start, start+28*count, 28):
        tex, _, owner, flags, _, _, _ = struct.unpack_from('>7I', data, p)
        if owner != m:
            raise ValueError('Slot owner mismatch')
        slots.append(dict(offset=p, texture_oid=tex, name=name(names, tex), role=flags >> 24, flags=flags))
    return dict(tag=tag, material_oid=oid, name=name(names, oid), shader_oid=shader, shader=name(names, shader),
                params_offset=params, slots_offset=start, slots=slots)


def layout(shader, split):
    """Return position stride, UV stride, stream ('p' or 'a'), UV byte offset."""
    if split:
        if shader == 'glass_prelit':
            return 12, 22, 'a', 0
        if shader.startswith('deferred_splat_'):
            return 12, 18, 'a', 8
        if shader in ('deferred_cutout', 'deferred_normal_specular_cutout', 'deferred_normal_map_cutout'):
            return 16, 16, 'p', 12
        if shader == 'deferred_and_prelit_mask_normal':
            return 12, 20, 'a', 16
        if 'prelit' in shader:
            return 12, 12, 'a', 8
        if shader == 'deferred_specular_map':
            return 12, 10, 'a', 4
        if shader.startswith('deferred_normal_'):
            return 12, 14, 'a', 8
    else:
        if shader == 'deferred_translucent':
            return 26, 26, 'p', 22
        if shader == 'deferred_decal_normal_specular':
            return 26, 26, 'p', 16
        if shader in ('glass_new', 'reflect'):
            return 26, 26, 'p', 20
        if shader.startswith('deferred_decal_specular'):
            return 20, 20, 'p', 16
        if shader == 'deferred_object':
            return 24, 24, 'p', 20
        if shader == 'imposter':
            return 16, 16, 'p', 12
    return None


def primary(mat):
    slots = mat['slots']
    if mat['shader'] == 'glass_prelit':
        return next((s for s in slots if s['role'] == 2), None)
    for role in (0, 2, 1):
        eligible = [s for s in slots if s['role'] == role]
        if len(eligible) == 1:
            return eligible[0]
    return None


def candidates(pack):
    """Widen the static detector under explicit shader, heap, bounds and index checks."""
    p, d = pack.pkg, pack.d
    geo, = [c for c in p.chunks if c.type_tag == mesh.GEOMETRY_HEAP_CHUNK]
    lo, hi = geo.offset, geo.offset + geo.size
    for c in p.chunks:
        if c.type_tag != mesh.OBJECT_CHUNK:
            continue
        for o in range(c.offset, c.offset + c.size - 95, 16):
            w = ROW.unpack_from(d, o)
            m, a, b, ix, n, tris = w[2], w[13], w[15], w[19], w[21], w[1] >> 16
            if not (0 < n <= 65535 and tris and (w[1] & 3) in (1, 3)
                    and w[3] & 65535 == 0 and a == w[14] and ix == w[20]
                    and w[17:19] == (0, 0xffffffff) and w[22:] == (0, 0)
                    and w[16] == (b or 0xffffffff) and lo <= m <= hi-48 and lo <= a < hi
                    and (not b or lo <= b < hi) and lo <= ix <= hi - tris*6
                    and U32.unpack_from(d, m)[0] in (0x15f, 0x161)):
                continue
            shader = name(pack.names, U32.unpack_from(d, m+16)[0]) or ''
            fmt = layout(shader, bool(b))
            if not fmt:
                continue
            stride, step, stream, offset = fmt
            uv = (a if stream == 'p' else b) + offset
            if a+n*stride > hi or uv+(n-1)*step+4 > hi:
                continue
            if max(struct.unpack_from(f'>{3*tris}H', d, ix)) >= n:
                continue
            bb = struct.unpack_from('>6f', d, o+16)
            if not all(math.isfinite(x) for x in bb):
                continue
            if any(not (bb[j]-.05 <= x <= bb[j+3]+.05)
                   for i in range(n) for j,x in enumerate(XYZ.unpack_from(d, a+i*stride))):
                continue
            yield o, m, a, b, n, ix, tris, stride, uv, step, lo, hi


def uv_status(d, start, stride, n):
    values = [UV.unpack_from(d, start + i * stride) for i in range(n)]
    return all(math.isfinite(t) and abs(t) < 1024 for pair in values for t in pair)


def build(pack, shared, channels):
    p, d = pack.pkg, pack.d
    old = {s.record_offset:s for s in mesh.find_mesh_sections(pack.raw, p)}
    mats, sections = {}, {}
    if set(pack.recs) & set(shared.recs):
        raise ValueError('Duplicate texture OID between sector and core')
    for o, m, a, b, n, ix, tris, stride, uv, step, lo, hi in candidates(pack):
        if m not in mats:
            mat = mats[m] = material(d, m, pack.names, lo, hi)
            selector = primary(mat)
            for slot in mat['slots']:
                oid = slot['texture_oid']
                bank = pack if oid in pack.recs else shared if oid in shared.recs else None
                slot['bank'] = bank.cell if bank else None
                slot['png'] = bank.png(oid) if bank and (channels or slot is selector) else None
        mat = mats[m]
        selector = primary(mat) or {}
        valid = uv_status(d, uv, step, n)
        known = old.get(o)
        row = dict(object_oid=U32.unpack_from(d, o)[0], material_offset=m, shader=mat['shader'],
                   uv_file_offset=p.data_offset+uv, uv_stride=step, uv_valid=valid,
                   position_offset=a, position_stride=stride, vertex_count=n, attribute_offset=b,
                   index_offset=ix, triangle_count=tris, texture_oid=selector.get('texture_oid'),
                   bank=selector.get('bank'), png=selector.get('png') if valid else None,
                   legacy_detected=known is not None)
        if known:
            prev = mesh._split_attribute_stride(pack.raw, p, known.attribute_offset, n, known.attribute_count) if b else 26
            row['legacy_uv_changed'] = (known.attribute_offset+8, prev) != (uv, step)
            row['legacy_uv_valid'] = uv_status(d, known.attribute_offset+8, prev, n)
        sections[o] = row
    summary = dict(sections=len(sections), legacy=len(old), legacy_omitted=sorted(set(old)-set(sections)),
                   added=len(set(sections)-set(old)), materials=len(mats),
                   slots=dict(Counter(s['bank'] or 'unresolved' for m in mats.values() for s in m['slots'])),
                   uv_invalid=sum(not r['uv_valid'] for r in sections.values()),
                   png_sections=sum(bool(r['png']) for r in sections.values()),
                   corrected_layouts=sum(r.get('legacy_uv_changed', False) for r in sections.values()),
                   legacy_uv_invalid=sum(not r.get('legacy_uv_valid', True) for r in sections.values()))
    return dict(schema=1, package=pack.info, core=shared.info, summary=summary,
                sections=sections, materials=mats, textures=pack.textures)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--cells', nargs='+', choices=STAGED, default=list(STAGED))
    ap.add_argument('--all-slots', action='store_true', help='Also export normal, specular and overlay maps')
    args = ap.parse_args()
    names = MANIFEST.read_text('utf-8', errors='replace').splitlines()
    shared = Package('core', names)
    for cell in args.cells:
        result = build(Package(cell, names), shared, args.all_slots)
        save(cell, result)
        print(cell, result['summary'], flush=True)
    save('core', dict(package=shared.info, textures=shared.textures))


if __name__ == '__main__':
    main()
