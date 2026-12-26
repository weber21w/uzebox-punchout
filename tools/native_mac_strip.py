"""Isolated fixed-clock experiment for the native referee's wide KO balloon.

Eight black/green pixels at x208..215 are emitted directly. Normal rows keep
reading their existing framebuffer. The seven balloon rows then fit the
unchanged 77-cycle Mac drawing slot. No production generator is modified.
"""
import inspect
from generate_triplet_pixels import generate as original_generate,FIFO


def transform(source,single_cycle_close=True):
    marker='    def emit(op,cost):'
    setup=r'''
    # Keep Z available for clears and RGB lookup.  A ROM lookup here pushes
    # the last RGB group into the middle region's single-cycle work slots.
    # For rows 145..151 the edge mask is 0x87 and the middle mask is 0x33.
    # For indices 0..6, bit0 | (bit1 ^ bit2) identifies the middle rows.
    ko_ops=[
        ('mov r18,r10',1),('subi r18,145',1),('lds r23,KOFLAG',2),
        ('or r18,r23',1),('cpi r18,7\n sbc r23,r23',2),('bst r23,0',1),
        ('mov r23,r18',1),('lsr r18',1),('lsr r18',1),('lsr r23',1),
        ('eor r18,r23',1),('adc r18,r18',1),('mov r23,r18',1),
        ('lsr r23',1),('or r18,r23',1),('andi r18,1',1),
        ('neg r18',1),('andi r18,0xb4',1),('ldi r23,0x87',1),('eor r18,r23',1)]
    for i,(op,cost) in enumerate(ko_ops):
        deps=[('ko_lookup',i-1)] if i else []
        if i==6:deps.append(('meta_save',3))
        add(('ko_lookup',i),op,cost,deps)
    # The middle pixels offer single-cycle work slots.  Closing SPI in three
    # such slots frees a two-cycle slot after the direct strip for RGB stores.
    nodes[:]=[n for n in nodes if n[0]!=('close_spi',0)]
    for i,op in enumerate(('in r23,PORTA','ori r23,16','out PORTA,r23')):
        add(('ko_close',i),op,1,[('ko_close',i-1)] if i else [('ko_lookup',19)])

'''
    if not single_cycle_close:setup=setup[:setup.index('    # The middle pixels')]
    assert source.count(marker)==1;source=source.replace(marker,setup+marker)
    marker="                if key==('source_in',0) and clock<65:continue"
    extra=marker+"\n                if key[0]=='ko_lookup' and clock<49:continue"
    assert source.count(marker)==1;source=source.replace(marker,extra)
    marker='    for x in range(240):\n        start=clock'
    block=r'''
    for x in range(240):
        if 209<=x<=216:continue
        if x==208:
            begin=clock;normal=['brts .Lko_direct','ld r20,Y','st Y+,r11','out VIDEO,r20']
            for n in range(209,216):normal+=['ld r20,Y','st Y+,r11','nop','out VIDEO,r20']
            normal+=['ld r20,Y+','nop','rjmp .Lko_output216','.Lko_direct:']
            for bit in range(8):
                normal+=['mov r20,r16',f'sbrc r18,{bit}','mov r20,r17']
                if bit:normal+=['st Y+,r11']
                normal+=['out VIDEO,r20']
            normal+=['st Y+,r11','ld r20,Y+','nop','.Lko_output216:','out VIDEO,r20']
            emit('\n '.join(normal),54)
            outputs.extend(begin+6*(i+1) for i in range(9))
            continue
        start=clock'''
    assert source.count(marker)==1;source=source.replace(marker,block)
    return source

def generate(two_order=None,one_order=None):
    source=transform(inspect.getsource(original_generate).replace('def generate(', 'def _generate(',1))
    namespace={'FIFO':FIFO};exec(source,namespace)
    return namespace['_generate'](two_order=two_order,one_order=one_order,
        clear_count=44,compact_tail=True,mac_x_io=True,literal_xor_blue=True)

if __name__=='__main__':
    import json
    ops,report=generate()
    print(json.dumps({k:v for k,v in report.items() if k!='video_output_cycles'},indent=2))
    baseline=original_generate(clear_count=44,compact_tail=True,mac_x_io=True,literal_xor_blue=True)[1]
    assert report['video_output_cycles']==baseline['video_output_cycles'],'Pixel phase changed'
