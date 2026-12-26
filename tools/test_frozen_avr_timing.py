"""Prove timing protection is byte-identical before compiler-call relaxation."""
import argparse,hashlib,json,re,subprocess
from pathlib import Path
from avr_tools import tool
from pose_avr_test_cpu import load

ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--original',type=Path,default=ROOT/'build/triplet-campaign-unfrozen')
    p.add_argument('--frozen',type=Path,default=ROOT/'build/triplet-campaign-frozen')
    p.add_argument('--relaxed',type=Path,default=ROOT/'build/triplet-campaign')
    args=p.parse_args();paths=[v.resolve() for v in (args.original,args.frozen,args.relaxed)]
    budgets=[json.loads((v/'budget.json').read_text()) for v in paths]
    for key in ('additional_cflags','core_recompiled','core_cflags','paired_mac_rows','shared_source_sha256','generated_source_sha256',
        'fast_decode','wide_movie_batch','outlined_movie','single_row_map','mixed_row_maps'):
        assert budgets[0][key]==budgets[1][key]==budgets[2][key],key
    for name in ('Playable.c','PlayableMode/videoMode.s','PlayableMode/mac_rows.inc'):
        assert (paths[0]/name).read_bytes()==(paths[1]/name).read_bytes()==(paths[2]/name).read_bytes(),name
    assert not budgets[0]['relaxed'] and not budgets[1]['relaxed'] and budgets[2]['relaxed']
    assert (paths[0]/'Playable.bin').read_bytes()==(paths[1]/'Playable.bin').read_bytes()
    locked=paths[2]/'timed';assert locked.is_dir()
    for obj in locked.glob('*.o'):
        relocations=subprocess.check_output([tool('avr-readelf'),'-r',str(obj)],text=True)
        assert not re.search(r'\bR_AVR_(?:CALL|7_PCREL|13_PCREL)\b',relocations),obj
    program,symbols=load(paths[2]/'Playable.elf')
    seq={address for name,address in symbols.items() if name.startswith('SpiRamSeq')}
    assert not [(pc,op,args) for pc,(op,args,n,target) in program.items() if op=='rcall' and target in seq], 'Sequential SPI callers must retain CALL latency'
    mac=json.loads((paths[2]/'mac-validation.json').read_text())
    assert mac['passed'] and mac['cases']==3399 and mac['row_cycles']==77
    report=dict(passed=True,no_relax_binary_exact=True,timed_assembly_has_no_relaxable_branches=True,
        mac_row_cases=mac['cases'],mac_row_cycles=77,compiler_relaxation_bytes_saved=budgets[1]['flash']-budgets[2]['flash'],
        sequential_spi_call_latency_preserved=True,
        elf_sha256={str(v.relative_to(ROOT)):hashlib.sha256((v/'Playable.elf').read_bytes()).hexdigest() for v in paths},
        source_sha256={str(v.relative_to(ROOT)):hashlib.sha256(v.read_bytes()).hexdigest() for v in (Path(__file__),ROOT/'tools/freeze_avr_timing.py')})
    (paths[2]/'timing-protection-validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))


if __name__=='__main__':main()
