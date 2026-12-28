"""Find cell-unique static stream fingerprints from protected native archives."""
from collections import defaultdict
import hashlib
import json
from pathlib import Path
from world_census import ROOT
from infamous_xpp_textures.psarc import extract_entry


def main():
    census=json.loads((ROOT/'reports/v0.2.0/world-census.json').read_text()); candidates=[]; owners=defaultdict(set)
    for p in census['packages']:
        if not p['entry'].startswith('/A') or int(Path(p['entry']).stem[1:])>=100: continue
        archive=ROOT/('backups/pre-sign-test/archives/infamous1.psarc_s' if Path(p['archive']).name=='infamous1.psarc_s' else 'backups/pre-v03-test/archives/infamous2.psarc_s')
        raw=extract_entry(archive,p['entry'])
        for s in p['static_sections']:
            if s['vertex_count']<8: continue
            offset=p['data_offset']+s['position_offset']; signature=raw[offset:offset+64]
            if len(set(signature))<12: continue
            key=hashlib.sha256(signature).hexdigest(); owners[key].add(p['entry'])
            candidates.append((p['entry'],s,signature,key))
    result=[]; bycell=defaultdict(list)
    for cell,s,signature,key in candidates:
        if len(owners[key])==1: bycell[cell].append((s,signature,key))
    for cell,rows in sorted(bycell.items()):
        rows.sort(key=lambda r:('road' not in (r[0]['name'] or '').lower(),-r[0]['vertex_count']))
        selected=[]
        for s,signature,key in rows:
            if key in selected: continue
            selected.append(key)
            for variant,blob in [('native',signature),('word-swapped',b''.join(signature[i:i+4][::-1] for i in range(0,64,4)))]:
                result.append({'id':cell+':'+hex(s['record_offset'])+':'+variant,'pattern_hex':blob.hex(),'sha256':hashlib.sha256(blob).hexdigest(),'matches':[]})
            if len(selected)==2: break
    out=ROOT/'staging/v0.3.0/cell-signatures.json'; out.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({'cells':len(bycell),'signatures':len(result),'path':str(out),'runtime_verified':False}))

if __name__=='__main__': main()
