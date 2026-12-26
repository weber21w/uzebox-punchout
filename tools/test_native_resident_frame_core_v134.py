#!/usr/bin/env python3
"""Compare flash/resident-script ASM-Mac cores with fresh executed-ROM updates."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def variant(source):
    def change(old, new):
        nonlocal source
        assert source.count(old) == 1, (old, source.count(old))
        source = source.replace(old, new)

    change('import random\n', 'import random\nimport subprocess\nfrom avr_tools import tool\nfrom generate_native_resident_frame_scripts_v134 import describe\n')
    change("    parser.add_argument('--require-recovery',action='store_true')",
           "    parser.add_argument('--require-recovery',action='store_true')\n    parser.add_argument('--layouts',type=Path,default=ROOT/'build/native-immutable-reuse-allocated-v113')")
    change("images={match:bind(ROOT/f'build/native-referee-ready-allocated-v75/fight-{match:02}.bin') for match in args.matches}",
           "images={match:bind(args.layouts/f'fight-{match:02}.bin') for match in args.matches}\n    layouts={match:json.loads(bind(args.layouts/f'fight-{match:02}.json')) for match in args.matches}")
    change("            self.offsets=dict(zip(MIRRORS,offsets[2:]));", '''            self.offsets=dict(zip(MIRRORS,offsets[2:]))
            # Compile only constants against the exact target headers/flags.
            # This probe is separate from, and never modifies, either ELF.
            label='resident' if self.report.get('resident_original_frame_scripts') else 'flash'
            probe=args.output/(label+'-layout.c');obj=probe.with_suffix('.o');binary=probe.with_suffix('.bin')
            probe.write_text('#include <stddef.h>\\n#include "PlayableStorage.h"\\n#include "PunchOutCore.h"\\n'
                '__attribute__((used,section(".layout"))) const u16 layout[]={offsetof(PunchOutCore,bank0_framecmd_vm),'
                'sizeof(PO_FrameCommandVM),offsetof(PO_FrameCommandVM,stream),offsetof(PO_FrameCommandVM,source_addr)};\\n')
            flags=[flag for flag in self.report['C_flags'] if flag!='-flto']
            subprocess.run([tool('avr-gcc'),*flags,'-c',str(probe),'-o',str(obj)],check=True)
            subprocess.run([tool('avr-objcopy'),'-O','binary','-j','.layout',str(obj),str(binary)],check=True)
            bind(probe);bind(obj);raw=bind(binary);assert len(raw)==8
            self.vm_offset,self.vm_size,self.vm_stream,self.vm_source=[int.from_bytes(raw[i:i+2],'little') for i in range(0,8,2)]
            assert self.vm_stream==4 and self.vm_source==6
            self.frame_banks={}
            for bank in range(6):
                _,begin,end,data=describe(bind(ROOT/f'src/PunchOutBank{bank}FrameCommands.c').decode())
                base=None if self.report.get('resident_original_frame_scripts') else self.flash.find(data)
                assert base is None or base>=0,(bank,'flash ROM script not found')
                self.frame_banks[bank]=(begin,end,base)
            self.clocks=Counter();''')
    change("            self.memory=bytearray(65536);", "            self.match=match\n            self.memory=bytearray(65536);")
    change('            return raw,mirror', '''            vm=bytearray(self.memory[self.core+self.vm_offset:self.core+self.vm_offset+self.vm_size])
            pointer=int.from_bytes(vm[self.vm_stream:self.vm_stream+2],'little')
            source=int.from_bytes(vm[self.vm_source:self.vm_source+2],'little')
            if pointer:
                bank=layouts[self.match]['opponent_ROM_bank']['bank']
                begin,end,base=self.frame_banks[bank]
                assert begin<=source<end,(self.match,'VM source outside bank',source)
                expected=source if base is None else base+source-begin
                assert pointer==expected,(self.match,'VM pointer provenance',pointer,expected)
                vm[self.vm_stream:self.vm_stream+2]=source.to_bytes(2,'little')
            mirror['normalized_frame_VM']=tuple(vm)
            return raw,mirror''')
    change("    assert not targets[0].report['assembly_Mac_mechanics'] and targets[1].report['assembly_Mac_mechanics']",
           "    assert all(t.report['assembly_Mac_mechanics'] for t in targets)\n    assert not targets[0].report.get('resident_original_frame_scripts') and targets[1].report['resident_original_frame_scripts']\n    assert (targets[0].vm_offset,targets[0].vm_size)==(targets[1].vm_offset,targets[1].vm_size)")
    change('    for path,digest in bindings.items():', '''    bind(ROOT/'tools/test_native_mac_core_avr.py')
    bind(ROOT/'tools/generate_native_resident_frame_scripts_v134.py')
    for case in cases:
        tag=f"m{case['match']:02}-{case['scenario']}-{case['profile']}"
        for suffix in ('.entry','.inputs','.json'):bind(args.output/(tag+suffix))
    for path,digest in bindings.items():''')
    change('full_core_logic_executed=True,', 'full_core_logic_executed=True,resident_frame_scripts_executed=True,complete_frame_VM_state_and_pointer_provenance_compared=True,')
    return source


if __name__ == '__main__':
    path = ROOT / 'tools/test_native_mac_core_avr.py'
    exec(compile(variant(path.read_text()), str(path), 'exec'),
         dict(__name__='__main__', __file__=str(Path(__file__))))
