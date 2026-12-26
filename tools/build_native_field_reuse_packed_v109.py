#!/usr/bin/env python3
"""Checked placement of CF01 Init and two movable non-graphics code sections."""
import hashlib,json,re,subprocess
from pathlib import Path
from build_native_pair_init_inline_avr import variant as previous,FONT,EDGE,REFEREE
from build_native_row_memo_packed import map_sections,place
from audit_native_row_memo_fit import elf_sections
ROOT=Path(__file__).resolve().parents[1]
MOVABLE=('.native_cf_init','.native_fg_fill','.native_pair_segments')

def split(source):
    before=' rjmp \\target';assert source.count(before)==1;source=source.replace(before,' jmp \\target')
    source=source.replace(' rcall .Lcf_address',' call .Lcf_address')
    before=' rjmp .Lcf_init';assert source.count(before)==1;source=source.replace(before,' jmp .Lcf_init')
    a=source.index('.Lcf_init:\n');b=source.index('/* Full scalar/range/overlap validation',a)
    body=source[a:b];body=re.sub(r'(?m)^(\s*)rjmp ',r'\1jmp ',body);body=re.sub(r'(?m)^(\s*)rcall ',r'\1call ',body)
    source=source[:a]+'.section .native_cf_init,"ax",@progbits\n'+body+'.section .text.PO_NativeFieldReuse,"ax",@progbits\n'+source[b:]
    source=re.sub(r'(?m)^\.size PO_NativeFieldReuseReference_Init,.*\n','',source)
    return source

def packed_link(command,out,bind):
    # Retain all real overlap/capacity checks. Probe intentionally fails at
    # address0 to measure the new chunk; never execute or preserve an invalid ELF.
    probe=out/'packing-probe.map';probe_command=[c.replace(str(out/'rows.map'),str(probe)) for c in command];probe_command[-1]=str(out/'packing-probe.elf')
    probe_command.insert(1,'-Wl,--section-start=.native_cf_init=0')
    result=subprocess.run(probe_command,capture_output=True,text=True);(out/'packing-probe.log').write_text(result.stdout+result.stderr)
    assert result.returncode and not (out/'packing-probe.elf').exists()
    current=map_sections(probe);sizes={c['name']:c['bytes'] for c in current if c['name'] in MOVABLE};assert len(sizes)==3
    base=[]
    for arg in command:
        if arg.startswith('-Wl,'):
            fields=arg.split(',')[1:];fields=[f for f in fields if not any(f.startswith('--section-start='+n+'=') for n in MOVABLE)]
            if fields:base.append('-Wl,'+','.join(fields))
        else:base.append(arg)
    attempts=[]
    for iteration in range(12):
        fixed=[dict(c) for c in current if c['name'] not in MOVABLE]
        text=next(c for c in fixed if c['name']=='.text')
        for c in fixed:
            if c['name']=='.data':c['load_address']=text['bytes']
        locations=place(fixed,[dict(name=n,bytes=v) for n,v in sizes.items()])
        args=base[:1]+['-Wl,--section-start='+n+'='+hex(at) for n,at in locations.items()]+base[1:]
        result=subprocess.run(args,capture_output=True,text=True);(out/f'packing-{iteration}.log').write_text(result.stdout+result.stderr)
        current=map_sections(out/'rows.map');attempts.append(dict(iteration=iteration,link_returncode=result.returncode,locations=locations,sections=current))
        for c in current:
            if c['name'] in sizes:sizes[c['name']]=max(sizes[c['name']],c['bytes'])
        if not result.returncode:break
    else:raise AssertionError('No checked placement after bounded relaxation')
    ranges=sorted((c['load_address'],c['load_address']+c['bytes'],c['name']) for c in current)
    assert all(0<=lo<hi<=65536 for lo,hi,name in ranges) and all(a[1]<=b[0] for a,b in zip(ranges,ranges[1:])),ranges
    cc='gcc16' if '16.1' in subprocess.check_output([command[0],'--version'],text=True).splitlines()[0] else 'avr'
    old=elf_sections(bind(ROOT/f'build/native-table-byte-{cc}-v102/rows.elf'));new=elf_sections(bind(out/'rows.elf'))
    for name in ('.native_solo_font','.native_solo_map','.native_solo_bridge','.native_edge_font','.native_edge_map','.native_referee_font','.native_referee_map','.native_referee_bridge'):assert new[name]==old[name],name
    record=out/'packing.json';record.write_text(json.dumps(dict(passed=True,build_only=True,runtime_verified=False,ship_eligible=False,all_eight_calibrated_graphics_sections_exact=True,all_flash_ranges_nonoverlapping=True,allocated_flash_bytes=sum(c['bytes'] for c in current),attempts=attempts),indent=2)+'\n');bind(record)
    for p in out.glob('packing-*.log'):bind(p)
    bind(probe);bind(out/'rows.map');print('PACKED CF01',cc,'flash',sum(c['bytes'] for c in current),'iterations',len(attempts),flush=True)

def variant(source):
    source=previous(source,'small')
    before='    compiler=subprocess.check_output';assert source.count(before)==1
    source=source.replace(before,'''    from build_native_field_reuse_packed_v109 import split,packed_link
    backend=out/'NativeFieldReusePacked.s';backend.write_text(split(bind(ROOT/'src/NativeFieldReuse.s').decode()))
    sources=[backend if p.name=='NativeFieldReuse.s' else p for p in sources]
    bind(ROOT/'tools/build_native_field_reuse_packed_v109.py')
    compiler=subprocess.check_output''')
    start=source.index("    subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-flto','-nostdlib'");end=source.index("    subprocess.run([tool('avr-objcopy')",start)
    call=source[start:end].strip();assert call.startswith('subprocess.run(') and call.endswith(',check=True)')
    command=call[len('subprocess.run('):-len(',check=True)')]
    source=source[:start]+'    packed_link('+command+',out,bind)\n'+source[end:]
    return source
if __name__=='__main__':
    base=ROOT/'tools/test_native_fight_rows_avr.py'
    exec(compile(variant(base.read_text()),str(base),'exec'),dict(__name__='__main__',__file__=str(base),FONT=FONT,EDGE=EDGE,REFEREE=REFEREE))
