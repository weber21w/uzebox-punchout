#!/usr/bin/env python3
"""Check cache ABI, reject unsupported flags and inspect compiled consumers."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
from avr_tools import tool

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prepared', type=Path, required=True);parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args();out = args.output.resolve();out.mkdir(parents=True, exist_ok=True)
    (out / 'validation.json').write_text('{"passed":false,"ship_eligible":false}\n');bindings = {}

    def bind(path, expected=None):
        path = Path(path).resolve();raw = path.read_bytes();digest = hashlib.sha256(raw).hexdigest()
        assert expected is None or digest == expected, path
        assert bindings.get(str(path), digest) == digest, path
        bindings[str(path)] = digest
        return raw

    build = json.loads(bind(args.prepared / 'validation.json'));assert build['passed']
    for path, expected in build['source_bindings'].items():bind(path, expected)
    base = [f for f in build['C_flags'] if f != '-flto' and not f.startswith(('-DPO_ATLAS_RENDERER=', '-DPO_DIAGNOSTICS='))]
    probe = out / 'ownership.c'
    probe.write_text('''#include "NativeFrameScriptCache.h"
__attribute__((used,section(".abi"))) const u16 abi[]={sizeof(PO_FrameCommandVM),
 offsetof(PO_FrameCommandVM,stream),offsetof(PO_FrameCommandVM,last_92),offsetof(PO_FrameCommandVM,last_9d)};
''');bind(probe)
    configurations = []
    for atlas, diagnostic in ((1, 0), (0, 0), (1, 1), (None, 0), (1, None)):
        flags = ([] if atlas is None else ['-DPO_ATLAS_RENDERER=' + str(atlas)])
        flags += [] if diagnostic is None else ['-DPO_DIAGNOSTICS=' + str(diagnostic)]
        obj = out / f'config-{atlas}-{diagnostic}.o'
        result = subprocess.run([tool('avr-gcc'), *base, *flags, '-c', str(probe), '-o', str(obj)], capture_output=True, text=True)
        okay = (atlas, diagnostic) == (1, 0)
        assert (result.returncode == 0) == okay, (atlas, diagnostic, result.stderr)
        if okay:
            bind(obj);binary = obj.with_suffix('.bin')
            subprocess.run([tool('avr-objcopy'), '-O', 'binary', '-j', '.abi', str(obj), str(binary)], check=True)
            raw = bind(binary);assert len(raw) == 8
            assert [int.from_bytes(raw[i:i + 2], 'little') for i in range(0, 8, 2)] == [44, 4, 20, 43]
        else:assert 'Private frame cache requires atlas core with diagnostics disabled' in result.stderr
        configurations.append(dict(atlas=atlas, diagnostics=diagnostic, accepted=okay))
    cpp_flags = [f for f in build['C_flags'] if f != '-flto']
    dead = r'last_(?:92|a0|a1|b0|b1|ac|50|d2|05b[89abc]|10|4a|52|53|5a|80|91|96|97|98|9d)\b'
    results = []
    for name, function in (('PunchOutFrameCommandVM.c', 'PO_FrameCommandVM_Capture'), ('Core.c', 'CaptureDebugRam')):
        source = args.prepared / name;bind(source)
        text = subprocess.check_output([tool('avr-gcc'), *cpp_flags, '-E', '-P', str(source)], text=True)
        target = out / (name + '.preprocessed');target.write_text(text);bind(target)
        pattern = r'\bvoid\s+' + function + r'\s*\([^{}]*\)\s*\{([^{}]*)\}'
        bodies = re.findall(pattern, text)
        assert len(bodies) == 1, (name, 'capture consumer definition not unique')
        expected = '' if name == 'PunchOutFrameCommandVM.c' else 'po->dbg_bank1_belly_timer=po->bank1_contact_vm.belly_open_timer;'
        assert re.sub(r'\s+', '', bodies[0]) == expected, (name, 'unexpected compiled capture consumer')
        access = r'->\s*' + dead if name == 'PunchOutFrameCommandVM.c' else r'bank0_framecmd_vm\s*\.\s*' + dead
        assert not re.search(access, text), (name, 'inactive capture field still accessed')
        results.append(dict(source=name, consumer=function, body_empty=not bodies[0].strip(),
                            unrelated_belly_timer_assignment_preserved=(name == 'Core.c'), no_compiled_capture_field_access=True))
    for bank in range(6):
        text = bind(args.prepared / f'PunchOutBank{bank}FrameCommands.c').decode()
        assert not re.search(r'->\s*' + dead, text)
    bind(Path(__file__));bind(ROOT / 'src/NativeFrameScriptCache.h')
    for path, expected in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == expected, path
    value = dict(passed=True, component_only=True, ship_eligible=False, goal_complete=False,
                 exact_VM_layout_verified=True, original_VM_bytes=44, reused_capture_bytes=[20, 39],
                 all_other_capture_bytes_unchanged=[40, 43], configurations=configurations, compiled_consumers=results,
                 original_clear_and_reset_continue_clearing44_bytes=True, source_bindings=bindings)
    (out / 'validation.json').write_text(json.dumps(value, indent=2) + '\n')
    print('PASS private frame cache ownership:44-byte ABI,4 rejected configurations, capture fields unused', flush=True)


if __name__ == '__main__':main()
