#ifndef PO_NATIVE_ROW_STORAGE_H
#define PO_NATIVE_ROW_STORAGE_H
#include <uzebox.h>

#define PO_ROW_STORAGE_CACHE_BYTES 16
#define PO_ROW_STORAGE_FORMAT 1
#define PO_ROW_STORAGE_IO 2
#define PO_ROW_STORAGE_INTERRUPTED 3

/*28 bytes on AVR, plus the caller's16-byte cache. State and destinations
 * must survive video IRQs. The cache may be IRQ scratch only when every IRQ
 * that can change it also changes PO_NativeRowStorage_Epoch(). No static SRAM
 * is allocated here. A new match/image requires a fresh successful Init. */
typedef struct {
    u8 *cache;
    u32 segment_address;
    u16 segment_begin,segment_end;
    u16 physical_size,logical_size,classes,dictionary,blank,cache_base;
    u8 segments,match,keys,cache_epoch,cache_valid,error;
} PO_NativeRowStorage;

/* Provider reads one bank-contained physical SPI span. Reads can be aborted by
 * video; the reader checks the epoch before trusting their bytes. */
u8 PO_NativeRowStorage_ReadPhysical(u32 address,u8 *to,u8 bytes);
u8 PO_NativeRowStorage_Epoch(void);

/* Validate PN45/NR45,704-byte cache ABI and all physical segments. The same
 * predictive operand bytes are stored without an LZ block layer. Failure
 * leaves *state unchanged. This is match setup work. */
u8 PO_NativeRowStorage_Init(PO_NativeRowStorage *state,u8 *cache);

/* Return one logical metadata byte, atomically to *to. Malformed data/IO is
 * sticky until Init; interruption is retryable. Three attempts bound each
 * operation. No byte is returned from a stale or incompletely decoded cache. */
u8 PO_NativeRowStorage_Read(PO_NativeRowStorage *state,u16 address,u8 *to);
#endif
