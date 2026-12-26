"""Run the linked SPI-table address calculation, including C operand setup.

Optional prior ELF compares its compiled shift loop using the same inputs.
No SPI operation, cache logic, or directory parsing is emulated here.
"""
from pathlib import Path
import argparse,hashlib,json,random,sys
from pose_avr_test_cpu import load,run
R=Path(__file__).resolve().parents[1];O=R/'default/playable'
parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('baseline',nargs='?',type=Path);parser.add_argument('--elf',type=Path,default=O/'Playable.elf');args=parser.parse_args()
program,symbols=load(args.elf)
begin=symbols['po_table_address_begin'];stop=symbols['po_table_address_end']
pcs=sorted(program);at=pcs.index(begin);start=pcs[at-5]
ops=[program[p] for p in pcs if start<=p<stop]
assert [o[0] for o in ops]==['mov','mov','sub','sbc','ldi','mul','mov','mov','mul','mov','or','eor','add','adc','adc'],ops
r=lambda v:int(v[1:])
base_reg=r(ops[8][1][0]);index_reg=r(ops[2][1][0]);lo_reg=r(ops[2][1][1]);constant_reg=r(ops[4][1][0])
assert r(ops[5][1][0])==base_reg+1 and int(ops[4][1][1],0)==8
changed={*range(base_reg,base_reg+4),index_reg,index_reg+1,constant_reg}
baseline=None
if args.baseline:
    bp,bs=load(args.baseline);bpcs=sorted(bp)
    shape=['mov','mov','ldi','add','adc','adc','adc','dec','brne','sub','sbc','add','adc','adc','adc']
    found=[i for i in range(len(bpcs)) if [bp[p][0] for p in bpcs[i:i+len(shape)]]==shape]
    assert len(found)==1,found
    i=found[0];bops=[bp[p] for p in bpcs[i:i+len(shape)]]
    bbase=r(bops[3][1][0]);bindex=r(bops[9][1][0]);blo=r(bops[9][1][1]);counter=r(bops[2][1][0])
    bchanged={*range(bbase,bbase+4),bindex,bindex+1,counter}
    baseline=(bp,bpcs[i],bpcs[i+len(shape)],bbase,bindex,blo,bchanged)
memory=bytearray([0xa5])*65536;cases=0;samples=0;asm_total=old_total=0;rng=random.Random(0x8000)
def invoke(prog,entry,end,base_reg,index_reg,lo_reg,changed,page,a,lo):
    regs={base_reg:page&255,base_reg+1:page>>8,index_reg:a&255,index_reg+1:a>>8,lo_reg:lo&255,lo_reg+1:lo>>8};out={}
    _,cycles,_,writes,reads=run(prog,entry,memory,0,0,0,0,registers=regs,stop_pc=end,
        preserved_registers=set(range(2,32))-changed,registers_out=out)
    result=sum(out[base_reg+i]<<(i*8) for i in range(4))
    assert result==page*8+((a-lo)&65535),(page,a,lo,result)
    assert out[base_reg+3]==0 and not writes and not reads
    return cycles
def check(page,a,lo=0):
    global cases,samples,asm_total,old_total
    cycles=invoke(program,start,stop,base_reg,index_reg,lo_reg,changed,page,a,lo)
    assert cycles==17,cycles
    if baseline and cases%1021==0:
        bp,bs,be,bb,bi,bl,bc=baseline
        old=invoke(bp,bs,be,bb,bi,bl,bc,page,a,lo);assert old==29,old
        samples+=1;asm_total+=cycles;old_total+=old
    cases+=1
for page in range(65536):
    check(page,0);check(page,65535)
for offset in range(65536):
    check(65535,offset);check(8192,offset)
for _ in range(4096):check(rng.randrange(65536),rng.randrange(65536),rng.randrange(65536))
report=dict(passed=True,linked_elf_sha256=hashlib.sha256(args.elf.read_bytes()).hexdigest(),cases=cases,
    all_base_values=True,all_offset_values=True,nonzero_lower_bounds=True,unsigned_offset_wrap=True,
    maximum_address=65535*8+65535,fourth_byte_zero=True,memory_untouched=True,unmodified_registers_preserved=True,zero_register_restored=True,
    assembly_cycles_including_setup=17,baseline_cycles_including_setup=29 if samples else None,baseline_samples=samples,
    sampled_assembly_cycles=asm_total,sampled_baseline_cycles=old_total,
    scope='Actual linked address calculation and operand setup only; excludes cache checks, directory traversal and SPI transfers.')
(args.elf.parent/'table-address-assembly-validation.json').write_text(json.dumps(report,indent=2));print(report)
