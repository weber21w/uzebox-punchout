#!/usr/bin/env python3
"""Interrupt every captured-success continuation PC before final admission."""
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def variant(source):
    def replace(old,new):
        nonlocal source
        assert source.count(old)==1,old
        source=source.replace(old,new)
    replace('import struct\n','import struct\nimport subprocess\nfrom avr_tools import tool\n')
    replace('    mem=bus=None;clock=0;entry_stack={};callback_count=0', '''    continuation=symbols['PO_NativeFightRows_ContinueBuild']
    coordinator=symbols['PO_NativeFightRows_TraversalBuild']
    sizes=[int(line.split()[1],16) for line in subprocess.check_output([tool('avr-nm'),'-S',str(args.prepared/'rows.elf')],text=True).splitlines()
        if line.split()[-1]=='PO_NativeFightRows_TraversalBuild']
    assert len(sizes)==1
    end=coordinator+sizes[0]
    admissions=[pc for pc,(op,operands,width,target) in program.items()
        if continuation<=pc<end and op=='lds' and operands[0]=='r24'
        and int(operands[1],0)==(symbols['po_native_prepare_open']&65535)]
    assert admissions
    final_admission=max(admissions)
    recording=True;contexts={};current_context=None
    mem=bus=None;clock=0;entry_stack={};callback_count=0''')
    replace('            nonlocal callback_count\n', '''            nonlocal callback_count,current_context
            if recording and pc==coordinator:current_context=None
            if recording and pc==continuation:
                assert bus.pending is None and bus.port&16
                current_context=(bytes(memory),bytes(bus.image),dict(enumerate(registers)))
            if recording and current_context is not None and continuation<=pc<=final_admission:
                contexts.setdefault(pc,current_context)
''')
    replace('    faults=[]\n', '''    recording=False
    assert continuation in contexts and final_admission in contexts
    instruction_faults=0
    for pc,(saved_mem,saved_image,saved_registers) in sorted(contexts.items()):
        for event in ('epoch','close'):
            mem=bytearray(saved_mem);bus=CacheSPI(bytearray(saved_image),mem)
            sp=int.from_bytes(mem[0x5d:0x5f],'little')
            at=saved_registers[8]|saved_registers[9]<<8
            original_output=bytes(mem[at:at+11]);seen=[False];final={}
            def interrupt(probe,cycle,registers,memory):
                if probe==pc and not seen[0]:
                    seen[0]=True
                    if event=='epoch':put('po_epoch',(memory[symbols['po_epoch']&65535]+1)&255)
                    else:put('po_native_prepare_open',0)
            _,clocks,_,writes,reads=run(program,continuation,mem,0,0,0,0,
                registers=saved_registers,registers_out=final,flash=flash,
                hardware_stack=True,io_read=bus.read,io_write=bus.write,
                instruction_hook=interrupt,max_steps=3000000)
            assert seen[0] and final[24]==0,(pc,event,'not rejected')
            assert bytes(mem[at:at+11])==original_output,(pc,event,'output')
            assert int.from_bytes(mem[0x5d:0x5f],'little')==sp
            assert final[1]==0 and all(final[r]==saved_registers[r] for r in (*range(2,18),28,29))
            assert not bus.stores and bytes(bus.image)==saved_image
            assert bus.port&16 and bus.pending is None
            instruction_faults+=1
    print('PASS continuation instruction aborts',len(contexts),instruction_faults,flush=True)
    faults=[]
''')
    replace('    for path,digest in bindings.items():assert',
        "    bind(ROOT/'tools/test_native_traversal_instruction_faults.py')\n    for path,digest in bindings.items():assert")
    replace('callback_abort_cases=len(faults),faults=faults,cases=cases,',
        'continuation_instruction_boundaries=len(contexts),continuation_instruction_aborts=instruction_faults,continuation_interrupted_output_atomic=True,callback_abort_cases=len(faults),faults=faults,cases=cases,')
    return source


if __name__=='__main__':
    base=ROOT/'tools/test_native_traversal_visit_avr.py'
    exec(compile(variant(base.read_text()),str(base),'exec'),dict(__name__='__main__',__file__=str(base)))
