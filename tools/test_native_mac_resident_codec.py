#!/usr/bin/env python3
"""Independently decode frozen native rows under both Mac palettes and every crowd profile."""
import argparse,hashlib,json
from pathlib import Path
from probe_128k_round_buffers import resource

ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--codecs',type=Path,nargs='+',required=True)
    p.add_argument('--matches',type=int,nargs='+',default=list(range(14)))
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True)
    destination=a.output/'validation.json'
    destination.write_text(json.dumps(dict(passed=False,status='incomplete'))+'\n')
    cartridge=(ROOT/'default/PUNCHOUT.UZE').read_bytes();cases=[];seen=set();bindings={}
    for folder in a.codecs:
        path=folder/'validation.json';raw=path.read_bytes();manifest=json.loads(raw)
        assert manifest['passed'] and manifest['semantic_tired'] and manifest['status']=='complete'
        bindings[str(path.resolve())]=hashlib.sha256(raw).hexdigest()
        for item in manifest['cases']:
            match=item['match']
            if match not in a.matches:continue
            assert match not in seen;seen.add(match)
            fight=resource(cartridge,match);crowd=resource(cartridge,96+match);blue=fight[48]
            directory=folder/f'fight-{match:02}';assets={}
            for name,digest in item['export_sha256'].items():
                assets[name]=(directory/name).read_bytes();assert hashlib.sha256(assets[name]).hexdigest()==digest
                bindings[str((directory/name).resolve())]=digest
            records=json.loads(assets['records.json']);pool=assets['rows.bin'];used=set();black=0
            for row in records:
                semantic=bytes.fromhex(row['semantic_pixels']);assert len(semantic)==64
                black+=semantic.count(1)
                for mode,color in (('normal',0),('tired',134)):
                    tables=assets[f'tables-{mode}.bin'];assert len(tables)==768
                    offset=row[mode+'_offset'];record=pool[offset:offset+22];assert len(record)==22
                    used.update(record[:-1])
                    decoded=bytes(tables[c*256+v] for v in record[:-1] for c in range(3))+bytes([record[-1]^blue])
                    actual=bytearray([blue])*192;expected=bytearray(actual);phase=row['phase']
                    actual[64-phase:128-phase]=decoded
                    expected[64:128]=bytes(color if v==1 else v for v in semantic)
                    assert actual==expected,(match,mode,row,'pixel mismatch')
            profiles=crowd[10];base=512+crowd[8]*32+3840
            start=item['codec']['mutable_start'];runs=manifest['mutable_counts']
            for mode,black_color in (('normal',0),('tired',134)):
                table=assets[f'tables-{mode}.bin'][:256]
                mutable=bytes(color if color!=1 else black_color for color,count in zip(item['mutable_colors'],runs) for _ in range(count))
                for profile in range(profiles):
                    actual=bytearray(table[:64]+crowd[base+profile*896+704:base+profile*896+896])
                    actual[start:start+36]=mutable
                    assert len(actual)==256
                    assert all(actual[code]==table[code] for code in used),(match,mode,profile,'crowd clobbered body RGB')
            cases.append(dict(match=match,rows=len(records),palette_variants=2,crowd_profiles=profiles,
                row_pixels_checked=len(records)*128,mac_black_semantic_pixels=black,
                first_rgb_checks=len(used)*profiles*2,row_pool_bytes=len(pool)))
    assert seen==set(a.matches),('Missing requested matches',set(a.matches)-seen)
    for path,digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest
    report=dict(passed=True,status='complete',component_only=True,runtime_integrated=False,
        semantic_black_isolated_from_foreground=True,crowd_profiles_preserve_body=True,
        cases=sorted(cases,key=lambda c:c['match']),source_bindings=bindings,
        tool_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    destination.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,matches=len(cases),rows=sum(c['rows'] for c in cases),
        pixels=sum(c['row_pixels_checked'] for c in cases),first_rgb_checks=sum(c['first_rgb_checks'] for c in cases))))


if __name__=='__main__':main()
