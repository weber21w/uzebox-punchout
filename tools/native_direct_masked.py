"""Hybrid masked/expanded native source schedule with a pending trim byte.

Record OP(address/x), A(previous), B(previous), trim-code. A physical read
starts prefix bytes before the literal; a flash mask clears every byte not
owned by that literal. The selected19- or22-byte physical read must stay in
one SPI bank, even though its unowned bytes are ignored.
The masked entry reads19 bytes and synthesizes a seven-pixel blue tail. Its
omitted28 erase cells MUST be covered by the complete64-pixel source window.
The full entry keeps the old clears and requires a complete22-byte source.
Both prefetch9 command bytes and launch a tenth receive across the77-clock
font call. Saving the old line base in r0:r1 replaces the final work NOP and
frees one post-font instruction to receive that byte. All three mask loads
fit the existing5+8 mixer padding, with3 clocks restoring the erase-gap I/O.
The complete mixer/ISR still needs integration and verification.
This is a candidate component, not a selected frontend or complete game.
"""
import inspect

from generate_triplet_pixels import generate as original_generate
from native_mac_strip import transform


def masks():
    result=bytearray(768)
    for code in range(256):
        original=code
        prefix=22;length=0
        if code<253:
            prefix=0;n=22
            while code>=n:code-=n;n-=1;prefix+=1
            length=code+1
        value=((1<<length)-1)<<prefix
        if original==21:value|=1<<23
        for page in range(3):result[page*256+original]=value>>(8*page)&255
    return bytes(result)


def generate(*,two_order=None,one_order=None,clear_count=16,ko=True,masked=True,zero_tail_bytes=3,pending_trim=True,dispatch_cycles=0,legacy_ko=False):
    assert 0<=zero_tail_bytes<=4
    source_bytes=22-zero_tail_bytes
    source=inspect.getsource(original_generate).replace('def generate(', 'def _generate(',1)
    if zero_tail_bytes:
        source=source.replace('    for byte in range(22):','''    for byte in range(22):
        if byte >= SOURCE_BYTES:
            for pixel in range(byte*3,min(64,byte*3+3)):
                add(('store',pixel),'st X+,r11',2,[('store',pixel-1)])
            continue''')
        source=source.replace("'out SPDR,r18' if byte<21 else 'nop'","'out SPDR,r18' if byte<SOURCE_BYTES-1 else 'nop'")
        source=source.replace("previous=('source_in',21) if compact_tail else ('source_out',21)",
            "previous=('source_in',SOURCE_BYTES-1) if compact_tail else ('source_out',21)")
    source=source.replace('count=6 if interleaved_commands else 3',f'count={9 if pending_trim else 10} if interleaved_commands else 3')
    source=source.replace("'mov r19,r23','mov r21,r23','mov r22,r23',None)[number]",
        "'mov r19,r23',None,None,None,'mov r24,r23','mov r25,r23',None,None)[number]")
    source=source.replace('            if number>=2:\n','            if 2<=number<6:\n')
    begin=source.index('                if number==5 and mac_x_io:')
    end=source.index('        if not transaction and not interleaved_commands:',begin)
    source=source[:begin]+'''                if number>=3:
                    if number==5 and MASKED:
                        key=('meta_park',number)
                        add(key,'out GPIOR2,r23',1,[previous]);previous=key
                        add(('meta_save',number-2),'in r8,GPIOR2',1,[previous,('source_mask',(number-2)*8-1)])
                    else:
                        add(('meta_save',number-2),f'mov r{number+3},r23',1,[previous,('source_mask',(number-2)*8-1)])
                else:
                    add(('meta_save',number-2),'sts META,r19',2,[previous])
            if number==9:
                add(('trim_save',0),'sts TRIM,r23',2,[previous])
'''+source[end:]
    marker="            if number>=2:deps.append(('store',47))"
    source=source.replace(marker,marker+"\n            if number in (6,7):deps.append(('copy',number+10))\n            if number in (4,5):deps.append(('meta_save',number-3))")
    # The third mask ends at byte21, rather than an imaginary byte23.
    source=source.replace("('source_mask',(number-2)*8-1)","('source_mask',min(SOURCE_BYTES-1,(number-2)*8-1))")
    source=source.replace("[('meta_in',5)]","[('meta_in',9),('trim_save',0)]")
    if pending_trim:
        source=source.replace("add(('close_spi',0),'sbi PORTA,4',2,[('meta_in',9),('trim_save',0)])",
            "add(('close_spi',0),'out SPDR,r18',1,[('meta_in',8)])")
    # Masking may happen while the next SPI transfer runs. Every consumer of
    # a source byte waits for its constant two-clock conditional-clear block.
    marker="        if not compact_tail or byte<21:"
    source=source.replace(marker,"""        if byte==15:
            add(('mask15_prepare',0),'mov r23,r7',1,[('clear_gap',2)])
            add(('mask15_prepare',1),'lsl r23\\n sbc r23,r23',2,[('mask15_prepare',0)])
            add(('source_mask',byte),'and r9,r23',1,[('source_in',byte),('mask15_prepare',1)])
        else:
            add(('source_mask',byte),f'sbrs r{6+byte//8},{byte%8}\\n clr r{FIFO[byte%6]}',2,[('source_in',byte)])
"""+marker)
    source=source.replace("deps=[('source_in',byte),('store',62)]","deps=[('source_mask',byte),('store',62)]")
    source=source.replace("deps=[('source_in',byte)])","deps=[('source_mask',byte)])")
    # The previous replacement includes the just-added mask dependency.
    source=source.replace("2,[('source_mask',byte)])","2,[('source_in',byte)])")
    source=source.replace("'nop',deps=[('source_mask',byte)])","'nop',deps=[('source_in',byte)])")
    source=source.replace("deps=[('source_in',byte),('load',byte*3-1)","deps=[('source_mask',byte),('load',byte*3-1)")
    if not masked:
        start=source.index('        if byte==15:')
        end=source.index('        if not compact_tail or byte<21:',start)
        source=source[:start]+source[end:]
        source=source.replace("('source_mask',byte)","('source_in',byte)")
        source=source.replace("('source_mask',min(SOURCE_BYTES-1,(number-2)*8-1))","('source_in',min(SOURCE_BYTES-1,(number-2)*8-1))")
    if ko:
        source=transform(source,single_cycle_close=False)
        if not legacy_ko:
            begin=source.index('    ko_ops=[');end=source.index('    for i,(op,cost) in enumerate(ko_ops):',begin)
            source=source[:begin]+'''    ko_ops=[
        ('mov r18,r10',1),('subi r18,145',1),('lds r23,KOFLAG',2),
        ('or r18,r23',1),('cpi r18,7\\n sbc r23,r23',2),('bst r23,0',1),
        ('subi r18,1',1),('cpi r18,5\\n sbc r18,r18',2),
        ('andi r18,0xac',1),('subi r18,0x79',1)]
'''+source[end:]
            source=source.replace("        if i==6:deps.append(('meta_save',3))\n",'')
        if masked:source=source.replace("[('clear_gap',2)])","[('ko_lookup',5),('clear_gap',2)])",1)
    marker='    def emit(op,cost):'
    setup='''
    for i,op in enumerate(('in r23,GPIOR2','add r30,r23','adc r31,r3')):
        add(('clear_gap',i),op,1,[('clear_gap',i-1)] if i else [('clear',11)])
    for node in nodes:
        if node[0]==('clear',12):node[3].add(('clear_gap',2))

'''
    if clear_count==44:setup=setup.replace("('clear',11)","('clear',27)").replace("('clear',12)","('clear',28)")
    if clear_count==16:
        setup='''
    for i,(op,cost) in enumerate((('in r23,GPIOR2',1),('tst r23\\n breq .Lgap_ready\\n subi r23,-28\\n.Lgap_ready:',3),('add r30,r23',1),('adc r31,r3',1))):
        add(('clear_gap',i),op,cost,[('clear_gap',i-1)] if i else [])
    for node in nodes:
        if node[0]==('clear',0):node[3].add(('clear_gap',3))
        if node[0]==('ko_lookup',0):node[3].add(('clear_gap',3))

'''
        source=source.replace("('clear_gap',2)","('clear_gap',3)")
    source=source.replace(marker,setup+marker)
    if dispatch_cycles:
        source=source.replace("work(stop-clock);emit(f'out SPDR,r{register}',1)",
            f"work(stop-clock);emit(f'out SPDR,r{{register}}',1)\n        if not stop:emit('DISPATCH',{dispatch_cycles})")
    scope={'FIFO':(0,1,2,9,24,25),'SOURCE_BYTES':source_bytes,'MASKED':masked};exec(source,scope)
    return scope['_generate'](two_order=two_order,one_order=one_order,clear_count=clear_count,compact_tail=True,
        mac_x_io=True,literal_xor_blue=True,interleaved_commands=True)


def hybrid():
    fast,fast_report=generate(dispatch_cycles=3,legacy_ko=False)
    full,full_report=generate(clear_count=44,masked=False,zero_tail_bytes=0,dispatch_cycles=3,legacy_ko=True)
    for ops,report in ((fast,fast_report),(full,full_report)):
        assert report['complete'] and report['total_cycles']==1523
        assert report['stored_pixels']==64 and report['metadata_bytes']==9
        assert ops[0]==(0,'out SPDR,r23',1) and ops[1]==(1,'DISPATCH',3)
        assert ops[-2:]==[(1521,'nop',1),(1522,'nop',1)]
    assert fast_report['video_output_cycles']==full_report['video_output_cycles']
    code=['.text','.global hybrid_test','hybrid_test:',' out SPDR,r23',
        ' sbrc r8,7',' rjmp .Lhybrid_full',' nop']
    for name,ops in (('fast',fast),('full',full)):
        if name=='full':code+=['.Lhybrid_full:']
        for clock,op,cost in ops[2:-2]:
            assert 4<=clock<1521
            if clock==1519:
                assert op=='nop' and cost==1
                op='movw r0,r12'
            code+=[' '+op.replace('.L',f'.Lhybrid_{name}_')]
        code+=[' rjmp hybrid_done']
    code+=['.global hybrid_done','hybrid_done:',' ret']
    return code,dict(masked=fast_report,full=full_report)


if __name__=='__main__':
    import json
    _,report=hybrid()
    print(json.dumps({name:{key:value for key,value in result.items() if key not in ('video_output_cycles','missing')}
        for name,result in report.items()},indent=2))
