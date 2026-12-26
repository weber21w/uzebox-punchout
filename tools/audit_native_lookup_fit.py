#!/usr/bin/env python3
"""Bind actual lookup/CF01 link failures and byte-identical graphics inputs."""
import hashlib,json
from pathlib import Path
from build_native_row_memo_packed import map_sections
ROOT=Path(__file__).resolve().parents[1]
def main():
    bindings={};cases=[]
    def bind(path):
        path=Path(path).resolve();raw=path.read_bytes();bindings[str(path)]=hashlib.sha256(raw).hexdigest();return raw
    previous=json.loads(bind(ROOT/'build/native-field-reuse-asm-fit-v107.json'));assert previous['passed']
    fonts=('.native_solo_font','.native_solo_map','.native_solo_bridge','.native_edge_font','.native_edge_map','.native_referee_font','.native_referee_map','.native_referee_bridge')
    for mode,stem in [('normal','native-row-lookup-renderer'),('compact','native-lookup-compact')]:
        for cc,old in zip(('avr','gcc16'),previous['cases']):
            folder=ROOT/f'build/{stem}-{cc}-v108';log=bind(folder.with_suffix('.log')).decode()
            assert 'overlaps section .text' in log and 'returned non-zero exit status 1.' in log
            assert not (folder/'rows.elf').exists() and not (folder/'rows.bin').exists()
            sections=map_sections(folder/'rows.map');bind(folder/'rows.map')
            paired=ROOT/f'build/native-paired-renderer-{cc}-v106';fit=json.loads(bind(paired/'fit.json'));assert fit['passed']
            by_name={c['name']:c for c in fit['sections']}
            for name in fonts:assert next(c for c in sections if c['name']==name)==by_name[name]
            for name in ('font','map','edge_font','edge_map','ref_font','ref_map'):assert bind(folder/(name+'.o'))==bind(paired/(name+'.o'))
            for pattern in ('*.o','*.c','*.s','*.inc','*.h'):
                for path in folder.glob(pattern):bind(path)
            total=sum(c['bytes'] for c in sections);assert 65536<total<old['allocated_flash_bytes']
            cases.append(dict(mode=mode,compiler=cc,link_returncode=1,allocated_flash_bytes=total,excess_over_64KiB=total-65536,previous_allocated_flash_bytes=old['allocated_flash_bytes'],flash_bytes_saved=old['allocated_flash_bytes']-total,integrated_reuse_linked=False,integrated_reuse_executed=False,graphics_input_objects_and_requested_addresses_exact=True))
            print('REJECTED lookup/CF01',mode,cc,'flash',total,'excess',total-65536,flush=True)
    for name in ('NativeRowLookup.s','NativeFieldReuse.s','PunchOutNativeRowLookup.c','PunchOutNativeRowExtended.c','PunchOutNativeRowLookup.h','PunchOutNativeRowExtended.h','PunchOutNativeRowStorage.h'):bind(ROOT/'src'/name)
    for name in ('build_native_row_lookup_avr.py','build_native_lookup_compact_avr.py','build_native_field_reuse_asm_avr.py','build_native_field_reuse_renderer_avr.py','generate_native_field_reuse_runner.py','build_native_row_memo_packed.py','audit_native_lookup_fit.py'):bind(ROOT/'tools'/name)
    output=ROOT/'build/native-lookup-fit-v108.json';output.write_text(json.dumps(dict(passed=True,audit_only=True,ship_eligible=False,expected_fit_failure_verified=True,full_application_fit_verified=False,cases=cases,source_bindings=bindings),indent=2)+'\n')
if __name__=='__main__':main()
