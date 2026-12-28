"""Cross-check XPP section UV streams and texture chains against one cached RRC frame."""
from collections import Counter, defaultdict
import argparse
import gzip
import json
import struct
from ec_materials import ROOT, STAGED, OUT, MANIFEST, Package, heap, layout, sha, save


def command_matches(pkg, row):
    off, step = row['position_offset'], row['position_stride']
    inds = pkg.d[row['index_offset']:row['index_offset']+6*row['triangle_count']]
    last = max(struct.unpack(f'>{len(inds)//2}H', inds))
    uv = row['uv_file_offset'] - pkg.pkg.data_offset
    return sha(inds), last, pkg.d[off:off+last*step+12], pkg.d[uv:uv+last*row['uv_stride']+4]


def compare(packages, frame, raw):
    by_index = defaultdict(list)
    for cell, pkg in packages.items():
        if cell == 'core':
            continue
        rep = json.loads((OUT / (cell+'.json')).read_text())
        if rep['package']['sha256'] != pkg.info['sha256']:
            raise ValueError('Staged package changed. Regenerate the material reports first.')
        for of, row in rep['sections'].items():
            ih, last, pos, uv = command_matches(pkg, row)
            slots = rep['materials'][str(row['material_offset'])]['slots']
            by_index[ih].append((cell, int(of), row, last, pos, uv, slots))
    regs, rows = {}, []
    payloads = frame['payloads']
    for command in frame['commands']:
        arg = command['argument']
        regs[command['command'] & 65535] = arg
        if command['command'] != 0x41808 or arg or not regs.get(0x1760, 0) & 0xf0:
            continue
        blocks = [frame['memory_blocks'][str(b)] for b in command['memory_refs']]
        blocks = {(b['location'], b['offset']): (b['data_state'], payloads[str(b['data_state'])]) for b in blocks}

        def vertex(base):
            addr = regs.get(0x1680 + 4 * base, 0)
            return blocks.get((addr >> 31, addr & 0x7fffffff))

        pos_ref = vertex(0)
        uv_ref = vertex(8)
        if not pos_ref or not uv_ref:
            continue

        def exact(ref, src):
            b = ref[1]
            return b['bytes'] >= len(src) and raw.startswith(src, b['capture_offset'])

        for ih in {entry['sha256'] for _, entry in blocks.values()} & by_index.keys():
            for cell, of, row, last, pos, uv, slots in by_index[ih]:
                if regs[0x1740] & 65535 != row['position_stride']*256+0x32 or not exact(pos_ref, pos):
                    continue
                uv_fmt = regs[0x1760] & 65535
                uv_match = uv_fmt & 255 in (0x23,0x33) and row['uv_stride'] == uv_fmt >> 8 and exact(uv_ref, uv)
                hit = dict(cell=cell, record_offset=of, shader=row['shader'], command=command['index'],
                           index_sha256=ih, last_vertex=last, position_payload=pos_ref[0],
                           uv_payload=uv_ref[0], uv_format=hex(uv_fmt), uv_match=uv_match, uv_bytes=len(uv),
                           primary_oid=row['texture_oid'], texture_matches=[])
                for slot in slots:
                    if not slot['bank']:
                        continue
                    bank, oid = packages[slot['bank']], slot['texture_oid']
                    t = bank.recs[oid]
                    size = heap.level_size(t.format, t.width, t.height, 0)
                    for n in range(16):
                        start = 0x1a00 + n*32
                        fmt = regs.get(start+4, 0)
                        if (fmt >> 8) & 0x9f != t.format or regs.get(start+24) != (t.width << 16 | t.height):
                            continue
                        ref = blocks.get(((fmt & 3) - 1, regs.get(start)))
                        if not ref or not size <= ref[1]['bytes'] <= t.chain_bytes:
                            continue
                        nb = ref[1]['bytes']
                        if not exact(ref, bank.d[t.data_addr:t.data_addr+nb]):
                            continue
                        hit['texture_matches'].append(dict(oid=oid, role=slot['role'], slot_offset=slot['offset'],
                            unit=n, bytes=nb, payload=ref[0], source=bank.cell,
                            slot_byte_0d=(slot['flags'] >> 16) & 255,
                            control0_bits_4_6=(regs[start+12] >> 4) & 7))
                hit['primary_match'] = any(m['oid'] == row['texture_oid'] for m in hit['texture_matches'])
                rows.append(hit)
    return rows


def summary(rows):
    evidence = defaultdict(set)
    control = Counter()
    commands = Counter()
    command_refs = defaultdict(set)
    for r in rows:
        key = (r['cell'],r['record_offset'])
        evidence['position_index'].add(key)
        if not r['uv_match']:
            continue
        evidence['also_uv'].add(key)
        if r['primary_match']:
            evidence['also_primary'].add(key)
            commands[r['command']] += 1
            command_refs[r['command']].add(key)
        for match in r['texture_matches']:
            evidence['texture_sources'].add((match['source'],match['oid']))
            evidence['units_by_role'].add((match['role'],match['unit']))
            if match['bytes'] < 256:
                continue
            if sum(t['slot_offset']==match['slot_offset'] or t['unit']==match['unit']
                   for t in r['texture_matches']) != 1:
                continue
            control[match['slot_byte_0d'], match['control0_bits_4_6']] += 1
    return dict(rows=len(rows), sections=len(evidence['position_index']), uv=len(evidence['also_uv']),
                primary_and_uv=len(evidence['also_primary']), texture_sources=len(evidence['texture_sources']),
                combined_commands=len(commands), singleton_commands=sum(n == 1 for n in commands.values()),
                singleton_sections=len({k for i, refs in command_refs.items() if commands[i]==1 for k in refs}),
                control=[dict(slot_byte_0d=a, control0_bits_4_6=b, rows=n) for (a,b),n in sorted(control.items())],
                units_by_role=sorted(evidence['units_by_role']))


def catalog(rows):
    matched = {(r['cell'],r['record_offset']) for r in rows if r['uv_match'] and r['primary_match']}
    layouts = {}
    counts = Counter()
    slot_codes = Counter()
    for cell in STAGED:
        report = json.loads((OUT / (cell+'.json')).read_text())
        for m in report['materials'].values():
            for slot in m['slots']:
                counts['slots'] += 1
                counts['shared' if slot['bank']=='core' else 'local' if slot['bank'] else 'sentinel'] += 1
                slot_codes[slot['role']] += 1
        counts['materials'] += len(report['materials'])
        counts['sections'] += len(report['sections'])
        for key in ('added','corrected_layouts','legacy_uv_invalid','png_sections'):
            counts[key] += report['summary'][key]
        for o,r in report['sections'].items():
            shader = r['shader']
            fmt = layout(shader, bool(r['attribute_offset']))
            entry = layouts.setdefault(shader, dict(position_stride=fmt[0],uv_stride=fmt[1],
                uv_stream='position' if fmt[2]=='p' else 'attribute',uv_offset=fmt[3],sections=0,
                capture_candidates=0))
            entry['sections'] += 1
            if (cell,int(o)) in matched:
                entry['capture_candidates'] += 1
                if not r['legacy_detected']:
                    counts['captured_added'] += 1
                if r.get('legacy_uv_changed'):
                    counts['captured_corrected'] += 1
    for item in layouts.values():
        item['status'] = 'CONFIRMED' if item['capture_candidates'] else 'HYPOTHESIS'
    fields = [
        ('section',8,4,'u32be','material pointer'),
        ('material',0,4,'u32be','tag 0x15f or 0x161'),
        ('material',12,4,'u32be','material name OID'),
        ('material',16,4,'u32be','shader name OID'),
        ('material',28,4,'u32be','parameter block pointer'),
        ('parameters',0,4,'u32be','material owner'),
        ('material',32,4,'u32be','slot array pointer'),
        ('material',36,4,'u32be','slot count'),
        ('slot',0,4,'u32be','texture OID or 0xffffffff'),
        ('slot',8,4,'u32be','material owner'),
        ('slot',12,1,'u8','role code'),
        ('slot',13,1,'u8','observed RSX control0 bits 4..6'),
        ('descriptor',32,4,'u32be','texture OID'),
        ('descriptor',36,4,'u32be','width'),
        ('descriptor',40,4,'u32be','height'),
        ('descriptor',44,4,'u32be','mip count'),
        ('descriptor',64,4,'u32be','first mip pointer'),
        ('descriptor',70,1,'u8','format, mask 0x9f')]
    return dict(counts=counts,slot_codes=slot_codes,layouts=layouts,uv_type='2xf16be',
                address_base='XPP payload',strides=dict(slot=28,descriptor=112),
                fields=[dict(record=a,offset=b,size=c,type=d,meaning=e,status='CONFIRMED')
                        for a,b,c,d,e in fields],
                evidence=['research/EC_MATERIALS.md','reports/empire/materials/capture.json',
                          *[f'reports/empire/materials/{c}.json' for c in STAGED]])


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.parse_args()
    names = MANIFEST.read_text('utf-8',errors='replace').splitlines()
    packages = {cell: Package(cell,names) for cell in ['core',*STAGED]}
    index = ROOT / 'reports/v0.3.1/rsx-capture-index.json'
    frame = json.loads(index.read_text())
    capture = ROOT / 'staging/v0.3.1/captures/BCUS98119_20261127194942_capture.rrc.gz'
    if sha(capture.read_bytes()) != frame['capture_sha256']:
        raise ValueError('Cached capture differs')
    with gzip.open(capture, 'rb') as f:
        data = f.read(512*1024**2 + 1)
    if len(data)>512*1024**2:
        raise ValueError('Capture too large')
    for v in frame['payloads'].values():
        p = v['capture_offset']
        if sha(memoryview(data)[p:p+v['bytes']]) != v['sha256']:
            raise ValueError('Payload differs from capture index')
    rows = compare(packages, frame, data)
    total = summary(rows)
    save('catalog',catalog(rows))
    save('capture',dict(capture_sha256=frame['capture_sha256'],summary=total,
                        cells={cell:summary([r for r in rows if r['cell']==cell]) for cell in STAGED},
                        shaders={s:summary([r for r in rows if r['shader']==s]) for s in sorted({r['shader'] for r in rows})},
                        observations=rows))
    print(total)
    print('position + index but no UV', Counter(r['shader'] for r in rows if not r['uv_match']))


if __name__ == '__main__':
    main()
