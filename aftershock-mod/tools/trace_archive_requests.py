"""Correlate stock sys_fs trace requests without claiming successful read lengths.

Only the first read following a logged absolute seek has an independently
observed requested start. Later sequential starts would require return counts.
Descriptor reuse is tracked from successful open records and closes.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
from world_census import ROOT
from infamous_xpp_textures.psarc import read_toc


def intervals(path):
    _, entries, names, _ = read_toc(path)
    return [(name,e['offset'],entries[i+2]['offset'] if i+2<len(entries) else path.stat().st_size)
            for i,(name,e) in enumerate(zip(names,entries[1:],strict=True))]


def parse(lines, tables):
    descriptors={}; pending={}; requests=[]; opens=[]
    for number,line in enumerate(lines,1):
        opened=re.search(r"sys_fs_open\(\): fd=(\d+), .*?'([^']+)'",line)
        if opened:
            fd=int(opened[1]); descriptors[fd]=opened[2];pending.pop(fd,None)
            if '.psarc' in opened[2]: opens.append(dict(line=number,fd=fd,path=opened[2]))
        closed=re.search(r'sys_fs_close\(fd=(\d+)\)',line)
        if closed:
            fd=int(closed[1]); descriptors.pop(fd,None);pending.pop(fd,None)
        seek=re.search(r'sys_fs_lseek\(fd=(\d+), offset=0x([0-9a-f]+), whence=0x([0-9a-f]+)',line)
        if seek:
            fd=int(seek[1]); pending[fd]=int(seek[2],16) if int(seek[3],16)==0 else None
        read=re.search(r'sys_fs_read\(fd=(\d+), buf=\*0x([0-9a-f]+), nbytes=0x([0-9a-f]+)',line)
        if not read: continue
        fd=int(read[1]); path=descriptors.get(fd,'')
        start=pending.pop(fd,None)
        if '.psarc' not in path or start is None: continue
        count=int(read[3],16); slot=1 if 'infamous1.psarc_s' in path else 2 if 'infamous2.psarc_s' in path else None
        hits=[name for name,lo,hi in tables.get(slot,[]) if start<hi and lo<start+count]
        requests.append(dict(line=number,fd=fd,guest_path=path,requested_offset=start,
                             requested_bytes=count,destination=int(read[2],16),overlapping_entries=hits,
                             read_success_or_actual_count_verified=False))
    return dict(archive_opens=opens,absolute_seek_read_requests=requests,
                entry_request_counts=dict(Counter(n for r in requests for n in r['overlapping_entries'])),
                interpretation='Logged successful opens, absolute seek arguments and following read requests only. Syscall return values and actual counts are not logged; no read-completion or unload claim.')


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('log',type=Path)
    ap.add_argument('--name',required=True);args=ap.parse_args()
    if not args.name.replace('-','').isalnum(): raise ValueError('Simple name required')
    isolated=ROOT/'staging/v0.3.2/rpcs3-isolated/dev_hdd0/game/BCUS98119/USRDIR/cache/psarc'
    tables={slot:intervals(isolated/f'install{slot}/infamous{slot}.psarc_s') for slot in (1,2)}
    result=parse(args.log.read_text(encoding='utf-8-sig').splitlines(),tables)
    result['source_log']=str(args.log)
    (ROOT/f'reports/v0.3.2/{args.name}.json').write_text(json.dumps(result,indent=2))
    print(json.dumps(dict(opens=result['archive_opens'],requested_cells={n:c for n,c in result['entry_request_counts'].items() if re.fullmatch('/[ABC][0-9]+.xpp',n)},requests=len(result['absolute_seek_read_requests'])),indent=2))


if __name__=='__main__': main()
