#!/usr/bin/env python3
"""Remove unreachable row records while retaining every legacy opponent pose.

Keeps all SPI shapes referenced by the semantic selector, every collected
state-selected foreground row, and every original atlas row. Encoded records,
palettes and row phases stay byte-exact; only the overlapping pool is repacked.
The selector/round2+3 metadata and live frontend are still separate resources.
"""
import argparse,hashlib,json,struct
from pathlib import Path
from build_triplet_atlas import overlap_pack
from probe_128k_handoff_prep import pose_pixels
from probe_128k_round_buffers import resource

ROOT=Path(__file__).resolve().parents[1]


def trim(row,blue):
    start=next((i for i,v in enumerate(row) if v!=blue),64)
    end=next((i+1 for i in range(63,-1,-1) if row[i]!=blue),start)
    return row[start:end],start


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--codecs',type=Path,nargs='+',required=True)
    p.add_argument('--dispatch',type=Path,required=True);p.add_argument('--observed',type=Path,nargs='+',required=True)
    p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
    (out/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n');bindings={}
    def bind(path):
        raw=path.read_bytes();bindings[str(path.resolve())]=hashlib.sha256(raw).hexdigest();return raw
    codecs={}
    for folder in a.codecs:
        report=json.loads(bind(folder/'validation.json'));assert report['passed'] and report['semantic_tired']
        for case in report['cases']:
            assert case['match'] not in codecs;codecs[case['match']]=(folder,case)
    assert set(codecs)==set(range(14))
    dispatch=json.loads(bind(a.dispatch/'validation.json'));assert dispatch['passed']
    groups=json.loads(bind(a.dispatch/'groups.json'));plans=json.loads(bind(a.dispatch/'plans.json'))
    used={v for g in groups for v in [g['default'],*[q['plan'] for q in g['guards']]] if v is not None}
    observed={m:[] for m in range(14)};fields=0
    for path in a.observed:
        report=json.loads(bind(path));assert report['passed'] and report['all_capture_fields'] and report['state_based_row_selection']
        observed[report['match']]+=report['unique_rows'];fields+=report['observed_fields']
    cartridge=bind(ROOT/'default/PUNCHOUT.UZE');bind(ROOT/'assets/punchout.nes');cases=[];record_checks=legacy_checks=observed_checks=0
    for match in range(14):
        folder,source_case=codecs[match];directory=folder/f'fight-{match:02}';target=out/f'fight-{match:02}';target.mkdir(exist_ok=True)
        for name,digest in source_case['export_sha256'].items():assert hashlib.sha256(bind(directory/name)).hexdigest()==digest
        records=json.loads((directory/'records.json').read_text());old_pool=(directory/'rows.bin').read_bytes()
        normal=(directory/'tables-normal.bin').read_bytes();tired=(directory/'tables-tired.bin').read_bytes();assert len(normal)==len(tired)==768
        fight=resource(cartridge,match);count,height=struct.unpack_from('<HB',fight,10);blue=fight[48];legacy=set()
        for pose in range(count):
            body=pose_pixels(fight,pose)
            legacy.update(bytes(fight[48+v] for b in body[y*32:y*32+32] for v in (b>>4,b&15)) for y in range(height))
        by_exact={bytes.fromhex(r['semantic_pixels']):r for r in records}
        assert legacy<=by_exact.keys(),'Original opponent row missing from source codec'
        shapes=set();requests=[]
        for pid in sorted(used):
            spi=plans[pid]['spi']
            if spi is None or spi['match'] not in (-1,match):continue
            row=bytes(v-256 if v>=256 else blue if not v else (1,114,255,183,23)[v-1] for v in spi['pixels'])
            shapes.add(trim(row,blue)[0]);requests.append((row,spi['x']))
        for item in observed[match]:
            row=bytes.fromhex(item['semantic_pixels']);shapes.add(trim(row,blue)[0]);requests.append((row,item['x']))
        kept=[];shape_records={}
        for r in records:
            row=bytes.fromhex(r['semantic_pixels']);shape,start=trim(row,blue)
            if row in legacy or shape in shapes:
                kept.append(r);shape_records.setdefault(shape,[]).append((r['phase'],start,r))
        assert {bytes.fromhex(r['semantic_pixels']) for r in kept}>=legacy
        for row,x in requests:
            shape,start=trim(row,blue)
            assert any(24<=x-(phase+left-start)<=151 for phase,left,r in shape_records.get(shape,())),('Missing state-selected row',match,x,row.hex())
            observed_checks+=1
        raw_records=[]
        for r in kept:
            row=bytes.fromhex(r['semantic_pixels'])
            for name,tables,black in (('normal_offset',normal,0),('tired_offset',tired,134)):
                raw=old_pool[r[name]:r[name]+22];assert len(raw)==22
                pixels=bytes(tables[c*256+v] for v in raw[:21] for c in range(3))+bytes((raw[21]^blue,))
                expected=bytes(black if v==1 else v for v in row)
                canvas=bytearray([blue])*192;reference=bytearray(canvas)
                canvas[64-r['phase']:128-r['phase']]=pixels;reference[64:128]=expected
                assert canvas==reference,('Encoded original graphics changed',match,name)
                raw_records.append(raw);record_checks+=1
        pool,locations=overlap_pack(raw_records);new_records=[]
        for r in kept:
            item=dict(r)
            for name in ('normal_offset','tired_offset'):
                raw=old_pool[r[name]:r[name]+22];item[name]=locations[raw];assert pool[item[name]:item[name]+22]==raw
            new_records.append(item)
        (target/'rows.bin').write_bytes(pool);(target/'records.json').write_text(json.dumps(new_records)+'\n')
        (target/'tables-normal.bin').write_bytes(normal);(target/'tables-tired.bin').write_bytes(tired)
        case=dict(source_case,rows=len(kept),row_pool_bytes=len(pool),previous_pool_bytes=len(old_pool),
            pool_bytes_saved=len(old_pool)-len(pool),removed_records=len(records)-len(kept),legacy_rows_retained=len(legacy),
            state_selected_row_requests=len(requests),export_sha256={name:hashlib.sha256((target/name).read_bytes()).hexdigest()
                for name in ('rows.bin','records.json','tables-normal.bin','tables-tired.bin')})
        cases.append(case);legacy_checks+=len(legacy)
        print('Pruned native row pool',match,len(old_pool),'->',len(pool),'saved',case['pool_bytes_saved'],flush=True)
    for path in (Path(__file__),ROOT/'tools/build_triplet_atlas.py',ROOT/'tools/native_port_palette.py',
        ROOT/'tools/probe_128k_handoff_prep.py',ROOT/'tools/probe_128k_round_buffers.py'):bind(path)
    for path,digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest
    report=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,semantic_tired=True,
        original_opponent_frames_retained=True,all_original_atlas_rows_retained=True,
        selector_and_observed_SPI_shapes_retained=True,encoded_record_bytes_unchanged=True,palette_tables_unchanged=True,
        logical_row_phases_unchanged=True,captured_fields=fields,semantic_record_decodes=record_checks,
        legacy_row_values_checked=legacy_checks,state_selected_row_requests_checked=observed_checks,
        native_unobserved_gameplay_coverage_verified=False,compact_row_metadata_allocated=False,
        total_pool_bytes_saved=sum(c['pool_bytes_saved'] for c in cases),
        minimum_pool_bytes_saved=min(c['pool_bytes_saved'] for c in cases),cases=cases,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k not in ('source_bindings','cases')},indent=2))


if __name__=='__main__':main()
