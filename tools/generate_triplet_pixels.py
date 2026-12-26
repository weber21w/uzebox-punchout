"""Experimental fixed-clock body kernel with RGB triplets and SPI commands.

Six GPRs prefetch source codes. Opponent addresses and Mac's next X live
in GPIOR0/1/2; three remaining command bytes use three SRAM cells.
The resident schedule retains the original four mixer clears and all
44 remaining clears, along with the unchanged 77-clock Mac entries.
"""


FIFO=(0,1,2,9,24,25)


def generate(two_order=None,one_order=None,clear_count=43,split_lookup=False,compact_tail=False,tail_cycles=2,interleaved_commands=False,mac_x_io=False,literal_xor_blue=False):
    nodes=[];done={};ops=[];clock=0;outputs=[]
    def add(key,op,cost=1,deps=(),spi_after=None,latency=0):
        nodes.append((key,op,cost,set(deps),spi_after,latency))
    for n in range(clear_count):add(('clear',n),'st Z+,r11',2,[('clear',n-1)] if n else [])
    if split_lookup:add(('save_x_initial',0),'movw r12,r26')
    for byte in range(22):
        deps=[('source_out',byte-1)] if byte else []
        if byte>=6:deps.append(('copy',byte-6))
        add(('source_in',byte),f'in r{FIFO[byte%6]},SPDR',deps=deps,
            spi_after=('source_out',byte-1) if byte else None,latency=17 if byte else 65)
        if not compact_tail or byte<21:
            add(('source_out',byte),'out SPDR,r18' if byte<21 else 'nop',deps=[('source_in',byte)])
        if compact_tail and byte==21:
            deps=[('source_in',byte),('store',62)]
            if literal_xor_blue:
                add(('literal_rgb',0),f'eor r{FIFO[byte%6]},r11',deps=[('source_in',byte)])
                deps.append(('literal_rgb',0))
            add(('store',63),f'st X+,r{FIFO[byte%6]}',2,deps)
            continue
        if split_lookup:
            deps=[('source_in',byte),('load',byte*3-1) if byte else ('clear',clear_count-1)]
            if byte:deps.append(('x_code',byte-1))
            add(('copy',byte),f'mov r30,r{FIFO[byte%6]}',deps=deps)
            add(('page',byte),'ldi r31,1',deps=[('copy',byte)])
            add(('x_code',byte),'mov r26,r30',deps=[('copy',byte),('save_x',byte-1) if byte else ('save_x_initial',0)])
            add(('x_page',byte),'ldi r27,2',deps=[('x_code',byte)])
            for channel,register in enumerate((19,) if compact_tail and byte==21 else (19,21,22)):
                pixel=byte*3+channel
                deps=[('page',byte) if not channel else ('x_page',byte) if channel==1 else ('page_three',byte)]
                if byte:deps.append(('store',pixel-3))
                if byte>=16:deps.append(('meta_save',channel))
                add(('load',pixel),f'ld r{register},'+('X' if channel==1 else 'Z'),2,deps)
                if channel==0:add(('page_three',byte),'ldi r31,3',deps=[('load',pixel)])
                deps=[('load',pixel),('restore_x',byte)]+([('store',pixel-1)] if pixel else [])
                add(('store',pixel),f'st X+,r{register}',2,deps)
            add(('restore_x',byte),'movw r26,r12',deps=[('load',byte*3),('load',byte*3+1)])
            add(('save_x',byte),'movw r12,r26',deps=[('store',byte*3+2)])
        else:
            add(('copy',byte),f'mov r30,r{FIFO[byte%6]}',deps=[('source_in',byte),('load',byte*3-1) if byte else ('clear',clear_count-1)])
            add(('page',byte),'ldi r31,1',deps=[('copy',byte)])
            for channel,register in enumerate((19,) if compact_tail and byte==21 else (19,21,22)):
                pixel=byte*3+channel
                deps=[('page',byte) if not channel else ('page_inc',pixel)]
                if byte:deps.append(('store',pixel-3))
                if byte>=16:deps.append(('meta_save',channel))
                add(('load',pixel),f'ld r{register},Z',2,deps)
                add(('store',pixel),f'st X+,r{register}',2,[('load',pixel)]+([('store',pixel-1)] if pixel else []))
                if channel<(0 if compact_tail and byte==21 else 2):add(('page_inc',pixel+1),'inc r31',deps=[('load',pixel)])

    previous=('source_in',21) if compact_tail else ('source_out',21)
    for transaction in range(1 if interleaved_commands else 2):
        for i,op in enumerate(('in r23,PORTA','ori r23,16','out PORTA,r23','andi r23,239','out PORTA,r23','ldi r23,3','out SPDR,r23')):
            key=('command',transaction,'start',i);add(key,op,deps=[previous]);previous=key
        last_spi=previous
        key=('command',transaction,'bank_load');add(key,'ldi r23,1',deps=[previous]);previous=key
        key=('command',transaction,'bank');add(key,'out SPDR,r23',deps=[previous],spi_after=last_spi,latency=16);last_spi=previous=key
        if transaction:
            for i,op in enumerate(('mov r23,r15','subi r23,254')):
                key=('command',transaction,'high_calc',i);add(key,op,deps=[previous]);previous=key
        key=('command',transaction,'high');add(key,'out SPDR,r23' if transaction else 'out SPDR,r15',deps=[previous],spi_after=last_spi,latency=16);last_spi=previous=key
        for name,register in (('low',14),('dummy',18)):
            key=('command',transaction,name);add(key,f'out SPDR,r{register}',deps=[previous],spi_after=last_spi,latency=16);last_spi=previous=key
        count=6 if interleaved_commands else 3
        for b in range(count):
            number=transaction*3+b
            key=('meta_in',number);deps=[previous]
            if number>=2:deps.append(('store',47))
            add(key,'in r23,SPDR',deps=deps,spi_after=last_spi,latency=17);previous=key
            if b<count-1:
                key=('meta_out',number);add(key,'out SPDR,r18',deps=[previous]);last_spi=previous=key
            destination=('out GPIOR0,r23','out GPIOR1,r23','mov r19,r23','mov r21,r23','mov r22,r23',None)[number]
            if destination:
                key=('meta_capture',number);add(key,destination,deps=[previous]);previous=key
            if number>=2:
                register=(19,21,22,23)[number-2]
                if number==5 and mac_x_io:
                    add(('meta_save',3),'out GPIOR2,r23',1,[previous])
                else:
                    add(('meta_save',number-2),f'sts META+{number-2},r{register}',2,[previous])
        if not transaction and not interleaved_commands:
            # The port/opcode setup may reuse r23 once the opponent flag is saved.
            previous=('meta_capture',2)
    if compact_tail:
        add(('close_spi',0),'sbi PORTA,4',2,[('meta_in',5)])
    else:
        previous=('meta_save',3)
        for i,op in enumerate(('ldi r23,3','add r14,r23','adc r15,r3')):
            key=('advance',i);add(key,op,deps=[previous]);previous=key

    def emit(op,cost):
        nonlocal clock
        ops.append((clock,op,cost));clock+=cost
    def work(budget):
        while budget:
            ready=[]
            for key,op,cost,deps,after,latency in nodes:
                if key in done or cost>budget or not deps<=done.keys():continue
                if after is not None and clock<done[after]+latency:continue
                if key==('source_in',0) and clock<65:continue
                ready.append((key,op,cost))
            if not ready:emit('nop',1);budget-=1;continue
            def priority(n):
                role=n[0][0]
                if role in ('source_out','meta_out'):return (0,0,str(n[0]))
                order=two_order if n[2]==2 else one_order
                return (1 if n[2]==2 else 2,order.index(role) if order and role in order else 99,str(n[0]))
            key,op,cost=min(ready,key=priority)
            done[key]=clock;emit(op,cost);budget-=cost
    for stop,register in ((0,23),(16,25),(32,24),(48,18)):
        work(stop-clock);emit(f'out SPDR,r{register}',1)
    work(75-clock)
    for x in range(240):
        start=clock
        if x<8 or x>=232:pass
        elif 104<=x<216:emit('ld r20,Y',2);emit('st Y+,r11',2)
        else:emit('ld r20,Y+',2)
        work(5-(clock-start));emit('out VIDEO,r11' if x<8 or x>=232 else 'out VIDEO,r20',1);outputs.append(clock)
    if compact_tail:
        work(5);emit('out VIDEO,r3',1);work(tail_cycles)
    else:work(4)
    return ops,dict(complete=len(done)==len(nodes),nodes=len(nodes),scheduled=len(done),total_cycles=clock,
        source_bytes=sum(k[0]=='source_in' for k in done),metadata_bytes=sum(k[0]=='meta_in' for k in done),
        stored_pixels=sum(k[0]=='store' for k in done),video_output_cycles=outputs,
        missing=[str(k) for k,*_ in nodes if k not in done])


def resident_generate():
    return generate(clear_count=44,compact_tail=True,mac_x_io=True,literal_xor_blue=True)


if __name__=='__main__':
    import json
    ops,report=resident_generate();print(json.dumps(report,indent=2))
    assert report['complete'] and report['source_bytes']==22 and report['metadata_bytes']==6
    assert report['stored_pixels']==64 and report['total_cycles']==1523
