"""Fuse exact foreground events into the mapper's existing OAM group scan."""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]


def mapper(text):
    old = ' movw r30,r2\n ldi r18,120\n1:\n st Z+,r1\n dec r18\n brne 1b'
    assert text.count(old) == 1
    text = text.replace(old, ''' /* Counts0..119 plus exact event bitmap120..137. */
 movw r30,r2
 ldi r18,138
1:
 st Z+,r1
 dec r18
 brne 1b
 movw r30,r2
 subi r30,lo8(-120)
 sbci r31,hi8(-120)
 ldi r18,1
 st Z,r18''')
    old = ' cpi r16,223\n brsh .Lfield_group_next\n'
    assert text.count(old) == 1
    text = text.replace(old, old + ' rcall .Lfused_events_sprite\n')
    old = '.Lfield_publish:\n'
    assert text.count(old) == 1
    text = text.replace(old, ''' rjmp .Lfield_publish
/* Same top/top+8/end events as the original foreground pass. All three
 * points have the same fineY bit; only their byte index changes. r16/r17
 * and the saved mapper registers stay intact. No first-eight limit here. */
.Lfused_events_sprite:
 mov r19,r16
 inc r19
 mov r18,r19
 andi r18,7
 ldi r30,lo8(po_native_field_batch_bits)
 ldi r31,hi8(po_native_field_batch_bits)
 add r30,r18
 adc r31,r1
 lpm r21,Z
 mov r20,r19
 lsr r20
 lsr r20
 lsr r20
 subi r20,10
 ldi r22,2
 mov r18,r6
 cpi r18,16
 brne 1f
 inc r22
1:
 movw r26,r2
 subi r26,lo8(-120)
 sbci r27,hi8(-120)
.Lfused_events_point:
 cpi r20,18
 brsh .Lfused_events_next
 movw r30,r26
 add r30,r20
 adc r31,r1
 ld r18,Z
 or r18,r21
 st Z,r18
.Lfused_events_next:
 inc r20
 dec r22
 brne .Lfused_events_point
 ret
.Lfield_publish:
''')
    assert text.count(' ori r18,192') == 2
    return text.replace(' ori r18,192', ' ori r18,224')


def generate(out, sources, bind):
    def write(name, text):
        path = out / name
        path.write_text(text)
        bind(path)
        return path

    inc = write('NativeFieldFusedEvents.inc', mapper(bind(ROOT / 'src/NativeFieldBitplanes.inc').decode()))
    wrapped = write('NativeFieldFusedEvents.s', '#include "NativeFieldFusedEvents.inc"\n')
    replacements = {'NativeFieldBitplanes.s': wrapped}
    # Every consumer is versioned with the new0xE0 mapper/event cache ABI.
    for source in sources:
        if source.name in ('NativeFieldForeground.s', 'NativeFieldForegroundAdmission.s', 'NativeGroupForegroundMemo.s'):
            text = bind(source).decode()
            text, count = re.subn(r'(?m)^ ori (r\d+),192$', r' ori \1,224', text)
            assert count == 1, source
            replacements[source.name] = write('Fused' + source.name, text)
        elif source.name == 'NativeForegroundRowsPatch.s':
            text = bind(source).decode()
            old = ' call PO_NativeForeground_Events'
            assert text.count(old) == 1
            replacements[source.name] = write('NativeForegroundPatchPrepared.s', text.replace(old, ' call PO_NativeFieldEvents_Copy'))
        elif source.name == 'NativeForegroundRowsSRAM.c':
            replacements[source.name] = write('NativeForegroundRowsPrepared.c', '#define PO_NativeForeground_Events PO_NativeFieldEvents_Copy\n' + bind(source).decode())
        elif source.name == 'NativeReusedFullFight.c':
            text = bind(source).decode()
            old = '''    if(!PO_NativeForegroundSRAM_Fill(j->index,j->source,j->work,j->capacity,j->foreground,commands->sources) ||
       !j->foreground->valid || j->foreground->epoch!=epoch || !active(epoch,owner)){s->error=2;goto done;}
    for(u8 i=0;i<18;++i)s->events[i]=j->work[i];
    if(!PO_NativeFieldBatch_Begin(j->work,j->capacity,j->source->oam,j->source->height,j->top,j->source->scroll) ||
       !active(epoch,owner)){s->error=4;goto done;}'''
            new = '''    j->foreground->valid=0;
    if(!PO_NativeFieldBatch_Begin(j->work,j->capacity,j->source->oam,j->source->height,j->top,j->source->scroll) ||
       !active(epoch,owner)){s->error=4;goto done;}
    if(!PO_NativeForegroundSRAM_Fill(j->index,j->source,j->work,j->capacity,j->foreground,commands->sources) ||
       !j->foreground->valid || j->foreground->epoch!=epoch || !active(epoch,owner)){s->error=2;goto done;}
    for(u8 i=0;i<18;++i)s->events[i]=j->work[i];'''
            assert text.count(old) == 1
            replacements[source.name] = write('NativeFusedEventsFullFight.c', text.replace(old, new))
    bind(Path(__file__))
    bind(ROOT / 'src/NativeFieldEventsCopy.s')
    return [replacements.get(source.name, source) for source in sources] + [ROOT / 'src/NativeFieldEventsCopy.s']
