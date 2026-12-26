#!/usr/bin/env python3
"""Check linked single/dual row pixels, write masks, ABI and all 77 clocks."""
import argparse,hashlib,json,random,subprocess
from pathlib import Path
from avr_tools import tool
from pose_avr_test_cpu import load,run
from test_native_mac_composite_rows import REGS

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--compiled',type=Path,required=True)
    p.add_argument('--geometry',type=Path,required=True);a=p.parse_args()
    out=a.compiled.resolve();original_functions=json.loads((a.geometry/'functions.json').read_text())
    functions=json.loads((out/'functions.json').read_text())
    recipes=json.loads((out/'recipes.json').read_text());unique={}
    for r in recipes:
        key=(r['mode'],tuple(tuple(v) for v in r['entries']),r['a_entry'],r['b_entry']);unique[key]=r
    subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-nostdlib','-x','assembler',
        '-Wl,--relax,-e,po_mac_row_0',str(out/'mac_rows.inc'),'-o',str(out/'rows-relaxed.elf')],check=True)
    results=[]
    for filename in ('rows.elf','rows-relaxed.elf'):
        program,symbols=load(out/filename);rng=random.Random(0x46928);cases=0
        for r in unique.values():
          for trial in range(4):
            mem=bytearray(rng.randbytes(65536));palette=rng.randbytes(256);target=0x900
            mem[0x100:0x200]=palette;before=bytes(mem)
            registers={reg:palette[color] for color,reg in REGS.items()};left=r['entries'][0][1]
            if trial&1:registers[16]^=0x86
            registers.update({3:0,4:target&255,5:target>>8,28:(target+left)&255,29:(target+left)>>8})
            if r['b_entry']:
                pointer=symbols[r['b_entry']]//2
                registers.update({23:r['entries'][1][1],24:pointer&255,25:pointer>>8})
            final={}
            try:
                _,cycles,_,writes,reads=run(program,symbols[r['a_entry']],mem,0,0,0,0,registers=registers,
                    preserved_registers=tuple(i for i in range(32) if i not in (21,26,27,30,31)),registers_out=final)
            except Exception as error:
                raise AssertionError((filename,r['a_entry'],r['b_entry'],str(error))) from error
            assert cycles==77,(filename,r['a_entry'],r['b_entry'],cycles)
            expected=bytearray(before[target:target+224]);addresses=set()
            expected_functions=original_functions if 'original_entries' in r else functions
            for fid,origin in r.get('original_entries',r['entries']):
                for x,color,lookup in expected_functions[fid]['points']:
                    expected[origin+x]=palette[color] if lookup else registers[REGS[color]];addresses.add(target+origin+x)
            assert mem[target:target+224]==expected,(filename,r['a_entry'],'pixels')
            assert set(writes)==addresses,(filename,r['a_entry'],'write mask')
            assert all(0x100<=address<0x200 for address in reads)
            assert final[28]+256*final[29]==target+left
            cases+=1
        results.append(dict(executable=filename,passed=True,cases=cases,
            sha256=hashlib.sha256((out/filename).read_bytes()).hexdigest()))
    report=dict(passed=True,component_only=True,runtime_integrated=False,lookup_addresses_fixture=True,
        unique_recipes=len(unique),cases=sum(r['cases'] for r in results),row_clocks=77,
        pixels_exact=True,write_masks_exact=True,y_and_abi_preserved=True,linker_relaxation_verified=True,
        executables=results,assembly_sha256=hashlib.sha256((out/'mac_rows.inc').read_bytes()).hexdigest())
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
