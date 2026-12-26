#!/usr/bin/env python3
"""Execute packed ASM Mac dispatch/input with actual allocated SPI scripts.

Opponent/contact/reward stages are absent. Renderer acknowledgement is an
explicit equal stimulus on both sides. Trajectories never resynchronize RAM.
All retained state is compared with original-ROM execution at each update.
This is movement-stage integration, not a whole-bout or physical pacing proof.
"""
import argparse
import hashlib
import json
from pathlib import Path
import random
import re
import subprocess

from avr_tools import tool
from mini6502 import CPU
from pose_avr_test_cpu import load, run
from native_cache_spi import CacheSPI
from probe_native_mac_packed import references
from generate_native_mac_packed_input import generate

ROOT = Path(__file__).resolve().parents[1]
RAM, SIZE = 0x500, 0x800
PHYSICAL = 816


def packed(value):
    return value[:256]+value[0x300:0x400]+value[0x4d0:0x600]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--frames', type=int, default=96)
    parser.add_argument('--random-streams', type=int, default=32)
    parser.add_argument('--trace',type=int,choices=(0,1),default=0)
    parser.add_argument('--layouts',type=Path,default=ROOT/'build/native-referee-ready-allocated-v75')
    args = parser.parse_args()
    assert args.frames >= 24
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    (out/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n')
    bindings = {}

    def bind(path,expected=None):
        path = Path(path).resolve()
        raw = path.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        assert expected is None or digest == expected,path
        assert bindings.get(str(path),digest) == digest, path
        bindings[str(path)] = digest
        return raw

    prg = bind(ROOT/'assets/punchout.nes')[16:131088]
    sequence = bind(ROOT/'src/PunchOutMacSequenceData.h').decode().split('{',1)[1]
    assert bytes(int(v,16) for v in re.findall(r'0x([0-9A-F]{2})',sequence)) == prg[11*8192+0x1800:12*8192]
    rng = random.Random(0x4698302)
    assert bind(ROOT/'src/NativeMacPackedInputBase.inc').decode() == generate()
    allocated = json.loads(bind(args.layouts/'validation.json'))
    assert allocated['passed']
    images = []
    script_regions = []
    for match in range(14):
        image = bind(args.layouts/f'fight-{match:02}.bin')
        layout = json.loads(bind(args.layouts/f'fight-{match:02}.json'))
        assert len(image) == 131072 and hashlib.sha256(image).hexdigest() == layout['sha256']
        map_at = int.from_bytes(image[31232+321:31232+325],'little')
        regions = []
        for page in range(8):
            physical = int.from_bytes(image[map_at+(0x40+page)*2:map_at+(0x40+page)*2+2],'little')*256
            assert physical+256 <= 131072
            assert image[physical:physical+256] == prg[11*8192+0x1800+page*256:11*8192+0x1900+page*256]
            regions.extend(range(physical,physical+256))
        regions.extend(range(31232+321,31232+325))
        regions.extend(range(map_at+0x80,map_at+0x90))
        images.append(image)
        script_regions.append(set(regions))
    stub = out/'uzebox.h'
    stub.write_text('#pragma once\n#include <stdint.h>\n'
        'typedef uint8_t u8;typedef int8_t s8;typedef uint16_t u16;typedef int16_t s16;\n'
        'typedef uint32_t u32;typedef int32_t s32;\n')
    compiler = subprocess.check_output([tool('avr-gcc'),'--version'],text=True).splitlines()[0]
    flags = ['-mmcu=atmega644','-Os','-flto','-ffunction-sections','-fdata-sections',
             '-DPO_MAC_SEQUENCE_TRACE='+str(args.trace),'-DPO_MAC_SEQUENCE_SPI=1',
             '-DPO_ROM_MAC_MOTION=1','-DPO_SHARED_SCENE_READ=1',
             '-I'+str(out),'-I'+str(ROOT/'src'),'-I'+str(ROOT/'kernel')]
    compat = []
    if int(subprocess.check_output([tool('avr-gcc'),'-dumpversion'],text=True).split('.')[0]) >= 16:
        header = out/'compat.h'
        header.write_text('#include <stdint.h>\ntypedef __int24 int24_t;typedef __uint24 uint24_t;\n')
        bind(header)
        compat = ['-include',str(header)]
    packed_header = out/'PackedMovement.h'
    packed_header.write_text('''#pragma once
#include "PlayableStorage.h"
extern u8 po_packed_discarded;
static inline u8 *PO_PackedRef(u8 *ram,u16 address){
    u16 index=PO_PackedIndex(address);
    if(index<PO_PACKED_BYTES)return ram+index;
    po_packed_discarded=0;return &po_packed_discarded;
}
''')
    shim = out/'io.c'
    shim.write_text('#include <uzebox.h>\nvolatile u8 po_epoch,po_opponent,po_error;\nu8 po_packed_discarded;\n')
    objects = []
    sources = [ROOT/'src'/name for name in ('NativeMacPackedInputABI.s','NativePackedMacFrame.s',
        'PunchOutInput.c','PunchOutMacSequence.c','PunchOutNativeFight.c','PlayableStorage.c',
        'TrainingRow.s','CrowdBlend.s')]+[ROOT/'kernel/spiram.s',shim]
    for path in sources:
        bind(path)
        name = path.name
        extra = ['-x','assembler-with-cpp'] if path.suffix == '.s' else list(compat)
        if name in ('PunchOutInput.c','PunchOutMacSequence.c','PunchOutNativeFight.c'):
            generated = out/name
            generated.write_text('#include "PackedMovement.h"\n'+references(path.read_text(),('ram','r')))
            path = generated
            bind(path)
        if name in ('PunchOutInput.c','PunchOutNativeFight.c'):
            extra += ['-DPO_Input_SelectFight=PO_ReferenceInput_SelectFight',
                      '-DPO_Input_Poll=PO_ReferenceInput_Poll']
        if name == 'PunchOutNativeFight.c':
            extra += ['-DPO_NativeFight_MacFrame=PO_CFight_MacFrame']
        obj = out/(path.stem+'.o')
        subprocess.run([tool('avr-gcc'),*flags,*extra,'-c',str(path),'-o',str(obj)],check=True)
        objects.append(obj)
    elf,binary = out/'movement.elf',out/'movement.bin'
    subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-flto','-nostdlib',
        # TableWord's naked ASM calls TableByte by name. Keep that symbol
        # visible to GCC16 LTO even if all ordinary C callers are inlined.
        '-Wl,--relax,--gc-sections,-e,PO_NativePackedMac_Frame,-u,PO_CFight_MacFrame,-u,PO_ReferenceInput_Poll,-u,PO_Input_Poll,-u,PO_TableReset,-u,PO_TableByte',
        *map(str,objects),'-lc','-lgcc','-o',str(elf)],check=True)
    subprocess.run([tool('avr-objcopy'),'-O','binary',str(elf),str(binary)],check=True)
    bind(elf)
    flash = bind(binary).ljust(65536,b'\0')
    program,symbols = load(elf)
    # Prove the candidate's actual linked MacFrame reaches the ASM selector;
    # LTO may inline the C reference, but it cannot inline the assembly.
    # GCC16 emits local labels separated by blank lines inside a function.
    # Use its ELF function size and decoded targets, not text paragraphs.
    sizes = [int(line.split()[1],16) for line in
             subprocess.check_output([tool('avr-nm'),'-S',str(elf)],text=True).splitlines()
             if line.split()[-1] == 'PO_NativePackedMac_Frame']
    assert len(sizes) == 1
    frame_start = symbols['PO_NativePackedMac_Frame']
    assert any(frame_start <= pc < frame_start+sizes[0]
               and op in ('call','rcall') and target == symbols['PO_Input_SelectFight']
               for pc,(op,operands,width,target) in program.items())
    visited = set()
    outcomes = set()
    assert symbols['PO_Input_Poll'] == symbols['PO_NativeMacPackedInput_Poll']
    assert symbols['PO_Input_SelectFight'] == symbols['PO_NativeMacPackedInput_SelectFight']
    assert 'po_mac_sequence_data' not in symbols
    stats = {name:dict(calls=0,total_clocks=0,maximum_clocks=0,maximum_stack_bytes=0)
             for name in ('PO_ReferenceInput_Poll','PO_Input_Poll','PO_CFight_MacFrame','PO_NativePackedMac_Frame','PO_TableReset')}
    cases = []
    matching = 0
    input_digest,result_digest = hashlib.sha256(),hashlib.sha256()
    transfers = retries = 0
    minimum_SPI_read_gap = 999999
    matches_seen = set()
    data_start,data_end,bss_end = (symbols[n]&65535 for n in ('__data_start','__data_end','__bss_end'))
    load_start = symbols['__data_load_start']
    # Whole retained RAM is checked. Optional omitted dispatch trace affects
    # only EE/EF; $4c9 is outside packed RAM. $410 aliases unused $62.
    ignored = {0x62} | ({0xee,0xef} if not args.trace else set())

    def observed(value):
        value = bytearray(packed(value))
        for address in ignored:
            value[address] = 0
        return bytes(value)
    contexts = {}

    class Bus(bytearray):
        def __init__(self,state):
            super().__init__(65536)
            self[:SIZE] = state
            self[0xa000:] = prg[13*8192:]
            self.bank(7)

        def bank(self,bank):
            self[0x8000:0xa000] = prg[(bank&15)*8192:((bank&15)+1)*8192]

        def __setitem__(self,address,value):
            if address == 0xafff:
                self.bank(value)
            else:
                super().__setitem__(address,value)

    def rom_call(memory,address):
        cpu = CPU(memory)
        cpu.pc,cpu.depth = address,1
        cpu.push(0x6f)
        cpu.push(0xff)
        for _ in range(20000):
            if cpu.pc == 0x7000:
                return
            visited.add(cpu.pc)
            assert cpu.step(), ('unexpected return',address)
        raise AssertionError(('ROM loop',hex(cpu.pc)))

    def avr_call(memory,entry,buttons=0,*,logical_size=SIZE,pointer=RAM,expected_status=0):
        nonlocal transfers,retries,minimum_SPI_read_gap
        context = contexts[id(memory)]
        bus = context['bus']
        origin = context['clock']

        def receive(address,clock):
            nonlocal transfers,retries
            value = bus.read(address,origin+clock)
            if address == 0x4e:
                transfers += 1
                if context['armed']:
                    context['armed'] = False
                    at = symbols['po_epoch']&65535
                    memory[at] = (memory[at]+1)&255
                    retries += 1
                    return value^128
            return value

        registers = {r:rng.randrange(256) for r in (*range(2,18),28,29)}
        registers.update({24:pointer&255,25:pointer>>8,22:logical_size&255,23:logical_size>>8,20:buttons})
        final = {}
        _,clocks,_,writes,reads = run(program,symbols[entry],memory,0,0,0,0,
            registers=registers,registers_out=final,flash=flash,hardware_stack=True,max_steps=500000,
            io_read=receive,io_write=lambda address,value,clock:bus.write(address,value,origin+clock))
        context['clock'] += clocks+32
        assert final[1] == 0 and all(final[r] == registers[r] for r in (*range(2,18),28,29)), (entry,'ABI')
        assert memory[0x5d:0x5f] == (4351).to_bytes(2,'little')
        allowed = set(range(RAM,RAM+PHYSICAL))|set(range(0x20,0x60))|set(range(0xe00,4352))|set(range(data_start,bss_end))
        assert set(writes) <= allowed and set(reads) <= allowed, (entry,'bounds',set(reads)-allowed)
        assert memory[RAM-16:RAM] == b'\xa5'*16 and memory[RAM+PHYSICAL:RAM+PHYSICAL+16] == b'\xa5'*16
        assert bus.port&16 and bus.pending is None and not bus.stores
        assert not memory[symbols['po_error']&65535], (entry,'storage error')
        minimum_SPI_read_gap = min(minimum_SPI_read_gap,bus.minimum_read_gap)
        metric = stats[entry]
        metric['calls'] += 1
        metric['total_clocks'] += clocks
        metric['maximum_clocks'] = max(metric['maximum_clocks'],clocks)
        stack = [at for at in writes if at>=0xe00]
        metric['maximum_stack_bytes'] = max(metric['maximum_stack_bytes'],4352-min(stack) if stack else 0)
        if entry in ('PO_CFight_MacFrame','PO_NativePackedMac_Frame'):
            assert final[24] == expected_status, (entry,'sequence error',final[24],expected_status)
        return final[24]

    def trajectory(label,buttons,status=0x81,tired=False,contact=0):
        nonlocal matching
        match = len(cases)%14
        matches_seen.add(match)
        initial = bytearray(SIZE)
        initial[4] = 255
        initial[2] = initial[0xd] = 7
        initial[0x50] = status
        initial[0xbc] = int(not tired)
        initial[0x342] = 3
        initial[0x348] = 2
        initial[0x18] = 0x5d
        initial[0x15] = 176
        initial[0x4a] = initial[0x4b] = 1
        memory = Bus(initial)
        targets = []
        for _ in range(2):
            target = bytearray(65536)
            target[RAM-16:RAM+PHYSICAL+16] = b'\xa5'*(PHYSICAL+32)
            target[RAM:RAM+PHYSICAL] = packed(initial)
            if data_end>data_start:
                target[data_start:data_end] = flash[load_start:load_start+data_end-data_start]
            target[0x5d:0x5f] = (4351).to_bytes(2,'little')
            target[0x22] = 0xb5
            target[symbols['po_opponent']&65535] = match
            target[symbols['po_epoch']&65535] = 77
            contexts[id(target)] = dict(bus=CacheSPI(bytearray(images[match]),target),
                                       clock=0,armed=len(cases)%19==0)
            avr_call(target,'PO_TableReset')
            contexts[id(target)]['armed'] = len(cases)%7==0
            targets.append(target)
        states, poses, positions = set(), set(), set()
        # Equal external stimuli: acknowledge each resolved pose; optionally
        # resolve the script's contact wait. No RAM is copied between targets.
        for tick,buttons_now in enumerate(buttons):
            for target,bias in ((memory,0),(targets[0],RAM),(targets[1],RAM)):
                target[bias+0x60] = 0
                if contact and target[bias+0x58]&128:
                    target[bias+0x58] = contact
            before = bytes(memory[:SIZE])
            memory[0xd0] = buttons_now
            rom_call(memory,0xafc4)
            rom_call(memory,0xaa87)
            expected = bytes(memory[:SIZE])
            results = []
            for index,target in enumerate(targets):
                avr_call(target,'PO_ReferenceInput_Poll' if index == 0 else 'PO_Input_Poll',buttons_now)
                avr_call(target,'PO_CFight_MacFrame' if index == 0 else 'PO_NativePackedMac_Frame')
                actual = bytes(target[RAM:RAM+PHYSICAL])
                comparison = bytearray(actual)
                for address in ignored:
                    comparison[address] = 0
                if bytes(comparison) != observed(expected):
                    differences = [a for a in range(PHYSICAL) if comparison[a] != observed(expected)[a]]
                    failure = dict(label=label,tick=tick,buttons=buttons_now,target=index,
                                   match=match,differences=[dict(packed_address=a,actual=actual[a],ROM=observed(expected)[a]) for a in differences[:32]])
                    (out/'failure.json').write_text(json.dumps(failure,indent=2)+'\n')
                    (out/'failure-entry.bin').write_bytes(initial)
                    (out/'failure-inputs.bin').write_bytes(buttons)
                    (out/'failure-before.bin').write_bytes(before)
                    raise AssertionError(failure)
                results.append(bytes(comparison))
            assert results[0] == results[1]
            outcomes.add(memory[0x50]&127)
            states.add(memory[0x50]&127)
            poses.add(memory[0x61])
            positions.add(memory[0x15])
            input_digest.update(bytes((buttons_now,))+before)
            result_digest.update(results[1])
            matching += 1
        for target in targets:
            context = contexts.pop(id(target))
            bus = context['bus']
            assert bytes(bus.image) == images[match] and not bus.stores
            assert set(bus.reads) <= script_regions[match], ('unexpected SPI region',match,set(bus.reads)-script_regions[match])
            assert not context['armed'], ('unused script fault',label,match)
        cases.append(dict(label=label,frames=len(buttons),status=status,tired=tired,contact_stimulus=contact,match=match,
                          observed_statuses=sorted(states),observed_poses=sorted(poses),
                          observed_positions=sorted(positions),final_status=memory[0x50]&127))
        if len(cases)%16 == 0:
            print('PASS linked ROM/C/ASM movement',len(cases),'trajectories',matching,'updates',flush=True)

    for side in (1,2):
        for vertical in (4,8):
            for lag in range(-4,5):
                for tired in (False,True):
                    buttons = bytearray(args.frames)
                    for tick in range(args.frames):
                        # Hold through the full dodge/return script,
                        # release one component, re-add, reverse, then release.
                        side_on,vertical_on = 4+max(lag,0),4+max(-lag,0)
                        if side_on<=tick<36: buttons[tick] |= side
                        if vertical_on<=tick<36: buttons[tick] |= vertical
                        if 36<=tick<40: buttons[tick] = vertical
                        if 40<=tick<44: buttons[tick] = side|vertical
                        if 44<=tick<48: buttons[tick] = (side^3)|vertical
                    trajectory(f'diagonal/{side}/{vertical}/{lag}/{int(tired)}',buttons,tired=tired)
    for direction in (1,2,4,5,6,9,10):
        for hold in (2,12,40):
            for tired in (False,True):
                buttons = (bytes(4)+bytes((direction,))*hold+bytes(args.frames))[:args.frames]
                trajectory(f'hold/{direction}/{hold}/{int(tired)}',buttons,tired=tired)
    for tired in (False,True):
        buttons = (bytes(4)+bytes((4,))*3+bytes(3)+bytes((4,))*4+bytes(args.frames))[:args.frames]
        trajectory(f'duck/{int(tired)}',buttons,tired=tired)
    for status in (*range(1,15),*range(16,22),0x40,0x41,0x42):
        for contact in (1,2):
            trajectory(f'status/{status:02x}/{contact}',bytes(args.frames),status=status|128,contact=contact)
    for index in range(args.random_streams):
        buttons = bytearray()
        while len(buttons)<args.frames:
            value = rng.choice((0,1,2,4,5,6,8,9,10,16,64,128,72,136,192,200))
            buttons.extend(bytes((value,))*rng.choice((1,2,3,4,8,12,20)))
        trajectory(f'fuzz/{index}',buttons[:args.frames],tired=bool(index&1),contact=1+(index&1))

    # Exact C API guards and bank restoration on downstream errors. These
    # are defined port API cases, not claims about ROM attract-mode support.
    guard_cases = []
    checks = [(0,SIZE,255,0,0,0,1)]
    checks += [(RAM,size,255,0,0,0,1 if size<SIZE else 0) for size in (0,1,0x7ff,0x800,0xffff)]
    checks += [(RAM,SIZE,attract,0,0,0,4) for attract in (0,1,0x7f,0xfe)]
    checks += [(RAM,SIZE,255,status,0,0,2) for status in (0x80,0x8f)]
    checks += [(RAM,SIZE,255,0,0x80,255,2)]
    for pointer,size,attract,status,request,pose,want in checks:
        results = []
        for entry in ('PO_CFight_MacFrame','PO_NativePackedMac_Frame'):
            target = bytearray(65536)
            target[RAM-16:RAM+PHYSICAL+16] = b'\xa5'*(PHYSICAL+32)
            target[RAM:RAM+PHYSICAL] = bytes(PHYSICAL)
            target[RAM+4] = attract
            target[RAM+2] = 5
            target[RAM+13] = 77
            target[RAM+0x50] = status
            target[RAM+0x60] = request
            target[RAM+0x61] = pose
            if data_end>data_start:
                target[data_start:data_end] = flash[load_start:load_start+data_end-data_start]
            target[0x5d:0x5f] = (4351).to_bytes(2,'little')
            target[0x22] = 0xb5
            contexts[id(target)] = dict(bus=CacheSPI(bytearray(images[0]),target),clock=0,armed=False)
            before = bytes(target[RAM:RAM+PHYSICAL])
            actual = avr_call(target,entry,logical_size=size,pointer=pointer,expected_status=want)
            after = bytes(target[RAM:RAM+PHYSICAL])
            if not pointer or size<SIZE or attract!=255:
                assert after == before, ('API rejection changed RAM',entry)
            else:
                assert after[13] == 5, ('bank not restored',entry,want)
            results.append((actual,after))
            context = contexts.pop(id(target))
            assert not context['bus'].reads and not context['bus'].stores
        assert results[0] == results[1], ('API guard mismatch',pointer,size,attract,status)
        guard_cases.append(dict(pointer=pointer,logical_size=size,attract=attract,status=status,
                                request=request,pose=pose,result=want))

    for path in (Path(__file__),ROOT/'src/NativeMacInput.h',ROOT/'src/PunchOutInput.h',
                 ROOT/'src/NativeMacInput.s',ROOT/'src/NativeMacPackedInput.s',
                 ROOT/'src/NativeMacPackedInput.h',ROOT/'src/NativePackedMacFrame.h',
                 ROOT/'src/PlayableStorage.h',ROOT/'src/TripletAssets.h',
                 ROOT/'tools/generate_native_mac_packed_input.py',ROOT/'tools/probe_native_mac_packed.py',
                 ROOT/'tools/native_cache_spi.py',ROOT/'tools/test_native_packet_raster.py',
                 ROOT/'src/PunchOutMacSequence.h',ROOT/'src/PunchOutNativeFight.h',
                 ROOT/'src/PunchOutMacPoseData.h',ROOT/'src/PunchOutNativeRewards.h',
                 ROOT/'tools/mini6502.py',ROOT/'tools/pose_avr_test_cpu.py',ROOT/'tools/avr_tools.py',stub,packed_header):
        bind(path)
    for path,digest in bindings.items():
        assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == digest, path
    input_states = sorted({state for case in cases if not case['label'].startswith('status/')
                           for state in case['observed_statuses']})
    if args.frames >= 96:
        # ROM human selection emits3/5. States4/6 share their stream pointers
        # but cannot be demanded from this input path. Assert actual endpoint
        # poses and travel on each isolated side-hold instead of inventing
        # an additional input state. Return must reach normal/tired neutral.
        assert {3,5,7,14} <= set(input_states), ('input-driven dodge/guard/duck coverage',input_states)
        for case in cases:
            parts = case['label'].split('/')
            if parts[0] == 'hold' and int(parts[1]) in (1,2):
                right = int(parts[1]) == 1
                assert (3 if right else 5) in case['observed_statuses'], case
                assert (97 if right else 96) in case['observed_poses'], case
                assert (153 if right else 199) in case['observed_positions'], case
                assert case['final_status'] == (2 if case['tired'] else 1), case
    result = dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,
                  compiler=compiler,seed=0x4698302,trajectories=len(cases),matching_updates=matching,
                  frames_per_trajectory=args.frames,random_streams=args.random_streams,
                  actual_original_ROM_and_C_AVR_and_ASM_AVR=True,
                  actual_candidate_MacFrame_calls_ASM_selection=True,assembly_packed_MacFrame=True,
                  C_API_guard_and_error_bank_restore_cases=len(guard_cases),API_cases=guard_cases,
                  packed_RAM_bytes=PHYSICAL,retained_RAM_except_ignored_bytes_verified=True,
                  ignored_packed_bytes=sorted(ignored),dispatch_trace=bool(args.trace),
                  matches_executed=sorted(matches_seen),all14_script_images_equal_ROM=True,
                  real_kernel_SPI_and_sparse_reader=True,epoch_corruptions_retried=retries,
                  SPI_receive_bytes=transfers,minimum_SPI_read_gap=minimum_SPI_read_gap,
                  unchanged_SPI_images=True,capacity=131072,
                  resynchronization=False,explicit_renderer_acknowledgement=True,
                  explicit_contact_wait_stimuli=True,original_motion_script_in_flash=False,
                  production_SPI_script_timing_verified=False,statistics=stats,
                  observed_script_statuses=sorted(outcomes),visited_ROM_instructions=len(visited),
                  input_driven_script_statuses=input_states,
                  input_driven_dodge_guard_duck_coverage_verified=args.frames>=96,
                  input_stream_sha256=input_digest.hexdigest(),result_stream_sha256=result_digest.hexdigest(),
                  full_movement_mechanics_verified=False,field469_verified=False,
                  whole_bout_pacing_verified=False,cases=cases,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(result,indent=2)+'\n')
    print('PASS linked ROM/C/ASM movement',len(cases),'trajectories;',matching,'updates',flush=True)
    print(json.dumps(stats,indent=2))


if __name__ == '__main__':
    main()
