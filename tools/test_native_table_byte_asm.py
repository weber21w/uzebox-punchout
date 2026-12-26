#!/usr/bin/env python3
"""Original-C/ASM cached table reads including full state and physical IO."""
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]


def variant(source):
    def replace(old,new):
        nonlocal source
        assert source.count(old)==1,old
        source=source.replace(old,new)
    replace('    template={};images=', '''    cache_fields=(('lo',2),('hi',2),('base',2),('cached_match',1),('bytes',16),('valid',1),('block',4),('native_map',4))
    leaf_hits=0
    def cache_state(t,mem):
        return tuple(bytes(mem[t[1][name]&65535:(t[1][name]&65535)+n]) for name,n in cache_fields)
    template={};images=''')
    replace('        nonlocal faults\n','        nonlocal faults,leaf_hits\n')
    replace('        saved={r:rng.randrange(256)', '''        expected_hit=False
        if entry=='PO_TableByte':
            lo,hi,base,match,data,valid,block,mapping=cache_state(target,mem)
            p=args[24]|args[25]<<8
            lo,hi,base,block=(int.from_bytes(x,'little') for x in (lo,hi,base,block))
            expected_hit=bool(valid[0] and match[0]==mem[symbols['po_opponent']&65535] and lo<=p<hi and block==(((base<<3)+(p-lo))&~15))
        saved={r:rng.randrange(256)''')
    replace('if fault and not seen and at==0x4e and bus.reads:',
            'if fault and not seen and at==0x4e and len(bus.reads)==fault:')
    replace("        return (final[24]|final[25]<<8,bytes(mem[G:G+9]),bytes(mem[WORK:WORK+34]),mem[symbols['po_error']&65535],bus.reads,seen)",'''        if entry=='PO_TableByte':
            final[25]=0
            if index==1 and expected_hit:
                assert not bus.reads and not any(at>=0xf00 for at in writes)
                leaf_hits+=1
        else:final[24]=final[25]=0
        return (final[24]|final[25]<<8,bytes(mem[G:G+9]),bytes(mem[WORK:WORK+34]),mem[symbols['po_error']&65535],bus.reads,seen,cache_state(target,mem))''')
    start=source.index('    keys=json.loads(');end=source.index('    for path in (Path(__file__),',start)
    source=source[:start]+'''    chains={};total_reads=0;successful_faults=0
    def check(match,p,label,patch=None,image=None,chain=None,fault=False,reset=False):
        nonlocal total_reads,successful_faults
        image=images[match] if image is None else image
        results=[]
        for i,t in enumerate(targets):
            mem=bytearray(chains.get((chain,i),template[match,i]) if chain is not None else template[match,i])
            if patch:
                for name,raw in patch.items():
                    at=t[1][name]&65535
                    if isinstance(raw,int):
                        length=dict(cache_fields).get(name,1);raw=raw.to_bytes(length,'little')
                    mem[at:at+len(raw)]=raw
            args={24:p&255,25:p>>8}
            results.append(invoke(t,i,mem,image,'PO_TableReset' if reset else 'PO_TableByte',args,fault))
            if chain is not None:chains[chain,i]=bytes(mem)
        assert results[0]==results[1],(label,match,hex(p),patch,results)
        value,g,work,error,trace,seen,state=results[0]
        counts[label]=counts.get(label,0)+1;total_reads+=len(trace);successful_faults+=seen
        digest.update(struct.pack('<BHHBB',match,p,value,error,seen)+b''.join(state))
        digest.update(hashlib.sha256(b''.join(at.to_bytes(4,'little') for at in trace)).digest())
    for match in range(14):
        for page in range(128,256):
            for offset in (0,1,15,16,127,254,255):
                check(match,(page<<8)|offset,'sparse-page-edges',chain=('sparse',match))
        image=images[match];at=int.from_bytes(image[32796:32800],'little');edges=set()
        for _ in range(64):
            low,high,base=struct.unpack('<HHH',image[at:at+6]);at+=6
            if not high:break
            for edge in (low-1,low,low+1,low+15,low+16,high-1,high,high+1):
                edges.add(edge&65535)
        else:raise AssertionError('Missing original table sentinel')
        for p in sorted(edges):check(match,p,'directory-edges',chain=('directory',match))
        print('PASS table sparse map/directory',match,flush=True)
    for _ in range(4096):
        match=rng.randrange(14);p=rng.randrange(65536)
        patch=dict(lo=rng.randrange(65536),hi=rng.randrange(65536),base=rng.randrange(8192),cached_match=rng.choice((match,match^1,255)),valid=rng.choice((0,1,255)),block=rng.randrange(1<<32),bytes=bytes(rng.randrange(256) for _ in range(16)),po_error=rng.randrange(256))
        check(match,p,'seeded-cache-state',patch)
    for _ in range(1024):
        match=rng.randrange(14);low=rng.randrange(65535);high=rng.randrange(low+1,65536);p=rng.randrange(low,high);base=rng.randrange(65536)
        patch=dict(lo=low,hi=high,base=base,cached_match=match,valid=rng.choice((1,255)),block=((base<<3)+(p-low))&~15,bytes=bytes(rng.randrange(256) for _ in range(16)))
        check(match,p,'forced-leaf-hit',patch)
    for match in range(14):
        rs=targets[0][1];start=rs['native_map']&65535;mapping=int.from_bytes(template[match,0][start:start+4],'little')
        for page in (0,1,511,512,65535):
            image=bytearray(images[match]);at=mapping+(0xd2-0x80)*2;image[at:at+2]=struct.pack('<H',page)
            for valid in (0,1):
                check(match,0xd20f,'native-page-bounds',dict(lo=0,hi=0,valid=valid,block=0,bytes=bytes((91,))*16),bytes(image))
    for _ in range(256):
        match=rng.randrange(14);image=bytearray(images[match]);at=0x1f000
        image[32796:32800]=struct.pack('<I',at)
        image[at:at+18]=struct.pack('<HHHHHHHHH',0x100,0x200,8191,0x300,0x400,2,0,0,0)
        p=rng.choice((0,255,256,257,271,272,511,512,767,768,1023,1024,32767))
        check(match,p,'mutated-directory',dict(lo=0,hi=0,valid=0),bytes(image))
    # Keep every actual refill inside the allocated128K provider contract.
    # Full16-bit bases are exercised on forced hits and on a directory lookup
    # with a matching cached block; no SPI address-model bounds are relaxed.
    for offset in range(64):
        match=11;image=bytearray(images[match]);at=0x1f000
        image[32796:32800]=struct.pack('<I',at)
        image[at:at+12]=struct.pack('<HHHHHH',0x100,0x200,65535,0,0,0)
        check(match,0x100+offset,'full-base-directory-hit',dict(lo=0,hi=0,valid=255,block=((65535<<3)+offset)&~15),bytes(image))
    for match in (0,11,13):
        for p in (0x101,0x8000,0xd20f,0xffff):
            for nth in (1,2,3,5,9,17):
                check(match,p,'read-epoch-retry',dict(lo=0,hi=0,valid=0),fault=nth)
    for _ in range(128):
        match=rng.randrange(14);patch=dict(lo=rng.randrange(65536),hi=rng.randrange(65536),base=rng.randrange(65536),cached_match=rng.randrange(256),valid=rng.randrange(256),block=rng.randrange(1<<32),native_map=rng.randrange(1<<32))
        check(match,0,'reset-preserves-other-state',patch,reset=True)
    faults=successful_faults
    bind(ROOT/'tools/test_native_table_byte_asm.py')
'''+source[end:]
    replace('cases=sum(counts.values()),cases_by_kind=counts,accepted=accepted,unknown=unknown,blank=blank,',
            'cases=sum(counts.values()),cases_by_kind=counts,leaf_hits=leaf_hits,physical_payload_reads=total_reads,complete_table_cache_state=True,leaf_hit_zero_stack_and_IO=True,')
    replace('all_catalog_keys_all14images=True,','all_catalog_keys_all14images=False,all128sparse_pages_all14images=True,')
    replace('mutated_catalog_cases=512,seeded_strip_cases=4096,','mutated_catalog_cases=0,seeded_strip_cases=0,seeded_cache_states=4096,')
    replace("'PASS shared glyph C/ASM'","'PASS table byte C/ASM'")
    return source

if __name__=='__main__':
    base=ROOT/'tools/test_native_glyph_select_asm.py'
    exec(compile(variant(base.read_text()),str(base),'exec'),dict(__name__='__main__',__file__=str(base)))
