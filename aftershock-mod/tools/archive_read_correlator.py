"""Map observed physical archive reads to PSARC entries.

Input JSONL: {archive, offset, bytes, phase?, time?}. Reads must be observed,
not inferred from an open handle. Overlap does not prove decompression/drawing.
"""
import argparse
import json
from pathlib import Path
from world_census import ROOT
from infamous_xpp_textures.psarc import read_toc


def overlaps(offset, count, start, end):
    if offset < 0 or count <= 0 or start < 0 or end < start:
        raise ValueError('Invalid read interval')
    return offset < end and start < offset + count


def correlate(event, archive):
    offset, count = event['offset'], event['bytes']
    if not isinstance(offset, int) or not isinstance(count, int):
        raise ValueError('Offsets and byte counts must be integers')
    info, entries, names, _ = read_toc(archive)
    end_of_file = Path(archive).stat().st_size
    hits = []
    all_names = ['(manifest)', *names]
    for index, (name, entry) in enumerate(zip(all_names, entries, strict=True)):
        end = entries[index+1]['offset'] if index+1 < len(entries) else end_of_file
        if overlaps(offset, count, entry['offset'], end):
            hits.append(dict(entry=name, compressed_start=entry['offset'], compressed_end=end))
    return dict(observed_read=event, overlapping_entries=hits,
                table_of_contents_overlap=offset < info['toc_length'],
                interpretation='Physical read overlap only; not proof of registration, visibility or unloading')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('events', type=Path)
    parser.add_argument('--output', type=Path, default=ROOT/'reports/v0.3.1/archive-read-correlation.json')
    args = parser.parse_args()
    allowed = {str(Path(a['path']).resolve()) for a in json.loads((ROOT/'reports/game-inventory.json').read_text())['archives']}
    result = []
    for line in args.events.read_text().splitlines():
        if not line.strip():
            continue
        event = json.loads(line)
        archive = Path(event['archive']).resolve()
        if str(archive) not in allowed:
            raise ValueError('Event does not reference an inventoried archive')
        result.append(correlate(event, archive))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2))
    print('OBSERVED READS', len(result))


if __name__ == '__main__':
    main()
