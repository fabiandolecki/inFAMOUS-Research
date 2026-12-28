"""Read EMPIRE resource identities and look for explicit cell-name OID words.

Numeric matches alone are not references. No streaming graph is inferred.
"""
from collections import Counter
import json
import re
import struct
from world_census import ROOT,inspect
from native_scene import parse_records


def main():
    raw=(ROOT/'staging/EMPIRE/original/EMPIRE.xpp').read_bytes()
    names=(ROOT/'staging/disc-files/PS3_GAME/USRDIR/cache/oid_manifest.txt').read_text().splitlines()
    record=inspect(raw,names); parsed_offset=record['data_offset']; hits=[]
    ids={i:n for i,n in enumerate(names) if re.fullmatch(r'[abc]\d+',n,re.I)}
    for offset in range(parsed_offset,len(raw)-3,4):
        value=struct.unpack_from('>I',raw,offset)[0]
        if value in ids: hits.append({'file_offset':offset,'oid':value,'name':ids[value]})
    try:
        _,rows=parse_records(raw,names,'EMPIRE')
        array={'status':'observed-structure-match','count':len(rows),'resources':dict(Counter(names[r.resource_oid] for r in rows))}
    except ValueError as error: array={'status':'unrecognized','reason':str(error)}
    result={'schema':'aftershock-empire-reference-observation-v1','sha256':record['sha256'],'resource_wrappers':record['identity_wrappers'],'scene_array_probe':array,'cell_oid_numeric_hits':hits[:200],'total_cell_oid_numeric_hits':len(hits),'reference_types_decoded':False,'streaming_graph_recovered':False,'interpretation':'Aligned numeric matches may be incidental data. No cell registration or coordinate meaning is established.'}
    (ROOT/'reports/v0.2.0/empire-reference-probe.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({'wrappers':record['identity_wrappers'][:15],'array':array,'numeric_hits':len(hits)},indent=2)[:4000])


if __name__=='__main__': main()
