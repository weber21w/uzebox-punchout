#!/usr/bin/env python3
"""Bind rejected integrated reuse links without claiming a runnable image."""
import hashlib,json
from pathlib import Path
from build_native_row_memo_packed import map_sections
ROOT=Path(__file__).resolve().parents[1]

def main():
    bindings={};cases=[]
    def bind(path):
        path=Path(path).resolve();raw=path.read_bytes();bindings[str(path)]=hashlib.sha256(raw).hexdigest();return raw
    for cc in ('avr','gcc16'):
        folder=ROOT/f'build/native-field-reuse-renderer-{cc}-v106';log=bind(folder.with_suffix('.log')).decode()
        assert 'overlaps section .text' in log and 'returned non-zero exit status 1.' in log
        assert not (folder/'rows.elf').exists() and not (folder/'rows.bin').exists()
        sections=map_sections(folder/'rows.map');bind(folder/'rows.map')
        for pattern in ('*.o','*.c','*.s','*.inc','*.h'):
            for path in folder.glob(pattern):bind(path)
        # Entire font/map objects include their unresolved relocations. Their
        # requested final section addresses also equal the valid paired build.
        paired=ROOT/f'build/native-paired-renderer-{cc}-v106'
        fit=json.loads(bind(paired/'fit.json'));assert fit['passed']
        by_name={c['name']:c for c in fit['sections']}
        fonts=('.native_solo_font','.native_solo_map','.native_solo_bridge','.native_edge_font','.native_edge_map','.native_referee_font','.native_referee_map','.native_referee_bridge')
        for name in fonts:
            current=next(c for c in sections if c['name']==name);assert current==by_name[name]
        for name in ('font','map','edge_font','edge_map','ref_font','ref_map'):assert bind(folder/(name+'.o'))==bind(paired/(name+'.o'))
        total=sum(c['bytes'] for c in sections)
        cases.append(dict(compiler=cc,link_returncode=1,allocated_flash_bytes=total,excess_over_64KiB=total-65536,
            integrated_reuse_linked=False,integrated_reuse_executed=False,graphics_input_objects_and_requested_addresses_exact=True))
        print('REJECTED integrated reuse',cc,'flash',total,'excess',total-65536,flush=True)
    for name in ('NativeFieldReuseReference.c','NativeFieldReuse.h','NativeFieldReuseRenderer.h'):bind(ROOT/'src'/name)
    for name in ('generate_native_field_reuse_runner.py','build_native_field_reuse_renderer_avr.py','build_native_paired_renderer_avr.py','generate_native_pair_segments.py','audit_native_field_reuse_fit.py'):bind(ROOT/'tools'/name)
    output=ROOT/'build/native-field-reuse-fit-v106.json';output.write_text(json.dumps(dict(passed=True,audit_only=True,ship_eligible=False,expected_fit_failure_verified=True,
        full_application_fit_verified=False,cases=cases,source_bindings=bindings),indent=2)+'\n')
if __name__=='__main__':main()
