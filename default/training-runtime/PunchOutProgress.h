#pragma once
#include <uzebox.h>

#define PO_PROGRESS_MATCH_COUNT 14
#define PO_PROGRESS_EEPROM_ID 0x504F
#define PO_PROGRESS_VERIFY_ERROR 0x80
#define PO_PROGRESS_INVALID_MATCH 0x81

typedef struct {
    u8 highest;       /* Available this session, even if saving failed. */
    u8 persisted;
    u8 slot;          /* 0/1 valid journal copy, or 255 for a fresh save. */
    u8 error;
} PO_Progress;

void PO_Progress_Load(PO_Progress *progress);
u8 PO_Progress_CanStart(const PO_Progress *progress, u8 match);
/* Call only when actual game progression reaches a regular bout, never for
 * gallery views or debug opponent selection. A repeated call retries a
 * failed save, but writes nothing when progress is already persisted. */
u8 PO_Progress_Reach(PO_Progress *progress, u8 match);
