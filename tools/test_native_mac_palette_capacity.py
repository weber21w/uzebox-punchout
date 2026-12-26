#!/usr/bin/env python3
"""Check native composite rows and stable foreground lookups per opponent.

Keeps all original opponent frames/crowd profiles, replacing only the obsolete
get-up/referee font with the ROM-driven renderer. Optional tired variants tint
Mac black independently of foreground black, using semantic fragment tokens.
"""
import argparse,hashlib,json,struct
from pathlib import Path
from build_triplet_atlas import overlap_pack
from probe_128k_round_buffers import resource
from probe_128k_handoff_prep import pose_pixels
from probe_native_mac_overflow import mutable_colors
from roster_triplet_codec import build,TripletCapacityError
from build_native_mac_video_probe import ANCHORS

ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--geometry',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--matches',type=int,nargs='+',default=list(range(14)))
    p.add_argument('--include-tired',action='store_true')
    p.add_argument('--observed-spi-rows',type=Path,nargs='*',default=[])
    p.add_argument('--export',action='store_true',help='Write frozen codec tables, records and packed row pools')
    p.add_argument('--semantic-tired',action='store_true',help='Share records between normal/tired palettes using a distinct Mac-black symbol')
    p.add_argument('--joint-palette',action='store_true',help='Experimental joint search of six mutable runs and row phases')
    p.add_argument('--cp-sat',action='store_true')
    p.add_argument('--cp-seconds',type=float,default=60)
    p.add_argument('--warm-codec',type=Path)
    p.add_argument('--milp',action='store_true',help='Use optional SciPy offline phase search')
    p.add_argument('--mutable-counts',nargs=6,type=int,default=[6]*6)
    a=p.parse_args();assert not (a.semantic_tired and a.include_tired)
    assert not (a.cp_sat and a.milp)
    a.output.mkdir(parents=True,exist_ok=True)
    files=[Path(__file__),ROOT/'tools/roster_triplet_codec.py',ROOT/'tools/triplet_phase_solver.py',
        ROOT/'tools/triplet_cp_solver.py',ROOT/'tools/native_port_palette.py',ROOT/'tools/build_triplet_atlas.py',ROOT/'tools/probe_native_mac_overflow.py',ROOT/'default/PUNCHOUT.UZE',
        *sorted(a.geometry.glob('*.json')),*a.observed_spi_rows]
    if a.warm_codec:
        files.append(a.warm_codec/'validation.json')
        files.extend(a.warm_codec/f'fight-{m:02}/records.json' for m in a.matches)
    bindings={str(p.resolve()):hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    (a.output/'validation.json').write_text(json.dumps(dict(passed=False,status='incomplete'))+'\n')
    optimizer=None
    if a.milp:
        from triplet_phase_solver import solve
        from functools import partial
        optimizer=partial(solve,joint_palette=a.joint_palette)
    base_optimizer=optimizer
    fragments=json.loads((a.geometry/'spi-rows.json').read_text())
    origins={}
    for recipe in json.loads((a.geometry/'recipes.json').read_text()):
        if recipe['spi']:
            index,x=recipe['spi'];origins.setdefault(index,set()).add(x)
    cartridge=(ROOT/'default/PUNCHOUT.UZE').read_bytes();results=[]
    for match in a.matches:
        fight=resource(cartridge,match);crowd=resource(cartridge,96+match)
        anchors=(fight[48],*ANCHORS[1:])
        count,height=struct.unpack_from('<HB',fight,10);rows=[]
        for pose in range(count):
            body=pose_pixels(fight,pose)
            rows.extend(bytes(fight[48+v] for byte in body[y*32:y*32+32] for v in (byte>>4,byte&15)) for y in range(height))
        added=[];phase_limits={}
        if a.semantic_tired:
            assert all(1 not in row for row in rows), 'Mac-black symbol collides with opponent RGB'
            assert all(v!=257 for f in fragments if f['match'] in (-1,match) for v in f['pixels']), 'Mac-black symbol collides with foreground RGB'
        for index,f in enumerate(fragments):
            if f['match'] not in (-1,match):continue
            for tired in ((False,True) if a.include_tired else (False,)):
                colors=(1 if a.semantic_tired else 134 if tired else 0,114,255,183,23)
                row=bytes(v-256 if v>=256 else fight[48] if not v else colors[v-1] for v in f['pixels'])
                added.append(row)
                limits=(max(origins[index])-151,min(origins[index])-24)
                if f.get('fixed_phase'):limits=(0,0)
                previous=phase_limits.get(row,(-2,2));phase_limits[row]=(max(previous[0],limits[0]),min(previous[1],limits[1]))
        for filename in a.observed_spi_rows:
            observed=json.loads(filename.read_text())
            if observed['match']!=match:continue
            assert a.semantic_tired and observed['semantic_mac_black']==1
            observations=(observed['unique_rows'] if 'unique_rows' in observed else
                [item for field in observed['fields'] for item in field['rows']])
            for item in observations:
                row=bytes.fromhex(item['semantic_pixels']);added.append(row)
                limits=(item['x']-151,item['x']-24)
                previous=phase_limits.get(row,(-2,2))
                phase_limits[row]=(max(previous[0],limits[0]),min(previous[1],limits[1]))
        if a.cp_sat:
            from triplet_cp_solver import optimizer as cp_optimizer
            warm=a.warm_codec/f'fight-{match:02}/records.json' if a.warm_codec else None
            optimizer=cp_optimizer(fight,crowd,anchors,a.mutable_counts,a.cp_seconds,warm)
        warm_case=None
        if a.warm_codec and not a.cp_sat:
            warm_manifest=json.loads((a.warm_codec/'validation.json').read_bytes());assert warm_manifest['passed']
            warm_case=next(c for c in warm_manifest['cases'] if c['match']==match)
            from roster_triplet_codec import PHASES
            warm={bytes.fromhex(r['semantic_pixels']):PHASES.index(r['phase']) for r in
                json.loads((a.warm_codec/f'fight-{match:02}/records.json').read_bytes())}
            assert base_optimizer is not None, 'Warm alignment hints require an optimizer'
            def seeded(options,capacity,initial,*args,**kwargs):
                hinted=[]
                for opts,old in zip(options,initial):
                    phase=warm.get(b''.join(opts[0])[:64],old)
                    hinted.append(phase if opts[phase] is not None else old)
                result,report=base_optimizer(options,capacity,hinted,*args,**kwargs)
                report['warm_row_hints']=len(warm);return result,report
            optimizer=seeded
        elif not a.cp_sat:optimizer=base_optimizer
        rows+=added
        assigned=warm_case['mutable_colors'] if warm_case else mutable_colors(fight,crowd,rows,counts=a.mutable_counts)
        attempts=[]
        try:
            for attempt in range(6):
                attempts.append(assigned)
                try:
                    encoded,tables,codec=build(fight,crowd,rows,align_blue=True,mutable_colors=assigned,
                        phase_limits=phase_limits,phase_optimizer=optimizer,private_first_colors=anchors,mutable_counts=a.mutable_counts)
                    assigned=codec['mutable_colors'];break
                except TripletCapacityError as error:
                    if attempt==5 or a.cp_sat:raise
                    next_colors=mutable_colors(fight,crowd,rows,error.required,counts=a.mutable_counts)
                    if next_colors==assigned:raise
                    assigned=next_colors
            assert tables[0][:len(anchors)]==bytes(anchors)
            # A semantic Mac-black symbol becomes palette-dependent only after
            # encoding. All foreground colors (including zero) stay fixed.
            if a.semantic_tired:
                normal=tuple(bytes(0 if v==1 else v for v in table) for table in tables)
                tired_tables=tuple(bytes(134 if v==1 else v for v in table) for table in tables)
                for row,(phase,record) in encoded.items():
                    for palette,black in ((normal,0),(tired_tables,134)):
                        terminal=record[-1]^fight[48]
                        terminal=black if terminal==1 else terminal
                        restored=bytes(palette[c][v] for v in record[:-1] for c in range(3))+bytes([terminal])
                        expected=bytes(black if v==1 else v for v in row)
                        canvas=bytearray([fight[48]])*192;reference=bytearray(canvas)
                        canvas[64-phase:128-phase]=restored;reference[64:128]=expected
                        assert canvas==reference
            records=[record for phase,record in encoded.values()]
            terminal_variants=0
            if a.semantic_tired:
                records=[]
                for phase,record in encoded.values():
                    terminal=record[-1]^fight[48]
                    if terminal==1:
                        terminal_variants+=1
                        records.extend(record[:-1]+bytes([black^fight[48]]) for black in (0,134))
                    else:records.append(record)
            pool,locations=overlap_pack(records)
            if a.export:
                directory=a.output/f'fight-{match:02}';directory.mkdir(exist_ok=True)
                exports={'rows.bin':pool,'tables-normal.bin':b''.join(normal if a.semantic_tired else tables)}
                if a.semantic_tired:exports['tables-tired.bin']=b''.join(tired_tables)
                descriptors=[]
                for row,(phase,record) in encoded.items():
                    terminal=record[-1]^fight[48]
                    variants=([record[:-1]+bytes([black^fight[48]]) for black in (0,134)]
                        if a.semantic_tired and terminal==1 else [record,record])
                    descriptors.append(dict(semantic_pixels=row.hex(),phase=phase,
                        normal_offset=locations[variants[0]],tired_offset=locations[variants[1]]))
                exports['records.json']=(json.dumps(descriptors)+'\n').encode()
                for name,raw in exports.items():(directory/name).write_bytes(raw)
                exported={name:hashlib.sha256(raw).hexdigest() for name,raw in exports.items()}
            else:exported={}

            previous=json.loads((ROOT/f'build/128k-triplet-atlas/fight-{match:02}.json').read_text())
            item=dict(match=match,passed=True,private_first_colors=list(anchors),rows=len(encoded),row_pool_bytes=len(pool),
                pool_growth=len(pool)-previous['row_pool_bytes'],terminal_tired_record_variants=terminal_variants,mutable_colors=assigned,
                assignment_attempts=attempts,codec=codec,export_sha256=exported)
        except AssertionError as error:
            item=dict(match=match,passed=False,error=repr(error),assignment_attempts=attempts)
            if isinstance(error,TripletCapacityError):
                item['remaining_triplets']=[list(t) for t in error.remaining]
                item['phase_solver']=error.solver
        results.append(item);print(json.dumps(item),flush=True)
        report=dict(passed=len(results)==len(a.matches) and all(r['passed'] for r in results),
            requested_matches=a.matches,status='complete' if len(results)==len(a.matches) else 'incomplete',
            source_bindings=bindings,component_only=True,runtime_integrated=False,
            include_tired=a.include_tired,semantic_tired=a.semantic_tired,original_opponent_frames_retained=True,
            mutable_counts=a.mutable_counts,
            obsolete_font_removed=True,private_first_color_tracks_ring=True,
            source_geometry=str(a.geometry.resolve()),
            observed_row_sources=[dict(file=str(f.resolve()),port_foreground_palette=json.loads(f.read_text()).get('port_foreground_palette',False),
                all_capture_fields=json.loads(f.read_text()).get('all_capture_fields',False)) for f in a.observed_spi_rows],cases=results)
        for filename,digest in bindings.items():
            assert hashlib.sha256(Path(filename).read_bytes()).hexdigest()==digest, ('Source changed during palette test',filename)
        (a.output/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
    for filename,digest in bindings.items():
        assert hashlib.sha256(Path(filename).read_bytes()).hexdigest()==digest, ('Source changed during palette test',filename)
    if not report['passed']:raise SystemExit(1)


if __name__=='__main__':main()
