"""Require the SRAM linker contract to reject real overlap fixtures."""
import hashlib,json,subprocess
from pathlib import Path
from avr_tools import tool

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'build/triplet-layout'


def main():
    OUT.mkdir(parents=True,exist_ok=True);results=[]
    for name,data,bss,storage_bytes,error in (
        ('native_layout',0x590,0xb38,620,None),
        ('offset32',0x590,0xb20,620,None),
        ('offset64',0x590,0xb40,620,None),
        ('bad_storage',0x590,0xb00,620,'page offset'),
        ('bad_palette_data',0x580,0xb38,620,'overlap data'),
        ('bad_raster_storage',0x590,0xb38,600,'overlaps persistent storage')):
        source='.text\n.global probe\nprobe:\n ret\n.data\n .byte 0\n.section .bss\n.global po_storage,po_lines\npo_storage:\n .skip '+str(storage_bytes)+'\npo_lines:\n .skip 448\n'
        (OUT/'layout.S').write_text(source)
        subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-c',str(OUT/'layout.S'),'-o',str(OUT/'layout.o')],check=True)
        command=[tool('avr-gcc'),'-mmcu=atmega644','-nostdlib',
            '-Wl,-T,'+str(ROOT/'src/triplet_layout.ld'),f'-Wl,-Tdata={0x800000+data:#x},-Tbss={0x800000+bss:#x}',
            str(OUT/'layout.o'),'-o',str(OUT/(name+'.elf'))]
        result=subprocess.run(command,text=True,capture_output=True)
        if error:assert result.returncode and error in result.stderr,(name,result.stderr)
        else:assert result.returncode==0,(name,result.stderr)
        results.append(dict(name=name,rejected=bool(result.returncode),expected_error=error))
    report=dict(passed=True,cases=results,script_sha256=hashlib.sha256((ROOT/'src/triplet_layout.ld').read_bytes()).hexdigest())
    (OUT/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))


if __name__=='__main__':main()
