"""Integrate the resident decoder into the complete native fight raster.

Pure source transforms: callers choose an isolated output; this module never
rebuilds or overwrites either verified playable cartridge.
"""
import re
from generate_triplet_pixels import resident_generate

PALETTES=r'''
/* Three body RGB pages share the first page with the upper crowd. */
.macro CROWD_TOP_PALETTE
 ldi XL,lo8(po_storage+552)
 ldi XH,hi8(po_storage+552)
 lds ZL,po_triplet_mutable
 ldi ZH,1
 ldi r21,6
.Ltriplet_top_copy\@:
 .rept 6
  ld r20,X+
  st Z+,r20
 .endr
 nop
 nop
 dec r21
 brne .Ltriplet_top_copy\@
.endm
.macro CROWD_BODY_PALETTE
 lds ZL,po_triplet_mutable
 ldi ZH,1
 .irp high,0,1,2,3,4,5
  lds r20,po_storage+588+\high
  .rept 6
   st Z+,r20
  .endr
 .endr
.endm
'''


def clocks(source):
    """Count the small, deterministic hidden-line program before assembly."""
    source=re.sub(r'/\*.*?\*/','',source,flags=re.S)
    ops=[];labels={};r={};zero=False;pc=0;elapsed=0
    for line in source.splitlines():
        line=line.strip()
        if not line or line.startswith('.global'):continue
        if line.endswith(':'):labels[line[:-1]]=len(ops)
        else:ops.append(line)
    for _ in range(10000):
        if pc==len(ops):return elapsed
        line=ops[pc];pc+=1;op,*tail=line.split(None,1)
        args=tail[0].split(',') if tail else []
        if op=='WAIT':elapsed+=int(args[1]);continue
        if op in ('CROWD_TOP_PALETTE','CROWD_BODY_PALETTE'):
            elapsed+=179 if op=='CROWD_TOP_PALETTE' else 87;continue
        if op=='ldi' and re.fullmatch(r'\d+',args[1]):r[args[0]]=int(args[1])
        if op=='dec':r[args[0]]-=1;zero=r[args[0]]==0
        if op=='brne':
            elapsed+=1 if zero else 2
            if not zero:pc=labels[args[0]]
        else:elapsed+=dict(lds=2,sts=2,ld=2,st=2,ldd=2,std=2,adiw=2,sbiw=2,
            sbi=2,cbi=2,mul=2,call=4,rcall=3,rjmp=2,jmp=3,ret=4).get(op,1)
    raise AssertionError('hidden program did not terminate')


def read_commands(offset,destinations):
    """Fetch a command table row at r15:r14 plus a high-byte offset."""
    assert offset in (0,2)
    code=[' sbi _SFR_IO_ADDR(PORTA),4',' cbi _SFR_IO_ADDR(PORTA),4',
        ' ldi r20,3',' out _SFR_IO_ADDR(SPDR),r20',' WAIT r19,15',
        ' ldi r20,1',' out _SFR_IO_ADDR(SPDR),r20',' WAIT r19,15',
        ' mov r20,r15',f' subi r20,lo8(-{offset})',' out _SFR_IO_ADDR(SPDR),r20',
        ' WAIT r19,15',' out _SFR_IO_ADDR(SPDR),r14',' WAIT r19,15',
        ' out _SFR_IO_ADDR(SPDR),r18',' WAIT r19,16']
    for i,dest in enumerate(destinations):
        code+=[' in r20,_SFR_IO_ADDR(SPDR)',dest]
        if i<2:code+=[' out _SFR_IO_ADDR(SPDR),r18',' WAIT r19,16']
    return '\n'.join(code)+'\n'


def hidden_seed(restart):
    # Fetch the row-80 pipeline seed from the last opponent command. Normal
    # body rows start at 81; the Mac table independently keeps row 232 there.
    source=r'''
 call hsync_pulse
 CROWD_BODY_PALETTE
 movw r24,r14
 subi r24,lo8(-453)
 sbci r25,hi8(-453)
 sbi _SFR_IO_ADDR(PORTA),4
 cbi _SFR_IO_ADDR(PORTA),4
 ldi r20,3
 out _SFR_IO_ADDR(SPDR),r20
 WAIT r19,15
 ldi r20,1
 out _SFR_IO_ADDR(SPDR),r20
 WAIT r19,15
 out _SFR_IO_ADDR(SPDR),r25
 WAIT r19,15
 out _SFR_IO_ADDR(SPDR),r24
 WAIT r19,15
 out _SFR_IO_ADDR(SPDR),r18
 WAIT r19,16
 in r24,_SFR_IO_ADDR(SPDR)
 out _SFR_IO_ADDR(SPDR),r18
 WAIT r19,16
 in r25,_SFR_IO_ADDR(SPDR)
 out _SFR_IO_ADDR(SPDR),r18
 WAIT r19,16
 in r22,_SFR_IO_ADDR(SPDR)
 bst r22,7
 clr r23
 bld r23,0
 sbi _SFR_IO_ADDR(PORTA),4
 cbi _SFR_IO_ADDR(PORTA),4
 ldi r20,3
 out _SFR_IO_ADDR(SPDR),r20
 WAIT r19,15
 out _SFR_IO_ADDR(SPDR),r23
 andi r22,127
 subi r22,-16
 movw XL,r12
 add XL,r22
 adc XH,r3
 WAIT r19,10
 out _SFR_IO_ADDR(SPDR),r25
 WAIT r19,15
 out _SFR_IO_ADDR(SPDR),r24
 WAIT r19,15
 out _SFR_IO_ADDR(SPDR),r18
 WAIT r19,16
 ldi r17,21
.Ltriplet_bridge:
 in r20,_SFR_IO_ADDR(SPDR)
 out _SFR_IO_ADDR(SPDR),r18
 mov ZL,r20
 ldi ZH,1
 ld r21,Z
 st X+,r21
 inc ZH
 ld r21,Z
 st X+,r21
 inc ZH
 ld r21,Z
 st X+,r21
 dec r17
 brne .Ltriplet_bridge
 in r20,_SFR_IO_ADDR(SPDR)
 eor r20,r11
 st X+,r20
 CROWD_TOP_PALETTE
'''
    source+=read_commands(0,[' out _SFR_IO_ADDR(GPIOR0),r20',
        ' out _SFR_IO_ADDR(GPIOR1),r20',' sts po_triplet_meta,r20'])
    source+=read_commands(2,[' sts po_triplet_meta+1,r20',
        ' sts po_triplet_meta+2,r20',' out _SFR_IO_ADDR(GPIOR2),r20'])
    return source+restart


def video_source(native,*,seed_builder=hidden_seed,pixel_generator=resident_generate):
    assert native.count(' WAIT r19,55\n')==1
    source=PALETTES+native[native.index('/* Full NES'):]
    # The first visible pixels follow the hidden seed. Restore the upper
    # palette once after that seed, replacing the redundant initial copy
    # by the exact same blanking delay (native 178 + 55 clocks).
    source=source.replace(' CROWD_TOP_PALETTE\n WAIT r19,55\n',' WAIT r19,233\n',1)
    old=' ldi r20,lo8(po_commands)\n mov r14,r20\n ldi r20,hi8(po_commands)\n mov r15,r20'
    assert old in source
    source=source.replace(old,' lds r14,po_command_front\n lds r15,po_command_front+1')
    begin=source.index(' call hsync_pulse\n',source.index('/* One hidden'))
    end=source.index('/* Full-color crowd',begin)
    old=source[begin:end]
    restart=old[old.index(' /* Restart'):]
    restart=restart.replace(' WAIT r19,786\n','')
    seed=seed_builder(restart)
    padding=clocks(old)-clocks(seed)
    assert 0<=padding<=1275,(clocks(old),clocks(seed))
    seed+=f' WAIT r19,{padding}\n'
    assert clocks(seed)==clocks(old)
    source=source[:begin]+seed+source[end:]
    old=' ldi r20,3\n out _SFR_IO_ADDR(SPDR),r20\n WAIT r19,15\n lds r20,po_crowd_front+1'
    assert old in source
    source=source.replace(old,old.replace('ldi r20,3','ldi r20,1'))
    old=' #include "PlayableMode/packed_pixels.inc"\n clr r20\n out VIDEO_PORT,r20\n.global po_body_pixels_done\npo_body_pixels_done:\n sbi _SFR_IO_ADDR(PORTA),4'
    assert old in source
    source=source.replace(old,' #include "PlayableMode/packed_pixels.inc"')
    ops,report=pixel_generator();packed=[]
    assert report['complete'] and report['total_cycles']==1523
    for clock,op,cost in ops:
        if clock==1521:packed+=['.global po_body_pixels_done','po_body_pixels_done:']
        op=op.replace('SPDR','_SFR_IO_ADDR(SPDR)').replace('PORTA','_SFR_IO_ADDR(PORTA)')
        for i in range(3):op=op.replace('GPIOR'+str(i),f'_SFR_IO_ADDR(GPIOR{i})')
        packed.append(' '+op.replace('VIDEO','VIDEO_PORT').replace('META','po_triplet_meta'))
    assert '.global po_body_pixels_done' in packed
    return source,'\n'.join(packed)+'\n',dict(hidden_padding=padding,
        hidden_clocks_excluding_hsync_body=clocks(seed),body_cycles=1523,
        complete_isr_timing_verified=False)


def mixer_source(native,*,command_stride=3,dual_actors=False):
    old=' ldi ZL,2\n rjmp .\n call po_body_sound'
    assert native.count(old)==1
    assert command_stride in (3,9)
    source=native.replace(old,f' ldi r23,{command_stride}\n add r14,r23\n adc r15,r3\n call po_body_sound')
    begin=source.index(' movw ZL,r14',source.index('po_body_sound:'))
    end=source.index(' /* Keep the clear cursor',begin)
    source=source[:begin]+r'''
 in r24,_SFR_IO_ADDR(GPIOR0)
 in r25,_SFR_IO_ADDR(GPIOR1)
 lds r22,po_triplet_meta
 bst r22,7
 andi r22,127
 subi r22,-16
 mov r9,r22
 clr r23
 bld r23,0
 lds r6,po_triplet_meta+1
 lds r7,po_triplet_meta+2
 in r8,_SFR_IO_ADDR(GPIOR2)
 APU_WAIT_CYCLES 5
'''+source[end:]
    if dual_actors:
        old=' lds r6,po_triplet_meta+1\n lds r7,po_triplet_meta+2\n in r8,_SFR_IO_ADDR(GPIOR2)\n APU_WAIT_CYCLES 5'
        assert source.count(old)==1
        source=source.replace(old,' APU_WAIT_CYCLES 10')
    return source
