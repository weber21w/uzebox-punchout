"""Generate the playable lossless indexed-pixel scanline kernel.
Palette page 0x100 maps each input byte to its high-nibble RGB332 color.
SWAP selects the second pixel. SPI transfers overlap lookup and scanout.
Four clears run in the mixer wait; clear the remaining next buffer at 52..95 and the displayed buffer at 96..207.
The linker reserves the palette page; build_playable.py balances the ISR.
"""
from pathlib import Path
import json



def generate(precycles=75):
    ops=[];clock=0;outputs=[];done={};nodes=[]
    for n in range(44):nodes.append(((-1,f'clear{n}'),'st Z+,r11',2,{(-1,f'clear{n-1}')} if n else set()))
    nodes.append(((-1,'palette'),'ldi r31,1',1,{(-1,'clear43')}))
    for b in range(32):
        def add(k,op,cost,deps):nodes.append(((b,k),op,cost,set(deps)))
        add('in','in r30,0x2e',1,[(b-1,'out'),(b-1,'hi')] if b else [(-1,'palette')])
        add('out','out 0x2e,r18' if b<31 else 'nop',1,[(b,'in')])
        add('lo','ld r19,Z',2,[(b,'in')]+([(b-1,'storelo')] if b else []))
        add('swap','swap r30',1,[(b,'lo')])
        add('hi','ld r21,Z',2,[(b,'swap')]+([(b-1,'storehi')] if b else []))
        add('storelo','st X+,r19',2,[(b,'lo')]+([(b-1,'storehi')] if b else []))
        add('storehi','st X+,r21',2,[(b,'hi'),(b,'storelo')])
    def emit(op,cost):
        nonlocal clock
        ops.append((clock,op,cost));clock+=cost
    def work(budget):
        while budget:
            ready=[]
            for key,op,cost,deps in nodes:
                if key in done or cost>budget or not deps<=done.keys():continue
                if key[1]=='in' and clock<(done[(key[0]-1,'out')]+17 if key[0] else 65):continue
                ready.append((key,op,cost))
            if ready:
                key,op,cost=min(ready,key=lambda n:(0 if n[0][1]=='out' else 1 if n[2]==2 else 2,n[0][0],0 if n[0][1].startswith('store') else 1))
                done[key]=clock;emit(op,cost);budget-=cost
            else:emit('nop',1);budget-=1
    # The command was sent before the mixer, so its transfer has already
    # completed. Begin the address immediately; data is ready at clock 65.
    # Model those four OUTs explicitly; other slots can host palette decoding.
    for stop,reg in ((0,23),(16,25),(32,24),(48,18)):
        work(stop-clock);emit(f'out 0x2e,r{reg}',1)
    work(precycles-clock)
    pre_received=sum(k=='in' for b,k in done)
    for x in range(240):
        duration=6;start=clock
        if x<8 or x>=232:pass # Mat border can go directly to the DAC.
        elif 104<=x<216:
            emit('ld r20,Y',2);emit('st Y+,r11',2)
        else:emit('ld r20,Y+',2)
        work(duration-1-(clock-start))
        emit('out 0x08,r11' if x<8 or x>=232 else 'out 0x08,r20',1);outputs.append(clock)
    work(4) # Finish the final decoded pair in the former end-of-row wait.
    return ops,dict(precycles=precycles,pre_received=pre_received,received=sum(k=='in' for b,k in done),stored_pixels=sum(k.startswith('store') for b,k in done),total_cycles=clock,pixel_cycles=clock-precycles-4,tail_cycles=4,video_output_cycles=outputs,complete=len(done)==len(nodes))


def build_packed_pixels(path):
    ops,report=generate(75)
    assert report['complete'] and report['total_cycles']==1519
    path.write_text('/* Generated lossless indexed pixels: 75 + 1440 + 4 cycles. */\n'+''.join(' '+op+'\n' for _,op,_ in ops))
    return report

