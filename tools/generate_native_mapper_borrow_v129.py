"""Derive full and checked seed/mask mapper entries from frozen fused ASM."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def mapper(text):
    def change(old, new):
        nonlocal text
        assert text.count(old) == 1, (old, text.count(old))
        text = text.replace(old, new)

    # The wrapper saves the original caller's r12. The core retains its old
    #18-byte frame and returns to the matching wrapper on every exit.
    change('PO_NativeFieldBatch_Begin:\n', '''PO_NativeFieldBatch_Begin:
 push r12
 clr r12
 rcall .Lborrow_core
 pop r12
 ret
.global PO_NativeFieldBorrow_Begin
.hidden PO_NativeFieldBorrow_Begin
PO_NativeFieldBorrow_Begin:
 push r12
 clr r12
 inc r12
 rcall .Lborrow_core
 pop r12
 ret
.Lborrow_core:
''')
    change('.Lbatch_arguments_ok:\n', '''.Lbatch_arguments_ok:
 tst r12
 breq .Lborrow_arguments_ready
 /* Private seed138..167, dirty168..197, ready198,epoch199,owner200,
  * height201,OAM202..203,top204,bottom205. Arm only after validated Probe. */
 movw r30,r24
 subi r30,lo8(-198)
 sbci r31,hi8(-198)
 ld r19,Z
 cpi r19,215
 brne .Lbatch_bad_early
 ldd r19,Z+1
 lds r26,po_epoch
 cp r19,r26
 brne .Lbatch_bad_early
 ldd r19,Z+2
 lds r26,po_native_source_front
 cp r19,r26
 brne .Lbatch_bad_early
 ldd r19,Z+3
 cp r19,r18
 brne .Lbatch_bad_early
 ldd r19,Z+4
 cp r19,r20
 brne .Lbatch_bad_early
 ldd r19,Z+5
 cp r19,r21
 brne .Lbatch_bad_early
 ldd r19,Z+6
 cp r19,r16
 brne .Lbatch_bad_early
 ldd r19,Z+7
 cp r19,r14
 brne .Lbatch_bad_early
 ldd r19,Z+9
 cpi r19,2
 brsh .Lbatch_bad_early
 st Z,r1
.Lborrow_arguments_ready:
''')
    old = ''' subi r30,lo8(-348)
 sbci r31,hi8(-348)
 st Z,r1
 std Z+10,r1
 adiw r30,20
 ldi r18,60
1:
 st Z+,r1
 dec r18
 brne 1b'''
    new = ''' subi r30,lo8(-348)
 sbci r31,hi8(-348)
 st Z,r1
 std Z+10,r1
 tst r12
 brne .Lborrow_seed_ready
 movw r30,r2
 subi r30,lo8(-138)
 sbci r31,hi8(-138)
 ldi r18,30
1:
 st Z+,r1
 dec r18
 brne 1b
 ldi r19,255
 ldi r18,30
1:
 st Z+,r19
 dec r18
 brne 1b
.Lborrow_seed_ready:
 movw r30,r2
 subi r30,lo8(-368)
 sbci r31,hi8(-368)
 ldi r18,30
1:
 st Z+,r1
 dec r18
 brne 1b
 movw r26,r2
 subi r26,lo8(-138)
 sbci r27,hi8(-138)
 ldi r18,30
1:
 ld r19,X+
 st Z+,r19
 dec r18
 brne 1b'''
    change(old, new)
    old = ' mov r14,r18\n lsr r14\n lsr r14\n lsr r14\n andi r18,7\n'
    change(old, ''' mov r14,r18
 lsr r14
 lsr r14
 lsr r14
 sbrs r0,0
 rjmp .Lborrow_sprite_possible
 /* A conservative byte test can skip the entire unchanged sprite before
  * flip/trigger masks and three-lane count arithmetic. End-band guard
  * bytes are owned metadata; nonzero values only cause extra work. */
 movw r30,r2
 subi r30,lo8(-168)
 sbci r31,hi8(-168)
 add r30,r14
 adc r31,r1
 ld r21,Z+
 ld r22,Z+
 or r21,r22
 ld r22,Z
 or r21,r22
 brne .Lborrow_sprite_possible
 rjmp .Lbits_next_sprite
.Lborrow_sprite_possible:
 andi r18,7
''')
    old = ' movw r30,r2\n subi r30,lo8(-90)\n'
    assert text.count(old) == 1
    change(old, ''' sbrs r0,0
 rjmp .Lborrow_span_full
 /* Mask before saturating counts: unchanged lanes retain the seed. */
 movw r30,r2
 subi r30,lo8(-168)
 sbci r31,hi8(-168)
 add r30,r14
 adc r31,r1
 ld r19,Z
 and r18,r19
 brne 4f
 rjmp .Lbits_next_span
4:
.Lborrow_span_full:
''' + old)
    old = '.Lbits_dummy:\n ld r21,X+\n com r21\n'
    change(old, ''' movw r22,r2
 subi r22,lo8(-168)
 sbci r23,hi8(-168)
.Lbits_dummy:
 ld r21,X+
 com r21
 movw r24,r30
 movw r30,r22
 ld r18,Z+
 movw r22,r30
 movw r30,r24
 and r21,r18
''')
    old = ' ld r15,Z\n com r15\n tst r15\n'
    change(old, ''' ld r15,Z
 com r15
 movw r30,r2
 subi r30,lo8(-168)
 sbci r31,hi8(-168)
 add r30,r14
 adc r31,r1
 ld r18,Z
 and r15,r18
 tst r15
''')
    change('.Lbatch_background:\n', '''.Lbatch_background:
 /* A current pure-background seed already supplies every unoverridden
  * bit. Candidate lanes contain all possible FD clears and background0. */
 movw r30,r2
 subi r30,lo8(-206)
 sbci r31,hi8(-206)
 ld r18,Z
 tst r18
 breq .Lborrow_background_needed
 ldd r18,Z+1
 cpi r18,1
 brne .Lborrow_background_needed
 rjmp .Lbatch_publish
.Lborrow_background_needed:
''')
    change('.Lfield_publish:\n', '''.Lfield_publish:
 /* Owner is part of seed admission and must still match at publication. */
 movw r30,r2
 subi r30,lo8(-200)
 sbci r31,hi8(-200)
 ld r18,Z
 /* Public full Begin has no borrowed seed/owner precondition. */
 movw r26,r2
 subi r26,lo8(-206)
 sbci r27,hi8(-206)
 ld r19,X
 tst r19
 breq 5f
 lds r19,po_native_source_front
 cp r18,r19
 brne .Lbatch_failure
5:
''')
    # Persist the entry kind only in dead private scratch, never static SRAM.
    change(' movw r2,r24\n', ' movw r2,r24\n mov r0,r12\n movw r30,r2\n subi r30,lo8(-206)\n sbci r31,hi8(-206)\n st Z,r12\n')
    return text


def background(text):
    """Prepare current pure background plus FD-critical lanes, without reuse."""
    first = text.index(' mov r18,r6\n cpi r18,8\n')
    last = text.index('.Lbatch_background:\n', first)
    text = text[:first] + ' rjmp .Lbatch_background\n' + text[last:]
    first = text.index('.Lbatch_publish:\n')
    last = text.index('.Lbatch_failure:\n', first)
    text = text[:first] + '''.Lbatch_publish:
 /* Pure current BG is the initial seed; only BG0 or possible FD-clear
  * lanes need any sprite evaluation. FE/default1 lanes are already exact. */
 movw r26,r2
 subi r26,lo8(-398)
 sbci r27,hi8(-398)
 movw r30,r2
 subi r30,lo8(-138)
 sbci r31,hi8(-138)
 movw r28,r2
 subi r28,lo8(-168)
 sbci r29,hi8(-168)
 ldi r18,30
1:
 ld r19,X+
 st Z+,r19
 com r19
 st Y+,r19
 dec r18
 brne 1b
 mov r18,r6
 cpi r18,16
 brne .Lbgprep_finish
 movw r26,r4
 ldi r18,64
 mov r12,r18
.Lbgprep_sprite:
 ld r24,X+
 ld r18,X+
 ld r19,X+
 adiw r26,1
 cpi r18,253
 brne .Lbgprep_next
 cpi r24,240
 brsh .Lbgprep_next
 sbrc r19,7
 rjmp .Lbgprep_mark
 subi r24,-8
.Lbgprep_mark:
 rcall .Lbgprep_span8
.Lbgprep_next:
 dec r12
 brne .Lbgprep_sprite
.Lbgprep_finish:
.global PO_NativeBackgroundPrepare_ReadyCheck
PO_NativeBackgroundPrepare_ReadyCheck:
 lds r18,po_epoch
 cp r18,r9
 brne .Lbatch_failure
 lds r18,po_native_prepare_open
 tst r18
 breq .Lbatch_failure
 lds r18,po_error
 tst r18
 brne .Lbatch_failure
 movw r30,r2
 subi r30,lo8(-198)
 sbci r31,hi8(-198)
 ldd r18,Z+2
 lds r19,po_native_source_front
 cp r18,r19
 brne .Lbatch_failure
 std Z+1,r9
 std Z+3,r6
 std Z+4,r4
 std Z+5,r5
 std Z+6,r7
 std Z+7,r8
 ldi r18,1
 std Z+9,r18
 ldi r18,215
 st Z,r18
 ldi r24,1
 rjmp .Lbatch_return
.Lbgprep_span8:
 cpi r24,240
 brsh .Lbgprep_span_return
 mov r18,r24
 andi r18,7
 ldi r30,lo8(.Lbgprep_prefix)
 ldi r31,hi8(.Lbgprep_prefix)
 add r30,r18
 adc r31,r1
 lpm r19,Z
 mov r20,r19
 com r19
 lsr r24
 lsr r24
 lsr r24
 movw r30,r2
 subi r30,lo8(-168)
 sbci r31,hi8(-168)
 add r30,r24
 adc r31,r1
 ld r21,Z
 or r21,r19
 st Z+,r21
 cpi r24,29
 breq .Lbgprep_span_return
 ld r21,Z
 or r21,r20
 st Z,r21
.Lbgprep_span_return:
 ret
''' + text[last:]
    end = text.index('.size PO_NativeFieldBatch_Begin,.-PO_NativeFieldBatch_Begin')
    end = text.index('\n', end) + 1
    data = text[text.index('.section .progmem'):]
    text = text[:end] + data
    text = text.replace('PO_NativeFieldBatch_Begin', 'PO_NativeBackgroundPrepare')
    text = text.replace('po_native_field_batch_bits', 'po_native_background_prepare_bits')
    old = ' movw r2,r24\n'
    assert text.count(old) == 1
    text = text.replace(old, old + ''' movw r30,r2
 subi r30,lo8(-198)
 sbci r31,hi8(-198)
 st Z,r1
 lds r19,po_native_source_front
 std Z+2,r19
''')
    return text + '''.section .progmem.data.NativeBackgroundPrefix,"a",@progbits
.Lbgprep_prefix:
 .byte 0,1,3,7,15,31,63,127
'''
