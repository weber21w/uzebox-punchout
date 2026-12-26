#!/usr/bin/env python3
"""Measure the real CF01 ASM link rejection without executing an invalid image."""
import hashlib,json
from pathlib import Path
from build_native_row_memo_packed import map_sections
ROOT=Path(__file__).resolve().parents[1]
def main():
    bindings={};cases=[];compact_cases=[]
    def bind(path):
        path=Path(path).resolve();raw=path.read_bytes();bindings[str(path)]=hashlib.sha256(raw).hexdigest();return raw
    old=json.loads(bind(ROOT/'build/native-field-reuse-fit-v106.json'));assert old['passed']
    for cc,previous in zip(('avr','gcc16'),old['cases']):
        folder=ROOT/f'build/native-field-reuse-asm-renderer-{cc}-v107'
        log=bind(folder.with_suffix('.log')).decode()
        assert 'overlaps section .text' in log and 'returned non-zero exit status 1.' in log
        assert not (folder/'rows.elf').exists() and not (folder/'rows.bin').exists()
        sections=map_sections(folder/'rows.map');bind(folder/'rows.map')
        for pattern in ('*.o','*.c','*.s','*.inc','*.h'):
            for path in folder.glob(pattern):bind(path)
        paired=ROOT/f'build/native-paired-renderer-{cc}-v106'
        fit=json.loads(bind(paired/'fit.json'));assert fit['passed']
        by_name={c['name']:c for c in fit['sections']}
        fonts=('.native_solo_font','.native_solo_map','.native_solo_bridge','.native_edge_font','.native_edge_map','.native_referee_font','.native_referee_map','.native_referee_bridge')
        for name in fonts:assert next(c for c in sections if c['name']==name)==by_name[name]
        for name in ('font','map','edge_font','edge_map','ref_font','ref_map'):assert bind(folder/(name+'.o'))==bind(paired/(name+'.o'))
        total=sum(c['bytes'] for c in sections);assert 65536<total<previous['allocated_flash_bytes']
        cases.append(dict(compiler=cc,link_returncode=1,allocated_flash_bytes=total,excess_over_64KiB=total-65536,previous_allocated_flash_bytes=previous['allocated_flash_bytes'],flash_bytes_saved=previous['allocated_flash_bytes']-total,integrated_reuse_linked=False,integrated_reuse_executed=False,graphics_input_objects_and_requested_addresses_exact=True))
        print('REJECTED ASM integrated reuse',cc,'flash',total,'excess',total-65536,'saved',previous['allocated_flash_bytes']-total,flush=True)
    for cc,baseline in zip(('avr','gcc16'),cases):
        folder=ROOT/f'build/native-field-reuse-compact-{cc}-v107'
        log=bind(folder.with_suffix('.log')).decode()
        assert 'overlaps section .text' in log and 'returned non-zero exit status 1.' in log
        assert not (folder/'rows.elf').exists() and not (folder/'rows.bin').exists()
        sections=map_sections(folder/'rows.map');bind(folder/'rows.map')
        paired=ROOT/f'build/native-paired-renderer-{cc}-v106'
        fit=json.loads(bind(paired/'fit.json'));by_name={c['name']:c for c in fit['sections']}
        for name in fonts:assert next(c for c in sections if c['name']==name)==by_name[name]
        for name in ('font','map','edge_font','edge_map','ref_font','ref_map'):assert bind(folder/(name+'.o'))==bind(paired/(name+'.o'))
        for pattern in ('*.o','*.c','*.s','*.inc','*.h'):
            for path in folder.glob(pattern):bind(path)
        total=sum(c['bytes'] for c in sections)
        assert total>65536
        compact_cases.append(dict(compiler=cc,link_returncode=1,allocated_flash_bytes=total,excess_over_64KiB=total-65536,flash_bytes_saved_vs_ASM=baseline['allocated_flash_bytes']-total,integrated_reuse_linked=False,integrated_reuse_executed=False,graphics_input_objects_and_requested_addresses_exact=True))
        print('REJECTED compact experiment',cc,'flash',total,'excess',total-65536,flush=True)
    for name in ('NativeFieldReuse.s','NativeFieldReuseReference.c','NativeFieldReuse.h','NativeFieldReuseRenderer.h'):bind(ROOT/'src'/name)
    for name in ('generate_native_field_reuse_runner.py','build_native_field_reuse_renderer_avr.py','build_native_field_reuse_asm_avr.py','build_native_field_reuse_compact_avr.py','build_native_paired_renderer_avr.py','generate_native_pair_segments.py','build_native_row_memo_packed.py','audit_native_field_reuse_asm_fit.py'):bind(ROOT/'tools'/name)
    output=ROOT/'build/native-field-reuse-asm-fit-v107.json'
    output.write_text(json.dumps(dict(passed=True,audit_only=True,ship_eligible=False,expected_fit_failure_verified=True,full_application_fit_verified=False,cases=cases,compact_cases=compact_cases,source_bindings=bindings),indent=2)+'\n')
if __name__=='__main__':main()
