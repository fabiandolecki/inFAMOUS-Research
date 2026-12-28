"""Seek only indexed imposter texture packages. Cache each time/state separately."""
from __future__ import annotations
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
from PIL import Image

from ec_materials import ROOT, EXP, OUT, MANIFEST, U32, heap, xpp, psarc, sha, save

BASE = ROOT/'staging/v0.3.2/rpcs3-isolated/dev_hdd0/game/BCUS98119/USRDIR/cache/psarc'
PATTERN = re.compile(r'/imposter-([ABC][0-9]+)\(([a-zA-Z]+),(on|off)\)\.xpp')
SCHEMA = 1


def convert(raw, cell, names, prev=None):
    p = xpp.parse_xpp(raw)
    rec, = heap.read_records(raw, p)
    oid = U32.unpack_from(rec.raw, 32)[0]
    name = names[oid]
    if name.casefold() != f'imposter-{cell}.bmp'.casefold():
        raise ValueError(f'Cell mismatch {name} vs {cell}')
    if (rec.format,rec.faces,rec.width,rec.height,rec.mips) != (134,1,512,512,10):
        raise ValueError(f'Unexpected imposter format {rec}')
    start = p.data_offset + rec.data_addr
    chain = raw[start:start+rec.chain_bytes]
    mip0 = chain[:heap.level_size(rec.format,rec.width,rec.height,0)]
    digest = sha(mip0)
    target = EXP / 'imposters' / (digest + '.png')
    if (not target.is_file() or not prev or prev.get('mip0_sha256') != digest
            or sha(target.read_bytes()) != prev.get('png_sha256')):
        image = Image.frombytes('RGBA',(rec.width,rec.height),mip0,'bcn',1)
        target.parent.mkdir(exist_ok=True, parents=True)
        tmp = target.with_suffix('.tmp')
        image.save(tmp, format='PNG',compress_level=2)
        tmp.replace(target)
    return dict(oid=oid, name=name, bytes=len(raw), sha256=sha(raw), chain_sha256=sha(chain),
                mip0_file_offset=start, mip0_sha256=digest, png=target.relative_to(ROOT).as_posix(),
                png_sha256=sha(target.read_bytes()))


def aggregate(records):
    cells = {}
    for variant, data in records.items():
        for cell, row in data['cells'].items():
            c = cells.setdefault(cell,dict(oid=row['oid'],name=row['name'],variants={}))
            if c['oid'] != row['oid']:
                raise ValueError(f'Unexpected time-specific OID for {cell}')
            c['variants'][variant] = row
    times = sorted({k.split(',')[0] for k in records})
    summary = {}
    for moment in times:
        pairs = [(row['variants'].get(moment+',on'), row['variants'].get(moment+',off'))
                 for row in cells.values()]
        complete = [(a,b) for a,b in pairs if a and b]
        summary[moment] = dict(pairs=len(complete),
            differing_top=sum(a['mip0_sha256']!=b['mip0_sha256'] for a,b in complete),
            differing_chains=sum(a['chain_sha256']!=b['chain_sha256'] for a,b in complete))
    total = set()
    for row in cells.values():
        hashes = {t['mip0_sha256'] for t in row['variants'].values()}
        row['distinct_top'] = len(hashes)
        total.update(hashes)
    return dict(schema=SCHEMA, cells=cells, count=len(cells), variants=list(records),
                entries=sum(len(d['cells']) for d in records.values()), unique_top=len(total),
                distinct_per_cell=dict(Counter(c['distinct_top'] for c in cells.values())),
                descriptors=dict(width=512,height=512,mips=10,format='DXT1',faces=1),
                on_off=summary, sources={k:d['inputs'] for k,d in records.items()})


def extract(want=(), force=False):
    index_path = ROOT/'reports/v0.3.1/archive-resource-index.json'
    index = json.loads(index_path.read_text())
    names = MANIFEST.read_text('utf-8', errors='replace').splitlines()
    tasks = defaultdict(list)
    segments = {}
    for archive in index['archive_index']:
        location = Path(archive['path'])
        local = BASE/location.parent.name/location.name
        for entry in archive['entries']:
            match = PATTERN.fullmatch(entry['name'])
            if match:
                cell, tod, state = match.groups()
                tasks[tod+','+state].append((local, cell, entry))
                segments[local] = archive['header']
    if set(want)-set(tasks):
        raise ValueError(f'Unknown variants. Choose from {sorted(tasks)}')
    signature = dict(schema=SCHEMA, catalog_sha256=sha(index_path.read_bytes()),
                     names_sha256=sha(MANIFEST.read_bytes()))
    toc = {}
    records = {}
    priority = ['Noon,on','Predawn,on','ClearNight,on','Noon,off','Predawn,off']
    for variant in priority + sorted(set(tasks)-set(priority)):
        rows = tasks[variant]
        local, = {x[0] for x in rows}
        inputs = dict(**signature,path=local.relative_to(ROOT).as_posix(),
                      length=local.stat().st_size,mtime_ns=local.stat().st_mtime_ns)
        key = 'imposter_' + variant.replace(',', '_')
        old = OUT / (key+'.json')
        prior = {}
        if old.exists() and not (force and (not want or variant in want)):
            prior = json.loads(old.read_text())
            if (prior['inputs']==inputs and len(prior['cells'])==len(rows) and
                all((ROOT/r['png']).is_file() and sha((ROOT/r['png']).read_bytes())==r['png_sha256']
                    for r in prior['cells'].values())):
                records[variant]=prior
                continue
        if want and variant not in want:
            continue
        if local not in toc:
            hdr, entries, files, blocks = psarc.read_toc(local)
            if hdr != segments[local]:
                raise ValueError('Archive TOC differs from cached index')
            toc[local] = (hdr,dict(zip(files, entries[1:])),blocks)
        hdr, byname, blocks = toc[local]
        dest = dict(inputs=inputs,cells={})
        with local.open('rb') as stream:
            for _,cell,e in sorted(rows,key=lambda pair:pair[2]['offset']):
                entry = byname[e['name']]
                ref = dict(offset=e['offset'],length=e['decompressed_bytes'],
                           md5=e['stored_md5'],zindex=e['first_block'])
                if entry != ref:
                    raise ValueError(f'Archive entry differs from index {e["name"]}')
                raw = psarc._read_entry(stream,entry,blocks,hdr['block_size'])
                row = convert(raw,cell,names,prior.get('cells',{}).get(cell))
                dest['cells'][cell] = dict(entry=e['name'],archive_offset=e['offset'],**row)
        save(key,dest)
        records[variant]=dest
        save('imposters',aggregate(records))
        print(variant,len(dest['cells']),flush=True)
    report = aggregate(records)
    save('imposters',report)
    print(report['count'],report['entries'],report['unique_top'],report['distinct_per_cell'])


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--variants', nargs='+',help='e.g. Noon,on Predawn,off. Default processes all.')
    ap.add_argument('--force',action='store_true',help='Re-read archive entries even when cache matches')
    args=ap.parse_args()
    extract(args.variants or (),args.force)
