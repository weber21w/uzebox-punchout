#!/usr/bin/env python3
"""Keep old IF01 outcomes and execute every selective commit/input class."""
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

EXTRA=r'''
    # Explicit input classes. No gameplay/frame output is inferred from this
    # protocol unit; the complete live producer is tested independently.
    delta_cases=[];delta_faults=0
    def delta_prepare(m,flags):
        base,warm=warm_states[m];restore(*warm)
        if flags&1:mem[CFG+4]^=1
        if flags&2:mem[OAM+17]^=7
        if flags&4:bus.image[7962+9]^=3
        wanted=bytes(bus.image[7962:8173])
        expected_mode=3 if flags else 2
        assert call('PO_NativeImmutableReuse_Probe',probe,'delta-probe')==expected_mode
        assert mem[CACHE+36]==flags and mem[CACHE+37]==1
        assert int.from_bytes(mem[CACHE+34:CACHE+36],'little')==sum(warm[1][7962:8173])&65535
        latch=bytes((i*13+m+flags)&255 for i in range(30));mem[WORK+398:WORK+428]=latch
        if flags:assert call('PO_NativeImmutableReuse_Latch',args(CACHE,WORK+398,WORK),'delta-latch')
        assert call('PO_NativeImmutableReuse_Invalidate',args(CACHE),'delta-invalidate')
        expected=bytearray(bus.image)
        cfg_now=bytes(mem[CFG:CFG+32]);oam_now=bytes(mem[OAM:OAM+256]);field=bytes(mem[FIELD:FIELD+4])
        expected[base+4]=1;expected[base+5:base+37]=cfg_now;expected[base+37:base+293]=oam_now
        expected[base+293:base+504]=wanted;expected[base+512:base+542]=latch
        total=(sum(cfg_now)+sum(oam_now)+sum(wanted)+sum(latch))&65535
        raw=bytearray(total.to_bytes(2,'little')+field+b'\0\0');raw[6:8]=((sum(raw[2:6])^0xa751)&65535).to_bytes(2,'little')
        expected[base+504:base+512]=raw
        return base,(bytes(mem),bytes(bus.image)),bytes(expected),field
    for m in range(14):
        for flags in range(8):
            base,state,expected,field=delta_prepare(m,flags);restore(*state)
            assert call('PO_NativeImmutableReuse_Commit',commit,'delta-commit')
            assert bytes(bus.image)==expected and mem[FIELD:FIELD+4]==field
            addresses=list(range(base+512,base+542))
            if flags&1:addresses+=list(range(base+5,base+37))
            if flags&2:addresses+=list(range(base+37,base+293))
            if flags&4:addresses+=list(range(base+293,base+504))
            addresses+=list(range(base+504,base+512))+[base+4]
            assert [at for at,v in bus.stores]==addresses
            assert len(bus.reads)==(211 if flags&4 else 0)
            delta_cases.append(dict(match=m,flags=flags,writes=len(addresses),reads=len(bus.reads)))
            assert call('PO_NativeImmutableReuse_Probe',probe,'delta-hit')==2 and mem[FIELD:FIELD+4]==field
    for flags in range(8):
        base,state,expected,field=delta_prepare(11,flags)
        # Every transfer boundary and its midpoint, including the physical
        # final ready store. Restore resets bus counters at Commit entry.
        lengths=[30]+([32] if flags&1 else [])+([128,128] if flags&2 else [])+([211] if flags&4 else [])+[8,1]
        positions=set();n=0
        for length in lengths:
            positions.update((n+1,n+(length+1)//2,n+length));n+=length
        for event in ('epoch','close','owner'):
            points=[('write',p) for p in sorted(positions)]
            if flags&4:points += [('read',p) for p in (1,106,211)]
            for kind,position in points:
                restore(*state);fault=(kind,position,event);fault_seen=False
                assert not call('PO_NativeImmutableReuse_Commit',commit,'delta-interrupt') and fault_seen,(flags,kind,position,event)
                fault=None;assert mem[FIELD:FIELD+4]==field and mem[CACHE+10]==3 and mem[CACHE+11]==0
                # Even if ready physically landed, the failed transaction
                # cannot hit. Reopen a fresh epoch and force a full rebuild.
                put('po_epoch',92);put('po_native_prepare_open',1);put('po_native_source_front',1)
                assert call('PO_NativeImmutableReuse_Probe',probe,'delta-recovery-probe')==1
                assert not mem[CACHE+37]
                assert call('PO_NativeImmutableReuse_Invalidate',args(CACHE),'delta-recovery-invalidate')
                n=len(bus.stores)
                assert call('PO_NativeImmutableReuse_Commit',commit,'delta-recovery-commit')
                # The separate invalidation is one additional byte: a full
                # Commit writes538, while the full transaction writes539.
                assert len(bus.stores)-n==538 and bytes(bus.image)==expected,(flags,kind,position,event,len(bus.stores)-n,[(i,a,b) for i,(a,b) in enumerate(zip(bus.image,expected)) if a!=b][:12])
                assert call('PO_NativeImmutableReuse_Probe',probe,'delta-recovery-hit')==2
                delta_faults+=1
    for path in (ROOT/'tools/test_native_delta_protocol.py',ROOT/'src/NativeDeltaReuse.h'):bind(path)
'''

def variant(text):
    def change(old,new):
        nonlocal text
        assert text.count(old)==1,(old,text.count(old));text=text.replace(old,new)
    change('(CACHE,34)', '(CACHE,38)')
    change('before=bytes(mem[CACHE:CACHE+34]);assert not call(', 'before=bytes(mem[CACHE:CACHE+38]);assert not call(')
    change("mem[CACHE:CACHE+34]==before", "mem[CACHE:CACHE+38]==before")
    change('    for path in (Path(__file__),',EXTRA+'\n    for path in (Path(__file__),')
    change('actual_AVR=True,profiles=14,','actual_AVR=True,profiles=14,state_bytes=38,core_ABI_bytes=34,delta_classes=delta_cases,delta_faults=delta_faults,')
    return text

if __name__=='__main__':
    path=ROOT/'tools/test_native_immutable_reuse_protocol.py'
    exec(compile(variant(path.read_text()),str(path),'exec'),dict(__name__='__main__',__file__=str(path)))
