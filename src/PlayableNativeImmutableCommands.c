#include <avr/interrupt.h>
#include "NativeImmutableCommands.h"
extern volatile u8 po_epoch,po_native_prepare_open,po_native_source_front;
extern volatile u16 po_command_front;
extern volatile u8 po_native_initial_trim,po_native_erase_gap;
u8 PO_NativeImmutableCommands_Publish(PO_NativeImmutableCommands *s){
    if(!s || !s->sources)return 0;
    u8 previous=SREG,ok=0;cli();
    if(s->phase==2 && !s->error && s->sources->ready==1 && po_native_prepare_open && po_epoch==s->epoch &&
       s->owner<2 && s->owner==po_native_source_front && s->buffer==(s->owner^1) &&
       s->command==(s->buffer?s->back:s->front) && s->front==s->sources->command[0] && s->back==s->sources->command[1]){
        po_command_front=s->command;po_native_initial_trim=21;
        po_native_erase_gap=s->wide?176-s->erase_start:0;
        po_native_source_front=s->buffer;po_native_prepare_open=0;s->phase=3;ok=1;
    }
    SREG=previous;return ok;
}
