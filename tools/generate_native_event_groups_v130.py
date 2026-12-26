"""Generate group masks and boundary events together, preserving the full ABI."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def mapper(text):
    start = text.index('.Lbatch_publish:\n')
    end = text.index('.Lfield_publish:\n', start)
    assert text.count('.Lfused_events_sprite:\n') == 1
    return text[:start] + '''.Lbatch_publish:
 /* Same all240 finalized latches. Counts are dead. All61 visible port
  * sprites contribute groups and boundary events without a second helper
  * setup. For fine0 the final event byte has no covered group lane. */
 movw r30,r2
 subi r30,lo8(-370)
 sbci r31,hi8(-370)
 ldi r18,18
1:
 st Z+,r1
 dec r18
 brne 1b
 movw r10,r4
 ldi r18,12
 add r10,r18
 adc r11,r1
 ldi r18,3
 mov r12,r18
 ldi r18,1
 mov r13,r18
.Lfg_sprite:
 movw r30,r10
 ld r16,Z
 ldd r17,Z+3
 adiw r30,4
 movw r10,r30
 cpi r17,9
 brlo .Lfg_reject
 cpi r17,240
 brsh .Lfg_reject
 cpi r16,223
 brlo .Lfg_accepted
.Lfg_reject:
 rjmp .Lfg_next
.Lfg_accepted:
 inc r16
 mov r18,r16
 lsr r18
 lsr r18
 lsr r18
 subi r18,10
 mov r14,r18
 mov r18,r16
 andi r18,7
 ldi r30,lo8(po_native_field_batch_bits)
 ldi r31,hi8(po_native_field_batch_bits)
 add r30,r18
 adc r31,r1
 lpm r15,Z
 ldi r16,2
 mov r18,r6
 cpi r18,16
 brne 1f
 inc r16
1:
 mov r17,r16
 mov r18,r15
 cpi r18,1
 brne 1f
 dec r17
1:
 clr r0
 sbrc r14,7
 com r0
 movw r26,r2
 subi r26,lo8(-120)
 sbci r27,hi8(-120)
 add r26,r14
 adc r27,r0
 movw r30,r2
 subi r30,lo8(-370)
 sbci r31,hi8(-370)
 add r30,r14
 adc r31,r0
 mov r18,r14
 cpi r18,16
 brsh .Lfg_clipped
 /* Interior bytes need no clipping or loop branches. */
 ld r18,X
 or r18,r15
 st X+,r18
 ld r18,Z
 or r18,r13
 st Z+,r18
 ld r18,X
 or r18,r15
 st X+,r18
 cpi r17,1
 breq 2f
 ld r18,Z
 or r18,r13
 st Z+,r18
2:
 cpi r16,3
 brne .Lfg_next_near
 ld r18,X
 or r18,r15
 st X,r18
 cpi r17,3
 brne .Lfg_next_near
 ld r18,Z
 or r18,r13
 st Z,r18
.Lfg_next_near:
 rjmp .Lfg_next
.Lfg_clipped:
 mov r18,r14
 cpi r18,18
 brsh 2f
 ld r18,X
 or r18,r15
 st X,r18
 tst r17
 breq 2f
 ld r18,Z
 or r18,r13
 st Z,r18
2:
 adiw r26,1
 adiw r30,1
 inc r14
 tst r17
 breq 3f
 dec r17
3:
 dec r16
 brne .Lfg_clipped
.Lfg_next:
 inc r12
 mov r18,r12
 cpi r18,64
 breq .Lfield_publish
 andi r18,7
 brne 1f
 lsl r13
1:
 rjmp .Lfg_sprite
''' + text[end:]


def generate(out, sources, bind):
    original = out / 'NativeFieldFusedEvents.inc'
    inc = out / 'NativeEventGroups.inc'
    inc.write_text(mapper(bind(original).decode()))
    bind(inc)
    wrapped = out / 'NativeEventGroups.s'
    wrapped.write_text('#include "NativeEventGroups.inc"\n')
    bind(wrapped)
    selected = [source for source in sources if source.name == 'NativeFieldFusedEvents.s']
    assert len(selected) == 1
    bind(Path(__file__))
    return [wrapped if source == selected[0] else source for source in sources]
