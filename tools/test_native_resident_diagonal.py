#!/usr/bin/env python3
"""Replay staggered directional transitions through the bound resident core.

Every chunk restarts both engines at the original handoff so bout endings
cannot hide later transitions. No RAM/OAM/PPU state is replaced mid-chunk.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

from capture_native_mac_contexts import live_entry
import fuzz_fight_states as fuzz
from fuzz_mac_diagonal import stream, chunks
from nes_fight_reference import NesFight
from test_native_video_core import shadow_addresses


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--build',type=Path,required=True)
    p.add_argument('--layouts',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--matches',nargs='+',type=int,default=list(range(14)))
    p.add_argument('--scenarios',nargs='+',choices=('fresh','exhausted'),default=['fresh','exhausted'])
    p.add_argument('--seed',type=lambda v:int(v,0),default=0x4695210)
    a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
    (out/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n')
    bindings={}
    def bind(path,digest=None):
        raw=path.read_bytes();actual=hashlib.sha256(raw).hexdigest()
        assert digest is None or actual==digest,path
        bindings[str(path.resolve())]=actual;return raw
    report=json.loads(bind(a.build/'validation.json'))
    assert report['passed'] and report['resident_ROM_reads'] and report['production_sparse_ROM_reader']
    assert not report['full_ROM_read_fallback'] and report['real_seed_reader_integrated']
    for path,digest in report['source_bindings'].items():bind(Path(path),digest)
    for path in (Path(__file__),Path(fuzz.__file__),Path(__file__).with_name('fuzz_mac_diagonal.py')):bind(path)
    exe=(a.build/'video.exe').resolve();bind(exe)
    buttons,coverage=stream(a.seed);plan=chunks(buttons,coverage)
    (out/'input-plan.json').write_text(json.dumps(dict(seed=a.seed,blocks=coverage,chunks=plan),indent=2)+'\n')
    bind(out/'input-plan.json');addresses=shadow_addresses();stride=2048+256+260+211
    cases=[];passed=True
    for match in a.matches:
        layout=json.loads(bind(a.layouts/f'fight-{match:02}.json'))
        image=(a.layouts/f'fight-{match:02}.bin').resolve();bind(image,layout['sha256'])
        for scenario in a.scenarios:
            for index,part in enumerate(plan):
                memory,cpu=live_entry(match);nes=NesFight(match);nes.m,nes.cpu=memory,cpu;memory.cpu=cpu
                entry=fuzz.entry_for(match,scenario);memory[:2048]=entry
                tag=f'm{match:02}-{scenario}-{index:02}'
                entry_path,ppu_path,input_path=[out/(tag+suffix) for suffix in ('.entry','.ppu','.inputs')]
                entry_path.write_bytes(entry);ppu_path.write_bytes(memory.ppu[0x2000:0x2800])
                selected=buttons[part['start']:part['end']];input_path.write_bytes(selected)
                actual=subprocess.check_output([str(exe),str(match),str(entry_path),str(ppu_path),str(image)],input=selected)
                assert len(actual)==len(selected)*stride
                first=None;compared=0
                for tick,button in enumerate(selected):
                    prior_scroll=memory[0x15];want=nes.frame(button);at=tick*stride;got=actual[at:at+2048]
                    diffs={name:dict(ROM=fuzz.value(name,want,aa),native=fuzz.value(name,got,aa))
                        for name,aa in report['fields_compared'].items() if fuzz.value(name,want,aa)!=fuzz.value(name,got,aa)}
                    display=bytes(memory.visible_oam)+bytes((memory.banks[1],memory.banks[3],16 if memory[0x2000]&32 else 8,prior_scroll))
                    checks=dict(working_OAM=(want[512:768],actual[at+2048:at+2304]),
                        display_OAM_and_metadata=(display,actual[at+2304:at+2564]),
                        Mac_PPU_shadow=(bytes(memory.ppu[addr] for addr in addresses),actual[at+2564:at+stride]))
                    for name,(expected,observed) in checks.items():
                        if expected!=observed:diffs[name]=[(i,x,y) for i,(x,y) in enumerate(zip(expected,observed)) if x!=y][:16]
                    if diffs:
                        first=dict(update=tick+1,fields=diffs);passed=False
                        (out/(tag+'.first-native.bin')).write_bytes(actual[at:at+stride])
                        (out/(tag+'.first-ROM.ram')).write_bytes(want);break
                    compared+=1
                case=dict(match=match,scenario=scenario,chunk=index,requested_updates=len(selected),
                    matching_updates=compared,first_difference=first)
                cases.append(case);print('PASS' if first is None else 'FAIL',case,flush=True)
                (out/'progress.json').write_text(json.dumps(dict(cases=cases),indent=2)+'\n')
                for path in (entry_path,ppu_path,input_path):bind(path)
    for path,digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest,path
    result=dict(passed=passed,host_core_integration=True,original_ROM_executed=True,resident_ROM_reads=True,
        production_sparse_ROM_reader=True,full_ROM_read_fallback=False,real_seed_reader_integrated=True,
        frontend_is_host_test_only=True,AVR_full_target_verified=False,whole_bout_pacing_verified=False,ship_eligible=False,
        seed=a.seed,directional_blocks=coverage,input_chunks=plan,independent_case_restarts=True,
        invincible=False,mid_bout_resynchronization=False,working_and_display_OAM_compared=True,Mac_shadow_bytes_per_update=211,
        matching_updates=sum(c['matching_updates'] for c in cases),cases=cases,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(result,indent=2)+'\n')
    raise SystemExit(0 if passed else 1)


if __name__=='__main__':main()
