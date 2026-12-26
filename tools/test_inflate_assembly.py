"""Execute the linked local-LZ copy block, including overlap and 256-byte wrap.

An optional prior ELF measures its original compiled C loop; that loop is
identified by its instruction shape rather than hardcoded flash addresses.
"""
from pathlib import Path
import hashlib,json,random,sys
from pose_avr_test_cpu import load,run
R=Path(__file__).resolve().parents[1];O=R/'default/playable'
program,symbols=load(O/'Playable.elf')
start=symbols['po_inflate_copy_begin'];stop=symbols['po_inflate_copy_end']
ops=[program[p] for p in sorted(program) if start<=p<stop]
assert [v[0] for v in ops]==['ld','st','cpi','brne','dec','dec','brne'],ops
count_reg=int(ops[-2][1][0][1:]);value_reg=int(ops[0][1][0][1:])
clobbered={26,27,30,31,count_reg,value_reg}
preserved=set(range(2,32))-clobbered
baseline=None
if len(sys.argv)>1:
    bp,bs=load(Path(sys.argv[1]));pcs=sorted(bp)
    shape=['lds','mov','sub','ldi','subi','sbci','ld','st','subi','sbci','cp','cpc','brne']
    hits=[i for i,p in enumerate(pcs) if [bp[q][0] for q in pcs[i:i+len(shape)]]==shape]
    assert len(hits)==1,hits
    i=hits[0];bstart=pcs[i];bend=pcs[i+len(shape)]
    bops=[bp[q] for q in pcs[i:i+len(shape)]]
    index_reg=int(bops[1][1][1][1:]);end_reg=int(bops[-3][1][1][1:]);scratch=int(bops[0][1][0][1:])
    bpres=set(range(2,32))-{26,27,30,31,index_reg,index_reg+1,scratch}
    baseline=(bp,bs,bstart,bend,index_reg,end_reg,bpres)
rng=random.Random(0x256);memory=bytearray([0xa5])*65536;cases=0;byte_count=0;sample_cycles=[]
wraps=overlaps=full=0
def invoke(i,distance,n,compare=False):
    global cases,byte_count,wraps,overlaps,full
    base=symbols['po_lines']&65535
    initial=bytearray(rng.randbytes(448));initial[261:263]=distance.to_bytes(2,'little')
    expected=bytearray(initial)
    for at in range(i,i+n):expected[at]=expected[(at-distance)&255]
    memory[base:base+448]=initial
    src=base+((i-distance)&255);dst=base+i
    regs={26:dst&255,27:dst>>8,30:src&255,31:src>>8,count_reg:n&255}
    out={}
    _,cycles,_,writes,reads=run(program,start,memory,0,0,0,0,registers=regs,stop_pc=stop,preserved_registers=preserved,registers_out=out)
    assert memory[base:base+448]==expected,('copy',i,distance,n)
    assert all(base+i<=a<base+i+n for a in writes) and len(writes)==n
    assert all(base<=a<base+256 for a in reads) and len(reads)==n
    assert out[26]+256*out[27]==dst+n
    assert out[30]+256*out[31]==base+((i-distance+n)&255)
    assert out[count_reg]==0 and cycles==10*n-1,(i,distance,n,cycles)
    if compare and baseline:
        bp,bs,bstart,bend,index_reg,end_reg,bpres=baseline;bbase=bs['po_lines']&65535
        memory[bbase:bbase+448]=initial
        regs={26:(bbase+i)&255,27:(bbase+i)>>8,index_reg:i,index_reg+1:0,end_reg:(i+n)&255,end_reg+1:(i+n)>>8}
        _,c,_,writes,reads=run(bp,bstart,memory,0,0,0,0,registers=regs,stop_pc=bend,preserved_registers=bpres)
        assert memory[bbase:bbase+448]==expected,('baseline',i,distance,n)
        assert all(bbase+i<=a<bbase+i+n for a in writes)
        sample_cycles.append([n,cycles,c])
    cases+=1;byte_count+=n
    wraps+=((i-distance)&255)+n>=256
    overlaps+=n>distance
    full+=n==256
for i in range(256):
    for distance in range(1,257):invoke(i,distance,256-i,(i*256+distance)%521==0)
for distance in (1,2,255,256):
    for n in range(1,257):invoke(0,distance,n,n in (1,2,255,256))
report=dict(passed=True,linked_elf_sha256=hashlib.sha256((O/'Playable.elf').read_bytes()).hexdigest(),
    cases=cases,bytes_copied=byte_count,start_distance_pairs=65536,counts=[1,256],
    source_wrap_cases=wraps,overlap_cases=overlaps,full_block_cases=full,
    memory_guards=True,callee_saved_registers_preserved=True,zero_register_preserved=True,
    assembly_loop_cycles_per_byte=10,assembly_final_branch_saving=1,baseline_samples=sample_cycles,
    sample_assembly_cycles=sum(a for n,a,c in sample_cycles),sample_c_cycles=sum(c for n,a,c in sample_cycles),
    cycle_scope='Linked local-copy loops only; excludes pointer setup, token parsing, SPI, SD and other decompression work.')
(O/'inflate-assembly-validation.json').write_text(json.dumps(report,indent=2))
print({k:v for k,v in report.items() if k!='baseline_samples'})
