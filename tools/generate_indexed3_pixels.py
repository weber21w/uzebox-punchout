"""Schedule lossless 3-bit opponent fetches in the existing video pixel slots.

The full row stays resident; no pose decompression runs in the main thread.
This generator preserves the existing 75+1440+4-cycle body-slot boundary.
"""


def generate(precycles=75):
    nodes=[];done={};ops=[];clock=0;outputs=[]
    def add(key,op,cost,deps=()):nodes.append((key,op,cost,set(deps)))
    for n in range(44):
        add(('clear',n), 'st Z+,r11',2,[('clear',n-1)] if n else [])
    add(('palette',0),'ldi r31,1',1,[('clear',43)])
    for group in range(8):
        for k,register in enumerate((22,23,24)):
            byte=group*3+k
            deps=[('out',byte-1)] if byte else []
            if group:deps.append(('decode',(group-1)*8+(2 if k==0 else 5 if k==1 else 7),2 if k==1 else 0))
            add(('in',byte),f'in r{register},0x2e',1,deps)
            add(('out',byte),'out 0x2e,r18' if byte<23 else 'nop',1,[('in',byte)])
        sequences=[
            ['mov r30,r22'],
            ['mov r30,r22','lsl r30','lsl r30','lsl r30'],
            ['mov r30,r22','swap r30','lsl r30','lsl r30','bst r23,7','bld r30,5'],
            ['mov r30,r23','lsl r30'],
            ['mov r30,r23','swap r30'],
            ['mov r30,r24','lsr r30','bst r23,0','bld r30,7'],
            ['mov r30,r24','lsl r30','lsl r30'],
            ['mov r30,r24','swap r30','lsl r30'],
        ]
        for p,sequence in enumerate(sequences):
            pixel=group*8+p;previous=('load',pixel-1) if pixel else ('palette',0)
            deps=[previous,('in',group*3+(0 if p<2 else 1 if p<5 else 2))]
            for i,op in enumerate(sequence):
                key=('decode',pixel,i);add(key,op,1,deps);deps=[key]
            register=19 if pixel%2==0 else 21
            deps.append(('store',pixel-2) if pixel>=2 else ('palette',0))
            add(('load',pixel),f'ld r{register},Z',2,deps)
            add(('store',pixel),f'st X+,r{register}',2,[('load',pixel)]+([('store',pixel-1)] if pixel else []))

    def emit(op,cost):
        nonlocal clock
        ops.append((clock,op,cost));clock+=cost

    def work(budget):
        while budget:
            ready=[]
            for key,op,cost,deps in nodes:
                if key in done or cost>budget or not deps<=done.keys():continue
                if key[0]=='in' and clock<(done[('out',key[1]-1)]+17 if key[1] else 65):continue
                ready.append((key,op,cost))
            if not ready:emit('nop',1);budget-=1;continue
            key,op,cost=min(ready,key=lambda n:(0 if n[0][0]=='out' else 1 if n[2]==2 else 2,str(n[0])))
            done[key]=clock;emit(op,cost);budget-=cost

    for stop,register in ((0,23),(16,25),(32,24),(48,18)):
        work(stop-clock);emit(f'out 0x2e,r{register}',1)
    work(precycles-clock)
    for x in range(240):
        start=clock
        if x<8 or x>=232:pass
        elif 104<=x<216:
            emit('ld r20,Y',2);emit('st Y+,r11',2)
        else:emit('ld r20,Y+',2)
        work(5-(clock-start))
        emit('out 0x08,r11' if x<8 or x>=232 else 'out 0x08,r20',1)
        outputs.append(clock)
    work(4)
    return ops,dict(complete=len(done)==len(nodes),nodes=len(nodes),scheduled=len(done),
        received=sum(k[0]=='in' for k in done),stored_pixels=sum(k[0]=='store' for k in done),
        total_cycles=clock,video_output_cycles=outputs,
        missing=[str(k) for k,_,_,_ in nodes if k not in done])


if __name__=='__main__':
    import json
    ops,report=generate()
    print(json.dumps(report,indent=2))
    assert report['complete'] and report['received']==24 and report['stored_pixels']==64
    assert report['total_cycles']==1519
