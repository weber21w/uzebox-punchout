#!/usr/bin/env python3
"""Execute native composite drawing rows on linked AVR instructions.

The palette lookup addresses are a fixture, not final asset relocations.
Every entry must draw the exact requested pixels, preserve Y/the caller ABI,
and return in exactly 77 clocks for randomized palettes and tired Mac colors.
"""
import argparse,hashlib,json,random,subprocess
from pathlib import Path
from avr_tools import tool
from pose_avr_test_cpu import load,run
ROOT=Path(__file__).resolve().parents[1]
REGS={0:16,114:17,255:18,183:19,23:20}

def program_for(points):
    left=min((p[0] for p in points),default=0);base=0;active=None;ops=[];cycles=4
    chunks={}
    for x,color,lookup in points:
        offset=x-left;chunk=0 if offset<=63 else 1+(offset-64)//63
        chunks.setdefault(chunk,[]).append((offset,color,lookup))
    for chunk,values in sorted(chunks.items()):
        desired=chunk*63
        while base<desired:ops.append(' adiw r28,63');base+=63;cycles+=2
        for offset,color,lookup in sorted(values,key=lambda v:(v[2],v[1],v[0])):
            if lookup:
                if active!=color:ops.append(f' lds r21,{0x100+color}');cycles+=2;active=color
                reg=21
            else:reg=REGS[color]
            assert 0<=offset-base<=63
            ops.append(f' std Y+{offset-base},r{reg}');cycles+=2
    while base:ops.append(' sbiw r28,63');base-=63;cycles+=2
    assert cycles<=77,(cycles,points)
    return left,ops+[' nop']*(77-cycles)+[' ret'],cycles

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--rows',type=Path,required=True)
    p.add_argument('--output',type=Path,default=ROOT/'build/native-mac-composite-rows-avr');a=p.parse_args()
    source_rows=a.rows.read_bytes();rows=json.loads(source_rows);out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
    code=['.text'];compiled=[];unique={}
    for row in rows:
        left,ops,minimum=program_for(row['pixels']);assert minimum<=row['estimated_cycles']
        key=tuple(ops)
        if key not in unique:
            label='native_mac_row_'+str(len(unique));unique[key]=label
            code+=['.global '+label,label+':',*ops]
        compiled.append((row,left,unique[key],minimum))
    assembly=out/'rows.S';assembly.write_text('\n'.join(code)+'\n')
    subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-nostdlib','-Wl,-e,native_mac_row_0',
        str(assembly),'-o',str(out/'rows.elf')],check=True)
    program,symbols=load(out/'rows.elf');rng=random.Random(0x46977);cases=0
    for row,left,label,minimum in compiled:
      for trial in range(8):
        mem=bytearray(rng.randbytes(65536));palette=rng.randbytes(256)
        mem[0x100:0x200]=palette;target=0x900
        old=bytes(mem);registers={reg:palette[color] for color,reg in REGS.items()}
        # Boxer colors still read their LUT value when Mac's black is tired.
        if trial&1:registers[16]^=0x86
        registers.update({28:(target+left)&255,29:(target+left)>>8})
        _,cycles,_,writes,reads=run(program,symbols[label],mem,0,0,0,0,registers=registers)
        assert cycles==77,(label,cycles)
        expected=bytearray(old[target:target+224]);addresses=set()
        for x,color,lookup in row['pixels']:
            expected[x]=palette[color] if lookup else registers[REGS[color]];addresses.add(target+x)
        assert mem[target:target+224]==expected,(label,'pixels')
        assert set(writes)==addresses,(label,'extra or missing writes')
        assert all(0x100<=address<0x200 for address in reads)
        cases+=1
    report=dict(passed=True,component_only=True,runtime_integrated=False,
        rows=len(rows),unique_entries=len(unique),cases=cases,row_clocks=77,
        minimum_drawing_clocks=max(v[3] for v in compiled),lookup_addresses_fixture=True,
        source_rows_sha256=hashlib.sha256(source_rows).hexdigest(),
        assembly_sha256=hashlib.sha256(assembly.read_bytes()).hexdigest(),
        executable_sha256=hashlib.sha256((out/'rows.elf').read_bytes()).hexdigest())
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))
if __name__=='__main__':main()
