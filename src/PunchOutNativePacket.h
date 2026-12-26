#ifndef PO_NATIVE_PACKET_H
#define PO_NATIVE_PACKET_H
#include <uzebox.h>

/* Main-thread source for exact22-byte legacy triplet records. The bounded
 * provider must return failure after an interrupted or incomplete span, and
 * must not modify caller state. No static SRAM or video ownership is supplied.
 */
typedef u8 (*PO_NativePacketRead)(void *context,u16 offset,u8 *to,u8 bytes);
typedef struct {
    void *context;
    PO_NativePacketRead read;
    u16 rows,pool,end;
} PO_NativePacket;

/* TR47 header and three-byte directory; literal spans may share storage.
 * A failed Init or Decode leaves its destination unchanged. Decoding is for
 * foreground composition/cache preparation, not the fixed-clock raster ISR.
 * Source/context/state/output must remain valid across video interrupts.
 */
u8 PO_NativePacket_Init(PO_NativePacket *to,void *context,
                      PO_NativePacketRead read,u16 bytes);
u8 PO_NativePacket_Decode(const PO_NativePacket *source,u16 row,u8 *to);
#endif
