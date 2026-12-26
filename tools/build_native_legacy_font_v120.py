#!/usr/bin/env python3
"""Extract required calibrated legacy Mac draw code into a relocatable font.

This supplies missing executable dependencies, not a linked full game. Preserve
absolute CALL/JMP width so a relaxing final linker cannot change draw clocks.
"""
import argparse,hashlib,json,random,re,subprocess
from collections import Counter
from pathlib import Path
from avr_tools import tool
from pose_avr_test_cpu import load,run
from test_native_mac_composite_rows import REGS
ROOT=Path(__file__).resolve().parents[1]

def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True);bindings={}
    (out/'validation.json').write_text('{"passed":false,"ship_eligible":false}\n')
    def bind(path):
        path=Path(path).resolve();raw=path.read_bytes();h=hashlib.sha256(raw).hexdigest();assert bindings.get(str(path),h)==h,path;bindings[str(path)]=h;return raw
    paths=[ROOT/'build/native-components-avr-v42/Playable.elf',ROOT/'build/native-extended-rows-v55/extension.elf',ROOT/'build/native-solo-mac-font-v71/solo.elf']
    golden={}
    for path in paths:bind(path);program,_=load(path);golden.update(program)
    choices=json.loads(bind(ROOT/'build/native-solo-mac-font-v71/choices.json'));models=json.loads(bind(ROOT/'build/native-fight-row-gaps-v70/pure-Mac-templates.json'))
    rows=[(c,m) for c,m in zip(choices,models) if not c['dual']]
    assert len(rows)==1225 and all((c['class_id'],c['fine'])==(m['class_id'],m['fine']) for c,m in rows)
    entries=sorted({c['pc']*2 for c,m in rows});needed=set();rng=random.Random(0x46912001);opcodes=Counter()
    def fixture(c,model,trial):
        mem=bytearray(rng.randbytes(65536));mem[0x5d:0x5f]=(4351).to_bytes(2,'little');before=bytes(mem)
        regs={i:rng.randrange(256) for i in range(32)}
        colors={r:(134 if trial==1 and color==0 else color) if trial<2 else rng.randrange(256) for color,r in REGS.items()}
        regs.update(colors);regs.update({1:0,3:0,4:0,5:9,28:c['x'],29:9})
        expected=bytearray(before[0x900:0x9e0]);addresses=set()
        for x,color,lookup in model['points']:
            assert not lookup;expected[x]=colors[REGS[color]];addresses.add(0x900+x)
        return mem,before,regs,bytes(expected),addresses
    # Every calibrated input executes first. The graph extraction also follows
    # both static branch/skip alternatives, not just this representative trace.
    traces=set()
    for c,model in rows:
        mem,before,regs,expected,addresses=fixture(c,model,0);final={};trace=[]
        _,clock,_,writes,_=run(golden,c['pc']*2,mem,0,0,0,0,registers=regs,registers_out=final,hardware_stack=True,max_steps=2000,instruction_hook=lambda pc,*rest:trace.append(pc))
        assert clock==77 and mem[0x900:0x9e0]==expected
        assert {at for at in writes if 0x900<=at<0x9e0}==addresses
        traces.update(trace)
    pending=list(entries)
    while pending:
        pc=pending.pop()
        if pc in needed:continue
        assert pc in golden,('missing calibrated instruction',pc)
        needed.add(pc);op,args,n,target=golden[pc];opcodes[op]+=1
        if op in ('ret','reti','ijmp','eijmp'):continue
        assert op not in ('icall','eicall'),('unresolved dynamic font call',pc)
        if op in ('jmp','rjmp'):assert target is not None;pending.append(target);continue
        if op in ('call','rcall') or op.startswith('br'):
            assert target is not None;pending.append(target)
        pending.append(pc+n)
        if op in ('sbrc','sbrs','sbic','sbis','cpse'):
            assert pc+n in golden;pending.append(pc+n+golden[pc+n][2])
    assert traces<=needed
    lines=['.section .native_legacy_font,"ax",@progbits','.global po_native_legacy_font_start','po_native_legacy_font_start:']
    for pc in sorted(needed):
        op,args,n,target=golden[pc]
        if pc in entries:lines += [f'.global po_native_legacy_entry_{pc:x}',f'po_native_legacy_entry_{pc:x}:']
        lines.append(f'.Llegacy_{pc:x}:')
        if op in ('call','jmp'):
            # R_AVR_16_PM keeps the original four-byte instruction width.
            lines.append(f' .word {"0x940e" if op=="call" else "0x940c"},pm(.Llegacy_{target:x})')
        elif op in ('rcall','rjmp') or op.startswith('br'):lines.append(f' {op} .Llegacy_{target:x}')
        else:lines.append(' '+op+(' '+','.join(args) if args and args!=[''] else ''))
    lines += ['.global po_native_legacy_font_end','po_native_legacy_font_end:']
    source=out/'legacy-font.s';source.write_text('\n'.join(lines)+'\n');bind(source)
    elf=out/'legacy-font.elf';binary=out/'legacy-font.bin'
    command=[tool('avr-gcc'),'-mmcu=atmega644','-nostdlib','-Wl,--relax,-e,po_native_legacy_font_start,--section-start=.native_legacy_font=0x100','-x','assembler-with-cpp',str(source),'-o',str(elf)]
    subprocess.run(command,check=True);subprocess.run([tool('avr-objcopy'),'-O','binary',str(elf),str(binary)],check=True)
    relocated,symbols=load(elf);bind(elf);flash=bind(binary);size=symbols['po_native_legacy_font_end']-symbols['po_native_legacy_font_start']
    assert size==sum(golden[pc][2] for pc in needed) and symbols['po_native_legacy_font_end']<=32768
    reloc={c['pc']:symbols[f'po_native_legacy_entry_{c["pc"]*2:x}']//2 for c,m in rows}
    assert all(0<pc<16384 for pc in reloc.values())
    cases=0;digest=hashlib.sha256();peak=0
    for c,model in rows:
        for trial in range(4):
            mem,before,regs,expected,addresses=fixture(c,model,trial);saved=dict(regs);final={}
            _,clock,_,writes,reads=run(relocated,reloc[c['pc']]*2,mem,0,0,0,0,registers=regs,registers_out=final,flash=flash,hardware_stack=True,max_steps=2000)
            assert clock==77 and mem[0x900:0x9e0]==expected,(c,trial,clock,'pixels')
            assert {at for at in writes if 0x900<=at<0x9e0}==addresses
            assert all(at in addresses or 0x1000<=at<4352 or at in (0x5d,0x5e) for at in writes)
            assert all(final[r]==saved[r] for r in range(32) if r not in (21,26,27,30,31)),(c,trial,'draw ABI')
            assert mem[0x5d:0x5f]==(4351).to_bytes(2,'little')
            stack=[at for at in writes if at>=0x1000];peak=max(peak,4352-min(stack) if stack else 0)
            digest.update(bytes((c['class_id'],c['fine'],trial))+mem[0x900:0x9e0]);cases+=1
    mapping=out/'relocations.json';mapping.write_text(json.dumps({str(k):v for k,v in sorted(reloc.items())},indent=2)+'\n');bind(mapping)
    for path in (Path(__file__),ROOT/'tools/test_native_mac_composite_rows.py',ROOT/'tools/pose_avr_test_cpu.py'):bind(path)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    result=dict(passed=True,component_only=True,ship_eligible=False,runtime_integrated=False,legacy_rows=1225,unique_entry_points=len(entries),closure_instructions=len(needed),executed_calibration_instructions=len(traces),font_bytes=size,original_instruction_bytes=sum(golden[pc][2] for pc in needed),standalone_base=256,standalone_end=symbols['po_native_legacy_font_end'],all_entries_in_A_word_range=True,all_static_control_flow_targets_relocated=True,linker_relaxation_enabled=True,absolute_CALL_JMP_widths_preserved=True,actual_pixel_ABI_cases=cases,drawing_clocks=77,normal_tired_random_colors=True,maximum_draw_stack_bytes=peak,opcode_histogram=dict(opcodes),result_sha256=digest.hexdigest(),no_original_image_or_map_rewritten=True,complete_app_fit_verified=False,full_field469_and_bout_verified=False,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(result,indent=2)+'\n');print('PASS relocated legacy font:',size,'bytes;',cases,'pixel/ABI cases;77clocks; not integrated/full-app fit',flush=True)

if __name__=='__main__':main()
