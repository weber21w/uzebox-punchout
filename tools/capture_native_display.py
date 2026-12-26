#!/usr/bin/env python3
"""Capture original-ROM displayed fields at A644, with committed video state.

Each bout follows a complete natural entrance and a bound deterministic input
stream. Captures contain full nametables, DMA-visible OAM and hardware palette,
CHR registers, PPU control/mask and both viewports. No RAM repair is performed.
One compressed snapshot stream per case avoids thousands of duplicate files.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import struct
import zlib

from capture_native_mac_contexts import live_entry
from nes_fight_reference import NesFight

ROOT=Path(__file__).resolve().parents[1]
META=('control','mask','low_fd','low_fe','high_fd','high_fe','top_scroll','top_coarse',
      'bottom_scroll','bottom_coarse','vertical_scroll','vertical_coarse','height_shadow','mirroring')
SNAPSHOT_BYTES=2048+256+32+len(META)


def unpack(path):
    raw=zlib.decompress(path.read_bytes())
    magic,count,size=struct.unpack_from('<4sHH',raw)
    if magic!=b'DV54' or size!=SNAPSHOT_BYTES or len(raw)!=8+count*size:
        raise ValueError('Invalid display capture')
    return [raw[8+i*size:8+(i+1)*size] for i in range(count)]


def metadata(snapshot):
    return dict(zip(META,snapshot[2336:]))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--inputs',type=Path,required=True,help='Bound native core replay folder')
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--matches',nargs='+',type=int,default=list(range(14)))
    p.add_argument('--profiles',nargs='+',default=['defense','pressure'])
    a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
    (out/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n')
    bindings={}
    def bind(path,digest=None):
        raw=path.read_bytes();actual=hashlib.sha256(raw).hexdigest()
        assert digest is None or actual==digest,path
        bindings[str(path.resolve())]=actual;return raw
    source=json.loads(bind(a.inputs/'validation.json'));assert source['passed'] and source['original_ROM_executed']
    assert not source['invincible'] and not source['mid_bout_resynchronization']
    source_cases={(c['match'],c['profile']):c for c in source['cases']}
    for name in ('capture_native_display.py','capture_native_mac_contexts.py','nes_fight_reference.py',
        'capture_bout_intros.py','screen_capture.py','extract_presentation_backgrounds.py','mini6502.py',
        'punchout_apu.py'):
        bind(ROOT/'tools'/name)
    bind(ROOT/'assets/punchout.nes');cases=[]
    for match in a.matches:
        for profile in a.profiles:
            old=source_cases[match,profile]
            assert old['scenario']=='fresh' and old['first_difference'] is None
            tag=f'm{match:02}-{profile}'
            buttons=bind(a.inputs/(tag+'.inputs'),source['source_bindings'][str((a.inputs/(tag+'.inputs')).resolve())])
            entry=bind(a.inputs/(tag+'.entry'),source['source_bindings'][str((a.inputs/(tag+'.entry')).resolve())])
            assert len(buttons)==old['requested_updates']==old['matching_updates']
            memory,cpu=live_entry(match)
            assert bytes(memory[:2048])==entry,('Natural handoff differs',match)
            nes=NesFight(match);nes.m,nes.cpu=memory,cpu;memory.cpu=cpu
            original_step=cpu.step;begin=None;seen={};snapshots=[];fields=[];counts=Counter()
            def snapshot():
                assert bytes(memory[512:768])==bytes(memory.visible_oam),'Early OAM ownership violated'
                info=(memory[0x2000],memory[0x2001],*memory.banks,memory[0x13],memory[0x14],
                    memory[0x15],memory[0x16],memory[0x20],memory[0x21],memory[0x80],memory[0x12])
                return bytes(memory.ppu[0x2000:0x2800])+bytes(memory.visible_oam)+bytes(memory.ppu[0x3f00:0x3f20])+bytes(info)
            def step():
                nonlocal begin
                if cpu.pc==0xa644:
                    assert begin is None,'Repeated display boundary'
                    begin=snapshot()
                return original_step()
            cpu.step=step
            for update,button in enumerate(buttons,1):
                begin=None;state=nes.frame(button)
                assert begin is not None and len(begin)==SNAPSHOT_BYTES
                # Preserve the whole displayed field, not a late C890 work
                # buffer or geometry byte that may describe a future pose.
                assert begin[:2048]==bytes(memory.ppu[0x2000:0x2800])
                assert begin[2048:2304]==bytes(memory.visible_oam)
                assert begin[2304:2336]==bytes(memory.ppu[0x3f00:0x3f20])
                m=metadata(begin);height=16 if m['control']&32 else 8
                assert tuple(begin[2338:2342])==tuple(memory.banks)
                assert m['control']==memory[0x2000] and m['mask']==memory[0x2001]
                counts['height_'+str(height)]+=1;counts['height_shadow_mismatch']+=height!=m['height_shadow']
                counts['vertical_scroll_nonzero']+=bool(m['vertical_scroll'] or m['vertical_coarse'])
                counts['scroll_16bit_nonzero']+=bool(m['top_coarse'] or m['bottom_coarse'])
                index=seen.get(begin)
                if index is None:index=len(snapshots);seen[begin]=index;snapshots.append(begin)
                fields.append(index)
                assert state[0] not in (0x40,0xfd,0xfe),('Bout ended before bound input completed',tag,update)
            raw=b'DV54'+struct.pack('<HH',len(snapshots),SNAPSHOT_BYTES)+b''.join(snapshots)
            path=out/(tag+'.snapshots.z');path.write_bytes(zlib.compress(raw,9));bind(path)
            assert unpack(path)==snapshots
            case=dict(match=match,profile=profile,seed=old['seed'],updates=len(buttons),
                snapshots=len(snapshots),snapshot_file=path.name,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                source_input=str((a.inputs/(tag+'.inputs')).resolve()),fields=fields,counters=dict(counts))
            cases.append(case);print('PASS displayed ROM capture',match,profile,len(buttons),'fields',len(snapshots),'snapshots',dict(counts),flush=True)
            (out/'progress.json').write_text(json.dumps(dict(cases=cases),indent=2)+'\n')
    for path,digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest,path
    result=dict(passed=True,original_ROM_executed=True,component_only=True,runtime_integrated=False,ship_eligible=False,
        display_boundary=0xa644,format='DV54',snapshot_bytes=SNAPSHOT_BYTES,metadata_order=META,
        committed_hardware_height=True,working_equals_DMA_at_boundary=True,post_boundary_display_stable=True,
        full_nametables_and_palette=True,invincible=False,post_entry_repairs=False,
        profiles=sorted({c['match'] for c in cases}),fields=sum(c['updates'] for c in cases),
        unique_snapshots=sum(c['snapshots'] for c in cases),cases=cases,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':main()
