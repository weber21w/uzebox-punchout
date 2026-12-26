#!/usr/bin/env python3
"""Execute actual packed PO_Frame: C versus ASM mechanics versus original ROM.

Includes real opponent/contact/rewards/clock/crowd scheduling and compatibility
mirrors. The established replay initializer seeds only once. No video kernel,
field clock, mid-bout RAM resynchronization or invincibility is supplied.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import random

from pose_avr_test_cpu import load,run
from native_cache_spi import CacheSPI
from nes_fight_reference import NesFight
import fuzz_fight_states as fuzz
from fuzz_mac_motion import configure_fields

ROOT=Path(__file__).resolve().parents[1]
PHYSICAL=816
MIRRORS=('mac_action','mac_timer','mac_connected','vm_action','vm_timer','vm_connected',
         'shown_pose','shown_patch','shown_scroll','shown_getup','shown_referee',
         'round_phase','mac_hearts','mac_stars','mac_stamina','fight_frame',
         'input','previous_input','pressed','released','normal_locked')


def packed(value):return value[:256]+value[0x300:0x400]+value[0x4d0:0x600]


def expand(value):
    result=bytearray(2048);result[:256]=value[:256]
    result[0x300:0x400]=value[256:512];result[0x4d0:0x600]=value[512:]
    result[0x410]=result[0x62]
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--C',type=Path,required=True);parser.add_argument('--assembly',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True);parser.add_argument('--frames',type=int,default=256)
    parser.add_argument('--matches',type=int,nargs='+',default=[0,1])
    parser.add_argument('--scenarios',nargs='+',choices=('fresh','exhausted','one-heart'),default=['fresh','exhausted','one-heart'])
    parser.add_argument('--profile',choices=('defense','mixed','counters','pressure','hold-guard','recovery'),default='defense')
    parser.add_argument('--seed',type=lambda value:int(value,0),default=0x4698601)
    parser.add_argument('--require-recovery',action='store_true')
    args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=True);bindings={}
    (args.output/'validation.json').write_text('{"passed":false,"ship_eligible":false}\n')

    def bind(path,expected=None):
        path=Path(path).resolve();raw=path.read_bytes();digest=hashlib.sha256(raw).hexdigest()
        assert expected is None or expected==digest,path
        assert bindings.get(str(path),digest)==digest,path
        bindings[str(path)]=digest;return raw

    rng=random.Random(args.seed)
    configure_fields(True,['-DPO_ROM_OPP_PATTERN=1'])
    fields=dict(fuzz.PRIMARY)
    fields.update(exhaustion_profile=(0x5a0,0x5a1,0x5a2,0x5a3,0x5a4,0x32d,0x32e,0x32f,0x330))
    images={match:bind(ROOT/f'build/native-referee-ready-allocated-v75/fight-{match:02}.bin') for match in args.matches}

    class Target:
        def __init__(self,folder):
            self.report=json.loads(bind(folder/'validation.json'));assert self.report['passed']
            for path,digest in self.report['source_bindings'].items():bind(path,digest)
            bind(folder/'core.elf');self.program,self.symbols=load(folder/'core.elf')
            self.flash=bind(folder/'core.bin').ljust(65536,b'\0');assert len(self.flash)==65536
            offset=self.symbols['po_core_offsets']
            offsets=[int.from_bytes(self.flash[offset+2*i:offset+2*i+2],'little') for i in range(len(MIRRORS)+2)]
            self.size=offsets[0];assert offsets[1]==0
            self.offsets=dict(zip(MIRRORS,offsets[2:]));self.clocks=Counter();self.maxclocks=Counter();self.stack=0;self.calls=Counter()
            self.data_start,self.data_end,self.bss_end=(self.symbols[n]&65535 for n in ('__data_start','__data_end','__bss_end'))
            self.core=(self.bss_end+31)&~15
            self.entry=(self.core+self.size+31)&~15
            self.floor=self.entry+PHYSICAL+16
            assert self.floor<4000,(self.size,self.floor)

        def call(self,name,registers):
            saved={r:rng.randrange(256) for r in (*range(2,18),28,29)};saved.update(registers);final={}
            origin=self.clock
            _,clocks,_,writes,reads=run(self.program,self.symbols[name],self.memory,0,0,0,0,
                registers=saved,registers_out=final,flash=self.flash,hardware_stack=True,max_steps=3000000,
                io_read=lambda address,cycle:self.bus.read(address,origin+cycle),
                io_write=lambda address,value,cycle:self.bus.write(address,value,origin+cycle))
            self.clock+=clocks+32
            assert final[1]==0 and all(final[r]==saved[r] for r in (*range(2,18),28,29)),(name,'ABI')
            assert self.memory[0x5d:0x5f]==(4351).to_bytes(2,'little')
            allowed=set(range(self.core,self.core+self.size))|set(range(self.entry,self.entry+PHYSICAL))
            allowed|=set(range(self.data_start,self.bss_end))|set(range(self.floor,4352))|set(range(0x20,0x60))
            assert set(reads)<=allowed and set(writes)<=allowed,(name,'bounds',set(reads)-allowed,set(writes)-allowed)
            assert self.memory[self.core-16:self.core]==b'\xa5'*16
            assert self.memory[self.core+self.size:self.core+self.size+16]==b'\xa5'*16
            assert self.memory[self.entry+PHYSICAL:self.entry+PHYSICAL+16]==b'\xa5'*16
            assert self.bus.port&16 and self.bus.pending is None and not self.bus.stores
            assert not self.memory[self.symbols['po_error']&65535],(name,'sparse reader error',self.memory[self.symbols['po_error']&65535])
            self.calls[name]+=1;self.clocks[name]+=clocks;self.maxclocks[name]=max(self.maxclocks[name],clocks)
            stack=[at for at in writes if at>=self.floor]
            self.stack=max(self.stack,4352-min(stack) if stack else 0)
            return final[24]|final[25]<<8

        def begin(self,match,entry):
            self.memory=bytearray(65536);self.memory[0x5d:0x5f]=(4351).to_bytes(2,'little');self.memory[0x22]=0xb5
            if self.data_end>self.data_start:
                at=self.symbols['__data_load_start'];self.memory[self.data_start:self.data_end]=self.flash[at:at+self.data_end-self.data_start]
            self.memory[self.core-16:self.core+self.size+16]=b'\xa5'*(self.size+32)
            self.memory[self.entry:self.entry+PHYSICAL+16]=packed(entry)+b'\xa5'*16
            self.memory[self.symbols['po_opponent']&65535]=match
            self.memory[self.symbols['po_epoch']&65535]=77
            self.bus=CacheSPI(bytearray(images[match]),self.memory);self.clock=0
            self.call('PO_TableReset',{})
            status=self.call('PO_CoreTest_Begin',{24:self.core&255,25:self.core>>8,22:match,20:self.entry&255,21:self.entry>>8})
            assert status==0,('initialization',match,status)

        def frame(self,buttons):
            self.call('PO_CoreTest_Frame',{24:self.core&255,25:self.core>>8,22:buttons})
            raw=bytes(self.memory[self.core:self.core+PHYSICAL]);mirror={}
            for name,offset in self.offsets.items():
                count=2 if name=='fight_frame' else 1
                mirror[name]=int.from_bytes(self.memory[self.core+offset:self.core+offset+count],'little')
            return raw,mirror

    targets=[Target(args.C),Target(args.assembly)]
    assert not targets[0].report['assembly_Mac_mechanics'] and targets[1].report['assembly_Mac_mechanics']
    assert targets[0].size==targets[1].size and targets[0].offsets==targets[1].offsets
    cases=[];matching=0
    for match in args.matches:
        for scenario in args.scenarios:
            entry=bytearray(fuzz.entry_for(match,scenario))
            seed=args.seed+match*16+args.scenarios.index(scenario)
            if args.profile=='recovery':
                buttons=(bytes((128,))*3+bytes(13)+(bytes((1,))*14+bytes(4)+bytes((2,))*14+bytes(4))*((args.frames+35)//36))[:args.frames]
                if args.frames>=128:buttons=buttons[:-64]+bytes(64)
            else:buttons=fuzz.inputs(args.profile,seed,args.frames)
            tag=f'm{match:02}-{scenario}-{args.profile}'
            (args.output/(tag+'.entry')).write_bytes(entry);(args.output/(tag+'.inputs')).write_bytes(buttons)
            for target in targets:target.begin(match,entry)
            nes=NesFight(match,entry,invincible=False);previous=entry
            events=[];first=None;history=[];matched=0;shown_pose=84;shown_getup=83;shown_referee=128
            recovered=False;normal_recovery_update=None
            for tick,button in enumerate(buttons,1):
                if previous[0] in (0x40,0xfd,0xfe):
                    first=dict(update=tick,kind='reference-left-fight',engine_state=previous[0]);break
                expected=nes.frame(button)
                results=[target.frame(button) for target in targets]
                if results[0]!=results[1]:
                    diff=[i for i,(a,b) in enumerate(zip(results[0][0],results[1][0])) if a!=b]
                    first=dict(update=tick,kind='C-versus-ASM',physical_addresses=diff,
                               mirrors_C=results[0][1],mirrors_ASM=results[1][1]);break
                actual=expand(results[1][0])
                diffs={name:dict(ROM=fuzz.value(name,expected,addresses),AVR=fuzz.value(name,actual,addresses))
                       for name,addresses in fields.items() if fuzz.value(name,expected,addresses)!=fuzz.value(name,actual,addresses)}
                queued=int(bool(previous[0x60]) and not previous[0x60]&128)
                if queued:shown_pose,shown_getup,shown_referee=(previous[a] for a in (0x61,0x70,0x71))
                display=dict(shown_pose=shown_pose,shown_patch=queued,shown_scroll=previous[0x15],
                             shown_getup=shown_getup,shown_referee=shown_referee)
                for name,want in display.items():
                    if results[1][1][name]!=want:diffs[name]=dict(ROM=want,AVR=results[1][1][name])
                projections=dict(mac_hearts=expected[0x323]*10+expected[0x324],mac_stars=expected[0x342],
                                 mac_stamina=expected[0x392],mac_timer=expected[0x52],vm_timer=expected[0x52],
                                 mac_connected=int(bool(expected[0x58]) and not expected[0x58]&128),
                                 vm_connected=int(bool(expected[0x58]) and not expected[0x58]&128))
                for name,want in projections.items():
                    if results[1][1][name]!=want:diffs['mirror_'+name]=dict(ROM=want,AVR=results[1][1][name])
                history.append(dict(update=tick,input=button,ROM={hex(a):expected[a] for a in (0x50,0x51,0x61,0xbc,0x98,0x328,0x329,0x32a)},
                                    AVR={hex(a):actual[a] for a in (0x50,0x51,0x61,0xbc,0x98,0x328,0x329,0x32a)}))
                if diffs:first=dict(update=tick,kind='ROM-versus-AVR',fields=diffs);break
                if previous[0xbc] and not expected[0xbc]:events.append(dict(update=tick,event='exhausted'))
                if not previous[0xbc] and expected[0xbc]:
                    recovered=True
                    events.append(dict(update=tick,event='recovered',contact=expected[0x98],hearts=expected[0x321]*10+expected[0x322]))
                if recovered and normal_recovery_update is None and expected[0xbc] and expected[0x50]&127==1 and projections['mac_hearts']>0 and display['shown_pose'] in (0,1):
                    normal_recovery_update=tick
                previous=expected;matching+=1;matched+=1
            for target in targets:assert bytes(target.bus.image)==images[match]
            if first is None and args.require_recovery and scenario!='fresh' and normal_recovery_update is None:
                first=dict(update=len(buttons),kind='recovery-did-not-reach-displayed-normal-neutral')
            case=dict(match=match,scenario=scenario,profile=args.profile,requested_updates=len(buttons),matching_updates=matched,
                      events=events,normal_recovery_update=normal_recovery_update,first_difference=first,recent_updates=history[-16:])
            cases.append(case);(args.output/(tag+'.json')).write_text(json.dumps(case,indent=2)+'\n')
            print(tag,matched,first,events,flush=True)
            (args.output/'progress.json').write_text(json.dumps(cases,indent=2)+'\n')
            if first:break
        if cases[-1]['first_difference']:break
    for path in (Path(__file__),ROOT/'tools/pose_avr_test_cpu.py',ROOT/'tools/native_cache_spi.py',
                 ROOT/'tools/nes_fight_reference.py',ROOT/'tools/fuzz_fight_states.py',ROOT/'tools/fuzz_mac_motion.py',
                 ROOT/'tools/fuzz_fight_reactions.py',ROOT/'assets/punchout.nes'):bind(path)
    for path,digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest,path
    passed=len(cases)==len(args.matches)*len(args.scenarios) and all(c['first_difference'] is None for c in cases)
    report=dict(passed=passed,component_only=True,full_core_logic_executed=True,assembly_Mac_mechanics_integrated=True,
                resynchronization=False,invincible=False,full_native_frontend=False,ship_eligible=False,
                seed=args.seed,matching_updates=matching,core_bytes=targets[0].size,compared_fields=fields,
                prior_queue_display_mirrors_verified=passed,
                gameplay_mirrors_verified=passed,recovery_required=args.require_recovery,
                statistics=[dict(compiler=t.report['compiler'],ASM=t.report['assembly_Mac_mechanics'],calls=dict(t.calls),clocks=dict(t.clocks),
                                 maximum_clocks=dict(t.maxclocks),maximum_stack_bytes=t.stack,flash=t.report['flash_bytes']) for t in targets],
                field469_verified=False,whole_bout_pacing_verified=False,full_movement_mechanics_verified=False,
                cases=cases,source_bindings=bindings)
    (args.output/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
    print('PASS' if passed else 'FAIL','actual packed core',matching,'ROM-matching updates',flush=True)
    return 0 if passed else 1


if __name__=='__main__':raise SystemExit(main())
