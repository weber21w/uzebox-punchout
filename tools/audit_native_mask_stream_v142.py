#!/usr/bin/env python3
"""Bind sustained SPI-to-pixel rows, real sync/audio, guards and scope."""
import hashlib
import json
from pathlib import Path

from audit_native_row_memo_fit import elf_sections
from pose_avr_test_cpu import load

ROOT = Path(__file__).resolve().parents[1]


def main():
    output = ROOT / 'build/native-mask-stream-verification-v142.json'
    output.write_text('{"passed":false,"ship_eligible":false,"goal_complete":false}\n');bindings = {}

    def bind(path, expected=None):
        path = Path(path).resolve();raw = path.read_bytes();h = hashlib.sha256(raw).hexdigest()
        assert expected is None or expected == h, path
        assert bindings.get(str(path), h) == h, path
        bindings[str(path)] = h
        return raw

    def report(path):
        value = json.loads(bind(path));assert value['passed'], path
        for name, h in value['source_bindings'].items():
            if name in bindings:assert bindings[name] == h, name
            else:bind(name, h)
        return value

    previous = report(ROOT / 'build/native-mask-raster-verification-v141.json')
    expected = {'blank_smoke': 1, 'deterministic_sparse_streams': 128,
                'all256_incoming_pair_codes': 256,
                'historical_full224row_sequences_normal_tired': 28,
                'exact76byte_next_packet': 1, '77byte_packet_underflow_without_publication': 1,
                '48byte_acquisition_underflow_before_second_row': 1,
                'underflow_after_one_successful_publication': 1,
                'dense_initial_row_underflow_without_truncation': 1,
                'SRAM_page_and_17bit_SPI_wrap': 2, 'maximum255row_count': 1,
                'zero_rows_no_bus_or_memory_access': 1}
    values = []
    for cc in ('avr', 'gcc16'):
        folder = ROOT / f'build/native-mask-stream-{cc}-v142';v = report(folder / 'validation.json');values.append(v)
        assert v['compiler'] == cc and v['seed'] == 0x46914201 and not v['smoke_only']
        assert v['cases'] == expected and v['total_cases'] == sum(expected.values()) == 422
        assert (v['rendered_rows'], v['later_rows_from_SPI_count'], v['underflow_cases']) == (8105, 7684, 4)
        assert (v['row_edge_cycles'], v['HSYNC_width'], v['first_pixel_from_HSYNC'], v['black_from_HSYNC']) == (1820, 136, 214, 1649)
        assert (v['active_cycles'], v['peak_stack_bytes'], v['minimum_SPI_read_gap'], v['static_SRAM_bytes']) == (1463, 21, 16, 0)
        assert v['fixed_SPI_slot_bytes'] == 128
        for key in ('later_rows_from_timed_SPI', 'underflow_checked_before_publication',
                    'every_streamed_mask_and_literal_has_prior_SPI_store_of_same_row',
                    'original_HSYNC_APU_executed_and_compared', 'trusted_length_metadata'):
            assert v[key], key
        for key in ('live_packet_producer_verified', 'complete_current_graphics_verified',
                    'full_application_fit_verified', 'physical_video_verified', 'field469_verified',
                    'whole_bout_pacing_verified', 'production_selected', 'ship_eligible', 'goal_complete', 'new_release'):
            assert not v[key], key
        profiles = v['historical_full_height_cases'];assert len(profiles) == 14
        assert {p['match'] for p in profiles} == set(range(14))
        assert all(p['rows'] == 224 and p['modes'] == 2 and p['all_three_alignments'] for p in profiles)
        assert all(p['first_acquisition'] == (53 if p['match'] == 1 else 55) and
                   p['second_packet_bytes'] == (53 if p['match'] == 1 else 52) for p in profiles)
        assert v['result_sha256'] == 'b517f67f5d9537c5da24b856d7b6ec518f896b92c293dcd3afaf4dc6e7542fe2'
        raw = bind(folder / 'stream.bin');assert len(raw) == 8448
        assert hashlib.sha256(raw).hexdigest() == 'abe5798b4e44cd92a1fc44310d092ef11d1b7dcd38dccf045404cf0c3108a733'
        sections = elf_sections(bind(folder / 'stream.elf'))
        assert sections['.text'][1] == raw
        assert all(not sections.get(name, (0, b''))[1] for name in ('.data', '.noinit'))
        assert len(sections['.bss'][1]) == v['fixture_audio_BSS_bytes'] == 2
        assert v['fixture_palette_disjoint_from_audio_BSS']
        driver = elf_sections(bind(folder / 'NativeMaskStream.o'))
        assert len(driver['.text.PO_NativeMaskStream_Rows'][1]) == 164
        assert all(not driver.get(name, (0, b''))[1] for name in ('.data', '.bss', '.noinit'))
        renderer = elf_sections(bind(folder / 'NativeMaskRaster.o'))
        old = elf_sections(bind(ROOT / f'build/native-mask-raster-{cc}-v141/active.o'))
        for name in ('.text.PO_NativeMaskRaster', '.text.PO_NativeMaskRaster_Control'):
            assert renderer[name][1] == old[name][1]
        program, names = load(folder / 'stream.elf')
        for name in ('PO_NativeMaskStream_Rows', 'PO_NativeMaskRaster_Active',
                     'PO_NativeMaskRaster_Return', 'hsync_pulse', 'update_sound', 'stream_reference'):
            assert name in names
        # AVR's default linker script emits region/end markers even without
        # EEPROM code or contents. Those markers are not runtime accesses.
        assert {name for name in names if 'eeprom' in name.lower()} == {'__EEPROM_REGION_LENGTH__', '__eeprom_end'}
        assert not sections.get('.eeprom', (0, b''))[1]
        # The checked-in stream does not reserve global buffer/audio anchors:
        # all such addresses are the standalone fixture's existing calibration.
        source = bind(ROOT / 'src/NativeMaskStream.s').decode()
        assert 'rcall hsync_pulse' in source and 'rjmp PO_NativeMaskRaster_Active' in source
        assert 'cp r24,r20\n brlo .Lstream_underflow\n movw r20,r8' in source
        assert 'andi r18,1' in source
    assert values[0]['historical_full_height_cases'] == values[1]['historical_full_height_cases']
    assert bind(ROOT / 'build/native-mask-stream-avr-v142/stream.bin') == bind(ROOT / 'build/native-mask-stream-gcc16-v142/stream.bin')
    for path in (Path(__file__), ROOT / 'src/NativeMaskStream.s', ROOT / 'src/NativeMaskStream.h',
                 ROOT / 'tools/test_native_mask_stream_v142.py', ROOT / 'docs/native_mask_stream_v142.md'):
        bind(path)
    release = hashlib.sha256(bind(ROOT / 'dist/128k/PUNCHOUT.UZE', previous['release_sha256'])).hexdigest()
    assert '#define PO_NATIVE_VIDEO 0' in bind(ROOT / 'src/PunchOutNativeVideo.h').decode()
    for name, h in bindings.items():assert hashlib.sha256(Path(name).read_bytes()).hexdigest() == h, name
    result = dict(passed=True, component_only=True, cases_per_compiler=422, combined_cases=844,
                  rendered_rows_per_compiler=8105, combined_rendered_rows=16210,
                  later_rows_from_SPI_per_compiler=7684, combined_later_rows_from_SPI=15368,
                  historical_full_height_sequences_per_compiler=28,
                  actual_original_HSYNC_APU_and1820_row_cadence=True,
                  same214_component_pixel_origin=True, exact_pixel_colors_and_timestamps=True,
                  every_streamed_byte_received_before_same_generation_read=True,
                  underflow_checked_before_publication=True, underflow_recovery_implemented=False,
                  added_streamer_code_bytes=164, active_raster_unchanged=True,
                  streamer_and_raster_static_SRAM_bytes=0, fixture_audio_BSS_bytes=2,
                  initial_row_and_packets_and_length_metadata_from_host=True,
                  live_AVR_packet_producer_verified=False, complete_current_graphics_verified=False,
                  full_application_fit_verified=False, new_ROM_execution=False,
                  physical_video_verified=False, field469_verified=False, whole_bout_pacing_verified=False,
                  perfect_full_Mac_mechanics_verified=False, production_selected=False,
                  ship_eligible=False, new_release=False, goal_complete=False, full_goal_complete=False,
                  release_sha256=release, source_bindings=bindings)
    output.write_text(json.dumps(result, indent=2) + '\n')
    print('PASS live row stream audit:', len(bindings), 'bindings;844 cases;15368 later rows from SPI', flush=True)


if __name__ == '__main__':main()
