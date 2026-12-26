#!/usr/bin/env python3
"""Retain public checks and compare internal continuation on admitted inputs."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    previous = ROOT / 'tools/test_native_streaming_asm_v127.py'
    source = previous.read_text()

    def change(old, new):
        nonlocal source
        assert source.count(old) == 1, (old, source.count(old))
        source = source.replace(old, new)

    old = "    assembly = ROOT / 'src/NativeStreamingCoordinator.s'\n"
    change(old, "    from generate_native_streaming_admitted_v128 import coordinator\n"
                "    bind(ROOT / 'tools/generate_native_streaming_admitted_v128.py')\n"
                "    assembly = write('NativeStreamingGroupedCoordinator.s', coordinator(bind(ROOT / 'src/NativeStreamingCoordinator.s').decode()))\n"
                "    admitted = ROOT / 'src/NativeStreamingAdmittedRow.s'\n    bind(admitted)\n")
    change('assembly, reference, shim):', 'assembly, admitted, reference, shim):')
    change("'PO_NativeFieldBatch_Begin')\n    subprocess.run", "'PO_NativeFieldBatch_Begin', 'PO_NativeStreamingForeground_RowAdmitted')\n    subprocess.run")
    old = "                {24: STREAM & 255, 25: STREAM >> 8, 22: y, 20: ROW & 255, 21: ROW >> 8})\n"
    change(old, old + "        compare(kind + '-admitted', state, 'PO_StreamRow_C', 'PO_NativeStreamingForeground_RowAdmitted',\n" + old)
    change('if at == OUTPUT + interrupt[0]:', "if at == (ROW if len(interrupt) == 3 else OUTPUT) + interrupt[-2]:")
    assert source.count("interrupt[1]") == 2
    source = source.replace('interrupt[1]', 'interrupt[-1]')
    old = '    key_parameters = {24: SOURCE & 255'
    change(old, '''    # The admitted entry keeps every selected-fine guard and checked fallback.
    cached = setup(empty, 100, cached=True)
    parameters = {24: STREAM & 255, 25: STREAM >> 8, 22: 100, 20: ROW & 255, 21: ROW >> 8}
    mutations = [('word', A + 307 + 4 * 3, n) for n in (0, 499, 500, 65535)]
    mutations += [('byte', A + 309 + 4 * 3, n) for n in (15, 16, 88, 143, 144)]
    mutations += [('byte', M + 9, n) for n in (0, 1, 16, 255)]
    mutations += [('byte', M + 8, 0), ('byte', M + 4, 101), ('byte', M + 5, 100), ('byte', FRAME + 3, 0)]
    for kind, at, value in mutations:
        state = bytearray(cached)
        if kind == 'word':struct.pack_into('<H', state, at, value)
        else:state[at] = value
        compare('row-admitted-selected-guard', state, 'PO_StreamRow_C', 'PO_NativeStreamingForeground_RowAdmitted', parameters)
    for offset in (0, 1, 2, 3, 8):
        for event in ('epoch', 'close', 'owner'):
            compare('row-admitted-store-interruption', cached, 'PO_StreamRow_C', 'PO_NativeStreamingForeground_RowAdmitted',
                    parameters, ('row', offset, event))
''' + old)
    old = "    for path in (Path(__file__), ROOT / 'src/NativeStreamingForeground.h'"
    change(old, "    for path in (Path(__file__), ROOT / 'tools/test_native_streaming_asm_v127.py', ROOT / 'src/NativeStreamingForeground.h'")
    old = '                  mapper_full_selector_and_normalizer_execute_actual_AVR=True,\n'
    change(old, old + '''                  private_admitted_row_continuation_executed=True,
                  private_continuation_requires_validated_immutable_field=True,
                  public_argument_cache_and_source_guards_retained=True,
                  private_row_store_epoch_owner_window_faults=15,
''')
    exec(compile(source, str(previous), 'exec'), dict(__name__='__main__', __file__=str(Path(__file__))))


if __name__ == '__main__':
    main()
