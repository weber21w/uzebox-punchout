"""Check live fight music, effects and crowd PCM after SPI reader sharing."""
import hashlib
import json
import struct
from pathlib import Path

from playable_probe import *

R = Path(__file__).resolve().parents[1]
put = lambda name, value: cmd(f'WRITE_MEM SRAM {symbols[name] & 4095} {value}')
tracks = json.loads((O / 'audio-report.json').read_text())
effects = (O / 'effects.bin').read_bytes()
music_checks = effect_checks = 0
try:
    for command in ('PAUSE', 'RASTER_BREAK CLEAR', 'BREAK CLEAR ALL',
                    'EMU_SET frame_limiter 0'):
        cmd(command)
    cmd(f'LOAD_ROM WAIT {O / "PUNCHOUT.UZE"}')
    run(1200)
    assert var('po_scene') == 14 and not var('po_error'), state()
    # Select bypasses the title and loads the normal first-fight assets.
    cmd('SET_INPUT 0 4 4'); run(4); cmd('SET_INPUT 0 0 1'); run(80)
    # The title bypass loads/decompresses the fight before audio is resident.
    # Wait for that handoff rather than sampling an in-progress SD transfer.
    for _ in range(120):
        if not var('po_scene') and var('po_page') == 1 and not var('po_loading'):break
        assert not var('po_error'),state()
        run(5)
    else:raise AssertionError(('fight audio load did not finish',state()))
    assert not var('po_scene') and var('po_page') == 1 and not var('po_error'), state()
    # Freeze game input/opponent updates while leaving audio service enabled.
    put('po_pause', 1)
    run(20)
    reads = var('po_sd_reads', 2)
    for slot, info in enumerate(tracks[:3]):
        raw = (R / 'default/playable' / f'audio-{info["song"]}.raw').read_bytes()
        put('po_audio_request', slot)
        for frames in (3, 3, 7, 19, 43, 83):
            run(frames)
            for _ in range(8):
                if not var('busy'): break
                run(1)
            else: raise AssertionError('audio service did not complete')
            at = var('po_audio_fields', 2) - 1
            assert at >= 0
            offset = (at % info['frames']) * 14
            assert read(symbols['state'], 14) == raw[offset:offset + 14], (slot, at)
            music_checks += 1

    for channel, limit in ((0, 24), (1, 21)):
        for effect in range(1, limit + 1):
            offset, total, mask = struct.unpack_from('<HBB', effects, (effect + channel * 24) * 4)
            width = sum(n for i, n in enumerate((4, 4, 3, 3)) if mask >> i & 1)
            decoded = bytearray(); previous = bytes(width)
            for frame in range(total):
                previous = bytes((a + b) & 255 for a, b in
                                 zip(previous, effects[offset + frame * width:offset + (frame + 1) * width]))
                decoded += previous
            cmd(f'WRITE_MEM SRAM {(symbols["fx_request"] + channel) & 4095} {effect}')
            for step in range(total + 3):
                run(1)
                for _ in range(8):
                    if not var('busy'): break
                    run(1)
                else: raise AssertionError('audio service did not complete')
                left = read(symbols['fx_left'] + channel, 1)[0]
                at = int.from_bytes(read(symbols['fx_position'] + channel * 2, 2), 'little') - 12288 - width
                if left:
                    for i, (base, count) in enumerate(((0, 4), (4, 4), (8, 3), (11, 3))):
                        if mask >> i & 1:
                            expected = decoded[at - offset:at - offset + count]
                            actual = read(symbols['po_audio_controls'] + base, count)
                            assert actual == expected, (channel, effect, i, left, at, actual.hex(), expected.hex())
                            at += count
                    effect_checks += 1
                elif step: break
            assert not read(symbols['fx_left'] + channel, 1)[0], (channel, effect, 'did not end')
        print('Verified effect channel', channel, flush=True)

    put('po_audio_crowd', 1); run(60)
    assert read(symbols['po_audio_controls'] + 12, 1) == bytes((128,))
    assert len(set(read(symbols['po_pcm'], 76))) > 4
    assert var('po_sd_reads', 2) == reads and not var('po_error')
    put('po_audio_crowd', 0); run(3)
    assert read(symbols['po_audio_controls'] + 12, 1) != bytes((128,))
    report = dict(passed=True, music_checkpoints=music_checks, effects=45,
                  effect_checkpoints=effect_checks, crowd_pcm=True,
                  no_sd_during_playback=True,
                  elf_sha256=hashlib.sha256((O / 'Playable.elf').read_bytes()).hexdigest(),
                  cartridge_sha256=hashlib.sha256((O / 'PUNCHOUT.UZE').read_bytes()).hexdigest())
    (O / 'shared-audio-emulator-validation.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))
finally:
    for command in ('PAUSE', 'BREAK CLEAR ALL', 'SET_INPUT 0 0 1', 'EMU_SET frame_limiter 1'):
        cmd(command)
