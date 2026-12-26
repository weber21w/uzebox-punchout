#!/usr/bin/env python3
"""Compare owned-cache gameplay with flash scripts and executed original ROM."""
from pathlib import Path
from test_native_resident_frame_core_v134 import variant as resident

ROOT = Path(__file__).resolve().parents[1]


def variant(source):
    source = resident(source)

    def change(old, new):
        nonlocal source
        assert source.count(old) == 1, (old, source.count(old))
        source = source.replace(old, new)

    old = "    layouts={match:json.loads(bind(args.layouts/f'fight-{match:02}.json')) for match in args.matches}"
    change(old, old + "\n    original_PRG=bind(ROOT/'assets/punchout.nes')[16:131088]")
    change("            mirror['normalized_frame_VM']=tuple(vm)", '''            if self.report.get('private_frame_cache_lookup_in_ASM'):
                assert vm[20] in (0,183)
                if vm[20]:
                    address=int.from_bytes(vm[22:24],'little')
                    assert vm[21]==self.match and 0x8000<=address<0xa000 and not address&15
                    bank=layouts[self.match]['opponent_ROM_bank']['bank']
                    expected=original_PRG[bank*8192+address-0x8000:bank*8192+address-0x8000+16]
                    assert bytes(vm[24:40])==expected,(self.match,'cache does not contain original ROM bytes')
                # Only these20 previously inactive capture bytes change ABI.
                # All active20 bytes and four remaining capture bytes compare.
                vm[20:40]=bytes(20)
            mirror['normalized_frame_VM']=tuple(vm)''')
    change('complete_frame_VM_state_and_pointer_provenance_compared=True,',
           'all_active_frame_VM_state_and_pointer_provenance_compared=True,only_cache20_to39_excluded=True,private_frame_cache_payload_and_namespace_checked=True,')
    old = "    bind(ROOT/'tools/generate_native_resident_frame_scripts_v134.py')"
    change(old, old + "\n    bind(ROOT/'tools/test_native_resident_frame_core_v134.py')\n    bind(ROOT/'tools/generate_native_frame_cache_v135.py')")
    return source


if __name__ == '__main__':
    path = ROOT / 'tools/test_native_mac_core_avr.py'
    exec(compile(variant(path.read_text()), str(path), 'exec'), dict(__name__='__main__', __file__=str(Path(__file__))))
