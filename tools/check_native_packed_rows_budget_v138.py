#!/usr/bin/env python3
"""Bound a specific staged-packet/full-row-rebuild design using measured code.

The output is an optimistic CPU accounting rejection, not an executed video ISR
and not a claim that every compact/data-driven renderer is infeasible.
"""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    output = ROOT / 'build/native-packed-rows-budget-v138.json'
    output.write_text('{"passed":false,"ship_eligible":false,"goal_complete":false}\n')
    bindings = {}

    def bind(path, expected=None):
        path = Path(path).resolve();raw = path.read_bytes();h = hashlib.sha256(raw).hexdigest()
        assert expected is None or h == expected, path
        assert bindings.get(str(path), h) == h, path
        bindings[str(path)] = h
        return raw

    rows = []
    for cc in ('avr', 'gcc16'):
        v = json.loads(bind(ROOT / f'build/native-packed-sprite-rows-{cc}-v138/validation.json'))
        assert v['passed'] and v['decoder_flash_bytes'] == 196
        for name, h in v['source_bindings'].items():bind(name, h)
        decode = v['exact_cycles_by_record_count']['8'];assert decode == 774
        wire = v['maximum_sprite_wire_bytes_including_count'];assert wire == 41
        # Concrete prospective design: output current SRAM row; prefetch next
        # packet into SRAM with IN+ST+OUT; run the measured SRAM decoder; fully
        # initialize the next 240 background bytes. Even background ST alone
        # is charged, omitting source reads, generation, pointers and loops.
        output_pixels = 240 * (2 + 1)  # LD current pixel + OUT video
        staging = wire * (1 + 2 + 1)  # IN SPDR + ST packet + OUT SPDR
        background_minimum = 240 * 2  # ST next background pixel only
        total = decode + output_pixels + staging + background_minimum
        assert total == 2138 and total - 1820 == 318
        # An illustrative flat-background sparse restore changes the bound,
        # but does not implement Mac/background/crowd generation or IRQ/audio.
        sparse_minimum = 64 * 2
        sparse_total = decode + output_pixels + staging + sparse_minimum
        assert sparse_total == 1786
        rows.append(dict(compiler=cc, decoder_cycles=decode, output_LD_and_OUT_cycles=output_pixels,
                         SRAM_packet_staging_cycles=staging,
                         minimum_full_background_store_cycles=background_minimum,
                         optimistic_full_rebuild_CPU_cycles=total, scanline_cycles=1820,
                         excess_before_background_reads_sync_audio_wrappers=318,
                         full_rebuild_design_rejected=True,
                         illustrative_flat_background_sparse_restore_total=sparse_total,
                         illustrative_margin_before_other_work=1820 - sparse_total,
                         sparse_restore_design_runtime_or_deadline_verified=False))
    bind(Path(__file__))
    for name, h in bindings.items():assert hashlib.sha256(Path(name).read_bytes()).hexdigest() == h, name
    value = dict(passed=True, accounting_only=True, measured_decoder_and_wire_contract=True,
                 staged_packet_plus_full_row_rebuild_design_rejected=True,
                 CPU_charges_exclude_SPI_waiting_and_background_fetch_and_sync_audio_and_wrapper=True,
                 output_and_packet_staging_and_background_operations_not_fused=True,
                 whole_game_or_all_renderer_architectures_disproved=False,
                 physical_scanline_execution=False, full_speed_verified=False,
                 production_selected=False, ship_eligible=False, goal_complete=False,
                 compilers=rows, source_bindings=bindings)
    output.write_text(json.dumps(value, indent=2) + '\n')
    print('CONFIRMED full-row rebuild budget rejection: 2138 >1820, before other work;', len(bindings), 'bindings', flush=True)


if __name__ == '__main__':main()
