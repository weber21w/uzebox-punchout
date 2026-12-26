/* Publication only. The frontend must admit preparation after raster retirement
 * and prove its full deadline before allowing any SPI/cache mutation. */
#include <avr/interrupt.h>
#include "PunchOutNativeDirectCommands.h"
#include "PunchOutNativeSourcePair.h"
extern volatile u8 po_native_source_front;

extern volatile u8 po_epoch,po_native_prepare_open;
extern volatile u16 po_command_front;
extern volatile u8 po_native_initial_trim,po_native_erase_gap;

u8 PO_NativeDirectCommands_Publish(PO_NativeDirectCommands *s){
    if(!s)return 0;
    PO_NativeSourcePair *pair=(PO_NativeSourcePair*)s->cache;
    if(!pair)return 0;
    u8 previous=SREG,ok=0;cli();
    if(s->phase==2 && !s->error && s->cache->phase==4 && !s->cache->error &&
       po_native_prepare_open && po_epoch==s->epoch && po_epoch==s->cache->epoch &&
       PO_NativeSourcePair_IsCurrent(pair) && pair->back<2 &&
       s->command==(pair->back?s->back:s->front)){
        po_command_front=s->command;
        po_native_initial_trim=s->initial_trim;
        po_native_erase_gap=s->wide?176-s->erase_start:0;
        po_native_source_front=pair->back;
        po_native_prepare_open=0;s->phase=3;ok=1;
    }
    SREG=previous;return ok;
}
