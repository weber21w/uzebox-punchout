#!/usr/bin/env python3
"""Record real v109 code-size choices and checked selected GCC16 placement."""
import hashlib,json
from pathlib import Path
from build_native_row_memo_packed import map_sections
from audit_native_row_memo_fit import elf_sections
ROOT=Path(__file__).resolve().parents[1]
def main():
    bindings={};cases=[]
    def bind(path,h=None):
        path=Path(path).resolve();raw=path.read_bytes();digest=hashlib.sha256(raw).hexdigest();assert h is None or digest==h,path
        assert bindings.get(str(path),digest)==digest,path;bindings[str(path)]=digest;return raw
    fonts=('.native_solo_font','.native_solo_map','.native_solo_bridge','.native_edge_font','.native_edge_map','.native_referee_font','.native_referee_map','.native_referee_bridge')
    options=[('normal','avr','native-pair-init-renderer'),('normal','gcc16','native-pair-init-renderer'),('both-inlining-off','avr','native-pair-init-compact'),('both-inlining-off','gcc16','native-pair-init-compact'),('accumulated-args','gcc16','native-pair-init-accumulated'),('small-inlining-on','gcc16','native-pair-init-small-inline'),('once-inlining-on','gcc16','native-pair-init-once-inline')]
    for mode,cc,stem in options:
        folder=ROOT/f'build/{stem}-{cc}-v109';log=bind(folder.with_suffix('.log')).decode()
        assert 'overlaps section .text' in log and 'returned non-zero exit status 1.' in log
        assert not (folder/'rows.elf').exists() and not (folder/'rows.bin').exists()
        sections=map_sections(folder/'rows.map');bind(folder/'rows.map')
        paired=ROOT/f'build/native-paired-renderer-{cc}-v106';fit=json.loads(bind(paired/'fit.json'));assert fit['passed'];old={c['name']:c for c in fit['sections']}
        for name in fonts:assert next(c for c in sections if c['name']==name)==old[name]
        for name in ('font','map','edge_font','edge_map','ref_font','ref_map'):assert bind(folder/(name+'.o'))==bind(paired/(name+'.o'))
        for pattern in ('*.o','*.c','*.s','*.inc','*.h'):
            for path in folder.glob(pattern):bind(path)
        total=sum(c['bytes'] for c in sections)
        cases.append(dict(mode=mode,compiler=cc,link_returncode=1,allocated_flash_bytes=total,excess_over_64KiB=total-65536,linked=False,executed=False,graphics_input_objects_and_requested_addresses_exact=True))
        print('REJECTED',mode,cc,total,total-65536,flush=True)
    folder=ROOT/'build/native-field-reuse-packed-gcc16-v109';build=json.loads(bind(folder/'validation.json'));assert build['passed'] and build['build_only'] and not build['runtime_verified']
    for p,h in build['source_bindings'].items():bind(p,h)
    packing=json.loads(bind(folder/'packing.json'));assert packing['passed'] and packing['all_eight_calibrated_graphics_sections_exact'] and packing['all_flash_ranges_nonoverlapping']
    assert packing['allocated_flash_bytes']==64848 and len(packing['attempts'])==1 and packing['attempts'][0]['link_returncode']==0
    assert packing['attempts'][0]['locations']=={'.native_fg_fill':60942,'.native_pair_segments':64900,'.native_cf_init':52788}
    actual=elf_sections(bind(folder/'rows.elf'));prior=elf_sections(bind(ROOT/'build/native-table-byte-gcc16-v102/rows.elf'))
    for name in fonts:assert actual[name]==prior[name]
    failed=ROOT/'build/native-field-reuse-packed-avr-v109';text=bind(failed.with_suffix('.log')).decode();assert 'assert all(a[1]<=b[0]' in text and not (failed/'rows.elf').exists()
    sections=map_sections(failed/'packing-probe.map');bind(failed/'packing-probe.map');assert next(c['bytes'] for c in sections if c['name']=='.text')==30002
    for pattern in ('*.o','*.c','*.s','*.inc','*.h','*.log'):
        for path in failed.glob(pattern):bind(path)
    for p in (Path(__file__),ROOT/'src/NativePairPlanInit.s',ROOT/'tools/test_native_pair_plan_init_asm.py',ROOT/'tools/build_native_pair_init_avr.py',ROOT/'tools/build_native_pair_init_inline_avr.py',ROOT/'tools/build_native_pair_init_accumulated_avr.py',ROOT/'tools/build_native_field_reuse_packed_v109.py'):bind(p)
    output=ROOT/'build/native-pair-init-fit-v109.json';output.write_text(json.dumps(dict(passed=True,audit_only=True,ship_eligible=False,selected_compiler='gcc16',selected_component_flash_bytes=64848,selected_component_linked=True,all_eight_graphics_bytes_and_addresses_exact=True,GCC7_packed_build_rejected=True,complete_application_fit_verified=False,cases=cases,source_bindings=bindings),indent=2)+'\n')
if __name__=='__main__':main()
