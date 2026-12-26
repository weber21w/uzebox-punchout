#!/usr/bin/env python3
"""Real-SPI protocol plus direct cached-load C/ASM boundary/fuzz comparison."""
from pathlib import Path
from test_native_row_memo_load_asm import variant as previous
ROOT=Path(__file__).resolve().parents[1]


def variant(source):
    source=previous(source)
    def replace(old,new):
        nonlocal source
        assert source.count(old)==1,old;source=source.replace(old,new)
    replace('    def call(name,args):','    fuzzing=fuzz_candidate=False;leaf_misses=0\n    def call(name,args):')
    replace('nonlocal maxstack,calls,clock,fault_seen,cpu_clock','nonlocal maxstack,calls,clock,fault_seen,cpu_clock,leaf_misses')
    replace('        return final[24],cost', '''        if fuzzing and fuzz_candidate and name=='Load' and final[24]==1 and not bus.reads:
            assert not use,'Early memo miss allocated a frame'
            leaf_misses+=1
        return final[24],cost''')
    anchor='    for path in (Path(__file__),'
    pos=source.index(anchor)
    source=source[:pos]+'''    protocol_gap=bus.minimum_write_gap
    candidate=(program,symbols,flash)
    cc='gcc16' if '16.' in subprocess.check_output([tool('avr-gcc'),'--version'],text=True).splitlines()[0] else 'avr'
    folder=ROOT/f'build/native-row-memo-spi-{cc}-v104'
    reference=json.loads(bind(folder/'validation.json'));assert reference['passed']
    for path,h in reference['source_bindings'].items():bind(path,h)
    bind(folder/'memo.elf');rp,rs=load(folder/'memo.elf');rf=bind(folder/'memo.bin').ljust(65536,b'\\0')
    ref=(rp,rs,rf);rng2=random.Random(0x46910403);fuzz_digest=hashlib.sha256();statuses={};fuzzing=True
    for number in range(4096):
        state=bytearray(memory[STATE:STATE+32]);i=rng2.randrange(144)
        row=bytearray(recipe(i,rows));stored_high=rng2.randrange(2);stored_view=rng2.randrange(256)
        row[2]=stored_high;row[3]=stored_view
        kind=number%12
        if kind==0:row[:2]=rng2.randrange(65536).to_bytes(2,'little')
        elif kind==1:row[4:6]=rng2.choice((0,1,16383,16384,65535)).to_bytes(2,'little')
        elif kind==2:row[6:8]=rng2.choice((0,1,32767,32768,65535)).to_bytes(2,'little')
        elif kind==3:row[8]=rng2.choice((0,15,16,143,144,255))
        elif kind==4:row[2]=rng2.choice((2,128,255))
        packet=bytearray(row+bytes((80+i^167,)))
        packet[11]=80+i^167
        for b in packet[:11]:packet[11]^=b
        if kind==5:packet[rng2.randrange(12)]^=rng2.randrange(1,256)
        high=stored_high if rng2.randrange(2) else rng2.choice((0,1,2,255));viewport=stored_view if rng2.randrange(2) else rng2.randrange(256)
        opened=1;epoch=77;fail_at=0;y=80+i
        state[9]=epoch;state[10]=rng2.choice((0,1,255));state[11]=1;state[12]=1;state[13]=i;state[14:]=bytes(18)
        if number%2:
            state[11]=rng2.choice((0,1,2,255));state[12]=rng2.choice((0,1,255));state[13]=rng2.choice((0,i,143,144,255));state[9]=rng2.choice((76,77));opened=rng2.randrange(2)
            if rng2.randrange(3)==0:state[14:]=bytes(rng2.randrange(256) for _ in range(18))
            if rng2.randrange(3)==0:y=rng2.randrange(256)
        if kind==6:state[4:6]=rng2.choice((0,1,32767,65535,rows)).to_bytes(2,'little')
        if kind==7:
            at=rng2.choice((0,65012,65013,130548,130549,131072,0xffffffff,0xfffffe00,base));state[:4]=at.to_bytes(4,'little');state[13]=0;i=0;y=80
            packet[11]=80^167
            for b in packet[:11]:packet[11]^=b
        if kind==8:fail_at=1
        to_null=kind==9 and number%7==0;state_null=kind==10 and number%7==0
        at=(int.from_bytes(state[:4],'little')+512+state[13]*12)&0xffffffff
        test_image=bytearray(image)
        if at<131072 and at+12<=131072 and (at&65535)+12<=65536:test_image[at:at+12]=packet
        results=[]
        for index,target in enumerate((ref,candidate)):
            program,symbols,flash=target;fuzz_candidate=bool(index);initial=bytearray(65536);initial[0x5d:0x5f]=(4351).to_bytes(2,'little');initial[0x22]=0xb5
            ds,de=(symbols[n]&65535 for n in ('__data_start','__data_end'));initial[ds:de]=flash[symbols['__data_load_start']:symbols['__data_load_start']+de-ds]
            restore(initial,test_image);put('po_epoch',epoch);put('po_native_prepare_open',opened);put('memo_test_fail_at',fail_at,2)
            mem[STATE:STATE+32]=state;mem[WORK-1:WORK+449]=b'\\xa5'*450;mem[ROW-1:ROW+12]=b'\\xa5'*13
            sp=0 if state_null else STATE;out=0 if to_null else ROW
            status,cost=call('Load',{24:sp&255,25:sp>>8,22:y,20:high,18:viewport,16:out&255,17:out>>8})
            assert not bus.stores
            results.append((status,bytes(mem[STATE:STATE+32]),bytes(mem[ROW:ROW+11]),tuple(bus.reads),value('memo_test_io_count',2)))
        assert results[0]==results[1],(number,state.hex(),high,viewport,bytes(packet).hex(),results)
        status,output_state,output_row,trace,count=results[0];statuses[status]=statuses.get(status,0)+1
        fuzz_digest.update(bytes(state)+bytes((y,high,viewport,opened,fail_at,state_null,to_null,status))+packet+output_state+output_row)
        fuzz_digest.update(hashlib.sha256(b''.join(at.to_bytes(4,'little') for at in trace)).digest())
    program,symbols,flash=candidate;fuzzing=False
    bind(ROOT/'tools/test_native_row_memo_load_fuzz.py')
'''+source[pos:]
    replace('minimum_SPI_write_gap=bus.minimum_write_gap,','minimum_SPI_write_gap=protocol_gap,direct_C_ASM_fuzz_cases=4096,direct_fuzz_statuses=statuses,zero_frame_misses=leaf_misses,direct_fuzz_sha256=fuzz_digest.hexdigest(),')
    return source

if __name__=='__main__':
    base=ROOT/'tools/test_native_row_memo_spi.py'
    exec(compile(variant(base.read_text()),str(base),'exec'),dict(__name__='__main__',__file__=str(base)))
