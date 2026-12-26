#!/usr/bin/env python3
"""Replay native Mac movement against executed original-ROM fight updates.

Every case preserves its entry, exact input bytes and first divergent update.
Only the prefix before that difference counts as verified. No resynchronization
or mid-bout state transplant is used.
"""
from concurrent.futures import ProcessPoolExecutor,as_completed
import argparse
import hashlib
import json
from pathlib import Path
import random
import sys
import fuzz_fight_states as f


def init_worker(output,primary,watch):
    f.O=Path(output);f.PRIMARY=primary;f.WATCH=watch


def configure_fields(native,flags):
    f.PRIMARY={
        'mac_script':(0x50,),'script_lock':(0x51,),'guard_mode':(0x6a,),'held_latch':(0x6b,),
        'incoming_defenses':(0x76,0x77),'dpad':(0xd2,0xd3),'punch_polls':(0xd5,0xd7,0xd9),
        'health':(0x391,),'outgoing':(0x74,0x75),'contact':(0x98,),
        'hearts':(0x321,0x322),'current_hearts':(0x323,0x324),
        'exhaustion':(0xbc,0x328,0x329,0x32a),'stars':(0x341,0x342,0x343,0x347,0x348),
        'knockdown':(5,0xbb,0xc0,0xc1,0xc2,0xc3,0xc4),'getup':(0x3c1,0x3c3,0x3c4,0x3c5),
        'refill':(0x397,0x39e),'palette_effect':(0x40,),'combo':(0x4a,0x4b,0x4c),
        'opponent_state':(0x90,),'opponent_pose':(0xa1,),'opponent_health':(0x398,),
    }
    if native:
        f.PRIMARY.update(pose_context=(0x70,0x71),clock_control=(0x300,0x301,0x302,0x303,0x304,0x305,0x306,0x307,0x308,0x309,0x30a,0x30b,0x30c,0x30d,0x30e,0x311),engine_state=(0,),scroll=(0x15,),pose=(0x60,0x61),sequence=(0x52,0x53,0x54,0x55,0x56),
            contact_wait=(0x58,),reaction=(0x59,),combo_latch=(0x5b,),
            pattern=(0x35,0x36,0x37,0x39,0x3b,0x3c,0x5c4),combo_sequence=(0x4d,0x4e,0x4f,0x3b0),random=(0x18,0x19),crowd=(0x42,0x43,0x44,0x45),video_queue=(0x17,))
    if '-DPO_ROM_OPP_PATTERN=1' in flags:
        f.PRIMARY['pattern_offset']=(0x3a,)
    f.WATCH=tuple(dict.fromkeys((*f.WATCH,*range(0x50,0x5c),0x15,0x4c,0x69,0x70,0x71,
        *[x for group in f.PRIMARY.values() for x in group])))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--frames',type=int,default=160)
    p.add_argument('--seed',type=lambda s:int(s,0),default=0x8319)
    p.add_argument('--native',action='store_true')
    p.add_argument('--random-seeds',type=int,default=0)
    p.add_argument('--matches',nargs='+',type=int,default=[0,1])
    p.add_argument('--scenario',default='fresh',choices=('fresh','stars','one-heart','one-health','one-opponent-health','near-bell','exhausted'))
    p.add_argument('--invincible',action='store_true')
    p.add_argument('--workers',type=int,default=1)
    p.add_argument('--profile',choices=('mixed','defense','counters','uppercuts','pressure','get-up','hold-guard'))
    p.add_argument('--no-build',action='store_true')
    p.add_argument('--output',type=Path)
    p.add_argument('--replay',type=Path)
    p.add_argument('--cflag',action='append',default=[])
    a=p.parse_args()
    flags=(['-DPO_ROM_MAC_MOTION=1'] if a.native else [])+a.cflag
    f.O=(a.output or f.R/('build/mac-motion-native' if a.native else 'build/mac-motion-original-adapter')).resolve()
    if not a.no_build:f.build(flags)
    built=json.loads((f.O/'build-state.json').read_text())
    assert built['source_sha256']==f.source_digest(),'Rebuild changed sources'
    assert built['extra_cflags']==flags,'Replay must use the original compile mode'
    assert built['rom_sha256']==hashlib.sha256((f.R/'assets/punchout.nes').read_bytes()).hexdigest()
    assert built['tool_sha256']==hashlib.sha256(Path(f.__file__).read_bytes()).hexdigest(),'Rebuild changed harness'
    f.validate_reference()
    configure_fields(a.native,flags)
    cases=[];tasks=[]
    def run(name,buttons,match,scenario,seed,entry=None):
        tasks.append((match,scenario,'movement',a.invincible,seed,len(buttons),entry,buttons,name+'-'))
    def record(index,r):
        cases.append((index,r))
        print(r['case'],r['first_difference'],r['reference_unavailable'],flush=True)
        (f.O/'progress.json').write_text(json.dumps(dict(cases=[v for _,v in sorted(cases)]),indent=2)+'\n')
    if a.replay:
        path=a.replay.resolve();old=json.loads(path.read_text())
        entry=(path.parent/old['entry_file']).read_bytes();buttons=(path.parent/old['input_file']).read_bytes()
        assert hashlib.sha256(entry).hexdigest()==old['entry_sha256']
        assert hashlib.sha256(buttons).hexdigest()==old['input_sha256']
        assert a.invincible==old['invincible']
        run('replay',buttons,old['match'],old['scenario'],old['seed'],entry)

    elif a.random_seeds:
        for offset in range(a.random_seeds):
            seed=a.seed+offset;rng=random.Random(seed);buttons=bytearray()
            while len(buttons)<a.frames:
                button=rng.choice((0,1,2,4,5,6,8,9,10,16,64,128,72,136,192,200))
                buttons.extend(bytes((button,))*rng.choice((1,2,3,4,8,12,20,40)))
                buttons.extend(bytes(rng.choice((0,1,2,3,6))))
            if a.profile:buttons=f.inputs(a.profile,seed,a.frames)
            for match in a.matches:run(f"{a.profile or 'random'}-{offset}",bytes(buttons[:a.frames]),match,a.scenario,seed)
    else:
        def targeted(name,parts,scenario='fresh'):
            buttons=b''.join(bytes((v,))*n for v,n in parts)
            buttons=(buttons+bytes(a.frames))[:a.frames]
            for match in a.matches:run(name,buttons,match,scenario,a.seed)
        for direction in (1,2,5,6,9,10,4):targeted('hold-'+str(direction),[(0,2),(direction,12),(0,40)])
        targeted('duck',[(0,2),(4,3),(0,4),(4,3),(0,35)])
        for kind in (64,128,72,136,16):targeted('punch-'+str(kind),[(0,2),(kind,3),(0,100)],'stars' if kind==16 else 'fresh')
    assert 1<=a.workers<=8
    if a.workers==1:
        for index,task in enumerate(tasks):record(index,f.run_case(*task))
    else:
        with ProcessPoolExecutor(max_workers=a.workers,initializer=init_worker,
                initargs=(str(f.O),f.PRIMARY,f.WATCH)) as pool:
            futures={pool.submit(f.run_case,*task):index for index,task in enumerate(tasks)}
            for future in as_completed(futures):record(futures[future],future.result())
    cases=[value for _,value in sorted(cases)]
    if a.replay and built['source_sha256']==old['source_sha256']:
        assert cases[0]['first_difference']==old['first_difference'],'Nondeterministic replay'
    passed=all(c['first_difference'] is None and c['reference_unavailable'] is None and (c['compared_updates']==c['requested_updates'] or c.get('reference_handoff',{})) for c in cases)
    report=dict(passed=passed,prototype=True,native=a.native,rom_sha256=built['rom_sha256'],
        source_sha256=built['source_sha256'],extra_cflags=flags,
        tool_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        build=built,cases=cases,matching_updates=sum(c['matching_updates'] for c in cases))
    (f.O/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
    print('PASS' if passed else 'FAIL',len(cases),'cases;',report['matching_updates'],'matching updates')
    return 0 if passed else 1

if __name__=='__main__':
    sys.exit(main())
