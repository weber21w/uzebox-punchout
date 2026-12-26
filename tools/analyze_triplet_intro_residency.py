"""Measure native entrance storage with resident fight assets preserved.

This is a storage survey, not an AVR renderer, SD deadline, restoration or
field-469 proof. In particular, borrowed crowd/command buffers need a timed
restoration schedule before the first live fight update.
"""
import hashlib,json,struct
from pathlib import Path
import numpy as np
from probe_128k_round_buffers import ROOT,resource,original_frames,crop_frames
from round_return_stream import commands

OUT=ROOT/'build/triplet-intro-residency'
BORROWABLE={'crowd_cache','crowd_front','crowd_back','scanline_commands_front',
    'scanline_commands_back','pose_command_cache'}


def main():
    OUT.mkdir(exist_ok=True);cart=(ROOT/'default/PUNCHOUT.UZE').read_bytes();cases=[]
    for match in range(14):
        asset=ROOT/f'build/128k-triplet-seeded/fight-{match:02}.bin'
        meta=json.loads(asset.with_suffix('.json').read_text())
        borrowed=sum(r['bytes'] for r in meta['regions'] if r['name'] in BORROWABLE)
        # Retain the entire ring, index LUT, fonts, immutable seeds and all
        # fight data. These bytes cannot silently disappear at the handoff.
        available=borrowed+meta['free_bytes']
        for round_no,index in ((2,53+match),(3,67+match)):
            bundle=resource(cart,index);at=struct.unpack_from('<H',bundle,288)[0]*512
            movie=bundle[at:];frames,handoff=original_frames(movie);rows,buffers=crop_frames(frames)
            pixels=np.frombuffer(b''.join(v[1] for v in frames),dtype=np.uint8).reshape(len(frames),192,80)
            invariant=[bool(np.all(pixels[:,y]==pixels[0,y])) for y in range(192)]
            shared=sum(row[3]*(1 if fixed else 2) for row,fixed in zip(rows,invariant))
            start=struct.unpack_from('<H',movie,256)[0];audio=start-struct.unpack_from('<H',movie,8)[0]
            history=struct.unpack_from('<H',movie,266)[0]
            payload=0;bursts=[];due=0;burst=0
            for due,address,data in commands(movie):
                if address==65534:break
                if address==65531:bursts.append(dict(due=due,bytes=burst));burst=0
                else:burst+=len(data)+3;payload+=len(data)+3
            row_table=192*7;fifo=4096
            raw_working=shared+row_table+audio+fifo
            native_working=len(buffers)+row_table+768+audio+history+512
            case=dict(match=match,round=round_no,handoff_field=handoff,frames=len(frames),
                borrowed_bytes=borrowed,free_bytes=meta['free_bytes'],available_bytes=available,
                native_lz_working_bytes=native_working,native_lz_deficit=max(0,native_working-available),
                cropped_double_buffer_bytes=len(buffers),invariant_rows=sum(invariant),
                shared_pixel_bytes=shared,row_table_bytes=row_table,audio_bytes=audio,
                candidate_raw_fifo_bytes=fifo,candidate_raw_working_bytes=raw_working,
                candidate_raw_margin=available-raw_working,candidate_fits=raw_working<=available,
                source_patch_wire_bytes=payload,max_source_patch_burst=max(v['bytes'] for v in bursts),
                source_patch_bytes_per_second=round(payload*60/handoff,1),
                last_commit_fields=[v['due'] for v in bursts[-8:]],
                fight_image_sha256=hashlib.sha256(asset.read_bytes()).hexdigest())
            cases.append(case);print(case,flush=True)
    report=dict(storage_survey=True,runtime_verified=False,field_469_handoff_verified=False,
        capacity=131072,cases=cases,candidate_storage_fits_all=all(v['candidate_fits'] for v in cases),
        minimum_candidate_margin=min(v['candidate_raw_margin'] for v in cases),
        protected_assets=['common','ring','row_pool','pose_descriptors','vm_tables','crowd_native',
            'font_commands_and_layout','body_rgb_tables','crowd_index_lut','immutable_crowd_seeds'],
        remaining_gates=['Allocate rows/table/audio/FIFO across the actual fragmented two-bank holes.',
            'Verify cropped scanout with the original pixel and sync timestamps.',
            'Schedule SD sector reads safely outside SPI raster/audio transactions, including SLOW SD.',
            'Restore borrowed crowd fronts, command fronts, and pose cache before the handoff.',
            'Prepare live HUD/crowd and the first core update on the original handoff field.'],
        source_cartridge_sha256=hashlib.sha256(cart).hexdigest(),
        source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    (OUT/'survey.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k not in ('cases','remaining_gates','protected_assets')},indent=2))


if __name__=='__main__':main()
