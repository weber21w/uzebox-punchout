#!/usr/bin/env python3
"""Build actual packed PO_Frame with selectable C or assembly Mac mechanics.

Logic integration only. Original C tables remain in flash and the real native
script/data pages use allocated SPI; no video/frontend/cartridge is produced.
The harness uses the established one-time native replay setup, never mid-bout
state repair. Production Core/MacMotion scheduling and compatibility mirrors
are compiled without replacement.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

from avr_tools import tool
from probe_native_mac_packed import references,NATIVE

ROOT=Path(__file__).resolve().parents[1]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--assembly',action='store_true')
    args=parser.parse_args();out=args.output.resolve();out.mkdir(parents=True,exist_ok=True);bindings={}
    (out/'validation.json').write_text('{"passed":false,"ship_eligible":false}\n')

    def bind(path):
        path=Path(path).resolve();raw=path.read_bytes();digest=hashlib.sha256(raw).hexdigest()
        assert bindings.get(str(path),digest)==digest,path
        bindings[str(path)]=digest;return raw

    stub=out/'uzebox.h'
    stub.write_text('#pragma once\n#include <stdint.h>\ntypedef uint8_t u8;typedef int8_t s8;typedef uint16_t u16;typedef int16_t s16;typedef uint32_t u32;typedef int32_t s32;\n')
    storage=out/'PlayableStorage.h'
    storage.write_text(bind(ROOT/'src/PlayableStorage.h').decode()+'''
extern u8 po_packed_discarded;
static inline u8 *PO_PackedRef(u8 *ram,u16 address){
 u16 index=PO_PackedIndex(address);
 if(index<PO_PACKED_BYTES)return ram+index;
 po_packed_discarded=0;return &po_packed_discarded;
}
''')
    for path in (ROOT/'src').glob('PunchOut*.h'):
        code=bind(path).decode().replace('u8 ram[PO_RAM_SIZE];','u8 ram[PO_PACKED_BYTES];')
        (out/path.name).write_text(code)
    for path in (ROOT/'src').glob('PunchOut*.inc'):
        (out/path.name).write_text('#include "PlayableStorage.h"\n'+references(bind(path).decode(),('po->ram','ram','r')))
    units=[]
    for path in sorted((ROOT/'src').glob('PunchOut*.c')):
        native=path.stem in {'PunchOut'+name for name in NATIVE}
        if not native and any(name in path.name for name in ('Native','MacSequence','Input','RenderStub','Progress')):continue
        if args.assembly and path.name in ('PunchOutInput.c','PunchOutMacSequence.c'):continue
        code=references(bind(path).decode(),('po->ram','ram','r') if native or path.name=='PunchOutCore.c' else ('po->ram','ram'))
        code=code.replace('memset(po->ram, 0, PO_RAM_SIZE)','memset(po->ram, 0, PO_PACKED_BYTES)')
        generated=out/('Core.c' if path.name=='PunchOutCore.c' else path.name)
        generated.write_text('#include "PlayableStorage.h"\n'+code)
        if path.name!='PunchOutCore.c':units.append(generated)
    harness=out/'core_test.c'
    harness.write_text('''#include <stddef.h>
#include "Core.c"
volatile u8 po_opponent,po_error,po_epoch;
u8 po_packed_discarded;
const u16 po_core_offsets[] PROGMEM={sizeof(PunchOutCore),offsetof(PunchOutCore,ram),
 offsetof(PunchOutCore,mac_action),offsetof(PunchOutCore,mac_action_timer),offsetof(PunchOutCore,mac_punch_connected),
 offsetof(PunchOutCore,mac_vm.action),offsetof(PunchOutCore,mac_vm.timer),offsetof(PunchOutCore,mac_vm.punch_connected),
 offsetof(PunchOutCore,mac_vm.last_input_now),offsetof(PunchOutCore,mac_vm.last_input_pressed),
 offsetof(PunchOutCore,mac_vm.last_punch_kind),offsetof(PunchOutCore,mac_vm.last_event),offsetof(PunchOutCore,mac_vm.last_result),
 offsetof(PunchOutCore,round_flow.phase),offsetof(PunchOutCore,mac_hearts),offsetof(PunchOutCore,mac_stars),
 offsetof(PunchOutCore,mac_stamina),offsetof(PunchOutCore,fight_frame),offsetof(PunchOutCore,input_now),
 offsetof(PunchOutCore,input_prev),offsetof(PunchOutCore,input_pressed),offsetof(PunchOutCore,input_released),
 offsetof(PunchOutCore,round_flow.lock_normal_logic)};
u16 PO_CoreTest_Size(void){return sizeof(PunchOutCore);}
u16 PO_CoreTest_Begin(PunchOutCore *po,u8 match,u8 *entry){
 memset(po,0,sizeof(*po));po->rng=0x5d;PO_StartMatch(po,match);
 PO_GameplayRam_SetMacHearts(po->ram,PO_RAM_SIZE,PO_PackedRead(entry,0x323)*10+PO_PackedRead(entry,0x324));
 PO_GameplayRam_SetMacEnergy(po->ram,PO_RAM_SIZE,PO_PackedRead(entry,0x391));
 PO_GameplayRam_SetOpponentHealth(po->ram,PO_RAM_SIZE,PO_PackedRead(entry,0x398));
 PO_GameplayRam_SetMacStars(po->ram,PO_RAM_SIZE,PO_PackedRead(entry,0x342));
 if(PO_RamRead8(po,0x348)!=PO_PackedRead(entry,0x5b2))return 1;
 if(PO_PackedRead(entry,0x342))PO_RamWrite8(po,0x348,PO_PackedRead(entry,0x348));
 else if(PO_RamRead8(po,0x348)!=PO_PackedRead(entry,0x348))return 2;
 if(!PO_PackedRead(entry,0xbc)){PO_RamWrite8(po,0x50,0x82);PO_RamWrite8(po,0x328,32);PO_RamWrite8(po,0x36,4);}
 SyncGameplayFieldsFromRam(po);
 po->fight_frame=PO_PackedRead(entry,0x1e);po->input_now=PO_PackedRead(entry,0xd0);
 PO_RamWrite8(po,0x19,PO_PackedRead(entry,0x19));
 PO_RamWrite8(po,0x42,PO_PackedRead(entry,0x42));PO_RamWrite8(po,0x43,PO_PackedRead(entry,0x43));
 u16 seconds=180-(PO_PackedRead(entry,0x302)*60+PO_PackedRead(entry,0x304)*10+PO_PackedRead(entry,0x305));
 PO_GameplayRam_SetClock(po->ram,PO_RAM_SIZE,seconds/60,seconds%60,PO_PackedRead(entry,0x306));
 PO_RamWrite8(po,0x306,PO_PackedRead(entry,0x306));PO_RamWrite8(po,0x307,PO_PackedRead(entry,0x307));
 PO_RamWrite8(po,0x30a,PO_PackedRead(entry,0x30a));
 return 0;
}
void PO_CoreTest_Frame(PunchOutCore *po,u8 buttons){PO_SetInput(po,buttons);PO_Frame(po,0);}
''')
    units += [harness,ROOT/'src/PlayableStorage.c',ROOT/'src/TrainingRow.s',ROOT/'src/CrowdBlend.s',ROOT/'kernel/spiram.s']
    if args.assembly:units += [ROOT/'src/NativeMacPackedInputABI.s',ROOT/'src/NativePackedMacSequenceABI.s']
    flags=['-mmcu=atmega644','-DF_CPU=28636360UL','-Os','-std=gnu99','-flto','-ffunction-sections','-fdata-sections',
           '-fsigned-char','-ffreestanding','-fno-inline-small-functions','-fomit-frame-pointer','-mcall-prologues',
           '-DPO_DIAGNOSTICS=0','-DPO_ATLAS_RENDERER=1','-DPO_COMPLETE_ROSTER=1',
           '-DPO_ROM_MAC_MOTION=1','-DPO_ROM_OPP_PATTERN=1','-DPO_MAC_SEQUENCE_TRACE=0',
           '-DPO_MAC_SEQUENCE_SPI=1','-DPO_SHARED_SCENE_READ=1','-DPO_NATIVE_VIDEO=0',
           '-I'+str(out),'-I'+str(ROOT/'src'),'-I'+str(ROOT/'kernel')]
    compiler=subprocess.check_output([tool('avr-gcc'),'--version'],text=True).splitlines()[0]
    compat=[]
    if int(subprocess.check_output([tool('avr-gcc'),'-dumpversion'],text=True).split('.')[0])>=16:
        header=out/'compat.h';header.write_text('#include <stdint.h>\ntypedef __int24 int24_t;typedef __uint24 uint24_t;\n')
        compat=['-include',str(header)];bind(header)
    objects=[]
    for path in units:
        bind(path);obj=out/(path.stem+'.o');extra=['-x','assembler-with-cpp'] if path.suffix=='.s' else compat
        subprocess.run([tool('avr-gcc'),*flags,*extra,'-c',str(path),'-o',str(obj)],check=True);objects.append(obj)
    elf,binary=out/'core.elf',out/'core.bin'
    subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-flto','-nostdlib',
        '-Wl,--relax,--gc-sections,-e,PO_CoreTest_Frame,-u,PO_CoreTest_Size,-u,PO_CoreTest_Begin,-u,PO_TableReset,-u,PO_TableByte,-u,po_core_offsets,-Map='+str(out/'core.map'),
        *map(str,objects),'-lc','-lgcc','-o',str(elf)],check=True)
    subprocess.run([tool('avr-objcopy'),'-O','binary',str(elf),str(binary)],check=True)
    bind(elf);bind(binary)
    for path in [Path(__file__),ROOT/'tools/probe_native_mac_packed.py',stub,storage,*out.glob('*.h'),*out.glob('PunchOut*.inc')]:bind(path)
    for path,digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest,path
    result=dict(passed=True,build_only=True,runtime_verified=False,ship_eligible=False,
        compiler=compiler,assembly_Mac_mechanics=args.assembly,packed_bytes=816,
        C_flags=flags,
        flash_bytes=binary.stat().st_size,full_native_video=False,
        original_core_scheduling_compiled=True,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(result,indent=2)+'\n')
    print('BUILT packed full core',result['flash_bytes'],'flash bytes;',compiler,'ASM',args.assembly)


if __name__=='__main__':main()
