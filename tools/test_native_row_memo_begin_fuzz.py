#!/usr/bin/env python3
"""Direct exact C/ASM Begin state, payload, scratch, IO and failure comparisons."""
from pathlib import Path
from test_native_row_memo_begin_asm import variant as previous
ROOT=Path(__file__).resolve().parents[1]

def variant(source):
    source=previous(source)
    pos=source.index('    for path in (Path(__file__),')
    source=source[:pos]+'''    protocol_gap=bus.minimum_write_gap
    candidate=(program,symbols,flash)
    cc='gcc16' if '16.' in subprocess.check_output([tool('avr-gcc'),'--version'],text=True).splitlines()[0] else 'avr'
    folder=ROOT/f'build/native-row-memo-spi-{cc}-v104'
    reference=json.loads(bind(folder/'validation.json'));assert reference['passed']
    for path,h in reference['source_bindings'].items():bind(path,h)
    rp,rs=load(folder/'memo.elf');bind(folder/'memo.elf');rf=bind(folder/'memo.bin').ljust(65536,b'\\0');ref=(rp,rs,rf)
    rng2=random.Random(0x46910501);direct_digest=hashlib.sha256();direct_counts={};recovery_count=0
    baseline_cfg=bytes(memory[CFG:CFG+9]);baseline_oam=bytes(memory[OAM:OAM+256]);pending=[]
    def case(label,state=None,cfg=None,oam=None,img=None,opened=1,null=0,io_fail=0,interrupt=None):
        pending.append((label,bytes(memory[STATE:STATE+32]) if state is None else bytes(state),baseline_cfg if cfg is None else bytes(cfg),baseline_oam if oam is None else bytes(oam),image if img is None else bytes(img),opened,null,io_fail,interrupt))
    for number in range(512):
        st=bytearray(memory[STATE:STATE+32]);cfg=bytearray(baseline_cfg);oam=bytearray(baseline_oam);raw=bytearray(image)
        st[9]=rng2.randrange(256);st[10]=rng2.choice((0,0,0,1,255));st[11:14]=bytes(rng2.randrange(256) for _ in range(3));st[14:]=bytes(rng2.randrange(256) for _ in range(18))
        old_cfg=bytearray(baseline_cfg);old_cfg[1]=rng2.choice((8,16));old_cfg[2]=rng2.randrange(32);old_cfg[3]=rng2.randrange(4);old_cfg[4:6]=bytes(rng2.randrange(256) for _ in range(2));old_cfg[6]=rng2.randrange(2)
        cfg[:]=old_cfg
        if number%4==0:cfg[rng2.randrange(1,7)]=rng2.randrange(256)
        if number%4==1:
            cfg[4:6]=bytes(rng2.randrange(256) for _ in range(2))
        old_oam=bytearray(rng2.randrange(256) for _ in range(256));oam[:]=old_oam
        for _ in range(number%9):oam[rng2.randrange(256)]=rng2.randrange(256)
        old_shadow=bytearray(rng2.randrange(256) for _ in range(211));shadow=bytearray(old_shadow)
        for _ in range(number%7):shadow[rng2.randrange(211)]^=rng2.randrange(1,256)
        raw[base+4]=rng2.randrange(2);raw[base+5:base+14]=old_cfg;raw[base+16:base+272]=old_oam;raw[base+272:base+483]=old_shadow;raw[7962:8173]=shadow
        raw[base+14:base+16]=((sum(old_cfg)+sum(old_oam)+sum(old_shadow))&65535).to_bytes(2,'little')
        case('seeded',st,cfg,oam,raw)
    for i in range(16,483):
        raw=bytearray(image);raw[base+i]^=128;case('header-input-corruption',img=raw)
    for i in range(16):
        raw=bytearray(image);raw[base+i]^=128;case('header-metadata-corruption',img=raw)
    for i,values in enumerate(((0,10,11,13,14,255),(0,7,8,16,17,255),(0,29,31,32,255),(0,1,3,4,255),(0,1,7,248,255),(0,1,7,248,255),(0,1,2,255),(0,7,8,255),(0,1,255))):
        for v in values:
            cfg=bytearray(baseline_cfg);cfg[i]=v;case('config-boundary',cfg=cfg)
    for v in (0,1,2,255):
        st=bytearray(memory[STATE:STATE+32]);st[10]=v;case('previous-error',state=st)
        raw=bytearray(image);raw[base+4]=v;case('ready-boundary',img=raw)
    for at in (0,65520,65521,131056,131057,131072,0xffffffff,base):
        st=bytearray(memory[STATE:STATE+32]);st[:4]=at.to_bytes(4,'little');raw=bytearray(image)
        if at+16<=131072:raw[at:at+16]=image[base:base+16]
        case('address-boundary',state=st,img=raw)
    for v in (0,1):case('admission-boundary',opened=v)
    for null in range(1,5):case('NULL-argument',null=null)
    # A warm Begin has reads16/128/128/211/211 and writes1/128/128/211/9/2.
    # Interrupt the first/middle/last physical byte of every transfer.
    for kind,lengths in (('read',(16,128,128,211,211)),('write',(1,128,128,211,9,2))):
        total=0
        for length in lengths:
            for offset in sorted(set((1,(length+1)//2,length))):
                for event in ('epoch','close'):case('payload-interruption',interrupt=(kind,total+offset,event))
            total+=length
    for i in range(1,12):case('provider-error',io_fail=i)
    for number,(label,state,cfg,oam,test_image,opened,null,io_fail,interrupt) in enumerate(pending):
        results=[]
        for target in (ref,candidate):
            program,symbols,flash=target;initial=bytearray(65536);initial[0x5d:0x5f]=(4351).to_bytes(2,'little');initial[0x22]=0xb5
            ds,de=(symbols[n]&65535 for n in ('__data_start','__data_end'));initial[ds:de]=flash[symbols['__data_load_start']:symbols['__data_load_start']+de-ds]
            restore(initial,test_image);put('po_epoch',91);put('po_native_prepare_open',opened);put('memo_test_fail_at',io_fail,2)
            mem[STATE:STATE+32]=state;mem[CFG:CFG+9]=cfg;mem[OAM:OAM+256]=oam;mem[WORK-1:WORK+449]=b'\\xa5'*450;mem[ROW-1:ROW+12]=b'\\xa5'*13
            args={24:STATE&255,25:STATE>>8,22:CFG&255,23:CFG>>8,20:OAM&255,21:OAM>>8,18:WORK&255,19:WORK>>8}
            if null:low=(24,22,20,18)[null-1];args[low]=args[low+1]=0
            fault=interrupt;fault_seen=False
            status,_=call('Begin',args)
            first=(status,bytes(mem[STATE:STATE+32]),bytes(mem[WORK:WORK+448]),tuple(bus.reads),tuple(bus.stores),hashlib.sha256(bus.image).digest(),value('memo_test_io_count',2),fault_seen)
            if interrupt:assert fault_seen and not status and mem[STATE+10]==3,(label,number)
            if io_fail:assert not status and mem[STATE+10]==2,(label,number)
            fault=None
            recovery=None
            if interrupt or io_fail:
                put('po_epoch',92);put('po_native_prepare_open',1);put('memo_test_fail_at',0,2);bus.reads.clear();bus.stores.clear()
                recovered=begin();assert recovered and mem[STATE+12]==0 and mem[STATE+14:STATE+32]==b'\\xff'*18
                recovery=(recovered,bytes(mem[STATE:STATE+32]),bytes(mem[WORK:WORK+448]),tuple(bus.reads),tuple(bus.stores),hashlib.sha256(bus.image).digest())
            results.append((first,recovery))
        assert results[0]==results[1],(number,label,results[0][0][:2],results[1][0][:2])
        first,recovery=results[0];direct_counts[label]=direct_counts.get(label,0)+1;recovery_count+=int(recovery is not None)
        direct_digest.update(bytes(state)+cfg+oam+bytes((opened,null,io_fail))+hashlib.sha256(test_image).digest())
        direct_digest.update(repr(results[0]).encode())
        if number%128==0:print('PASS Begin C/ASM direct',number,'/',len(pending),flush=True)
    program,symbols,flash=candidate;fault=None
    bind(ROOT/'tools/test_native_row_memo_begin_fuzz.py')
'''+source[pos:]
    old='minimum_SPI_write_gap=bus.minimum_write_gap,'
    new='minimum_SPI_write_gap=protocol_gap,direct_C_ASM_Begin_cases=len(pending),direct_Begin_counts=direct_counts,direct_Begin_recoveries=recovery_count,direct_Begin_sha256=direct_digest.hexdigest(),'
    assert source.count(old)==1;source=source.replace(old,new)
    return source

if __name__=='__main__':
    base=ROOT/'tools/test_native_row_memo_spi.py'
    exec(compile(variant(base.read_text()),str(base),'exec'),dict(__name__='__main__',__file__=str(base)))
