#pragma once
#include "NativeReusedFight.h"

/* Private v126 arena ABI. This replaces the144x3 foreground table ONLY in
 * the selected streaming producer, not in the public foreground API.
 * key0..306,vector307..330,length331,job333,start335,end336,epoch337,
 * owner338,ready339,vector_valid340,source341..348. Allocation stays432B.
 * work18..19 carries this arena pointer ONLY after glyph classification;
 * the row body installs it then, since glyph load owns0..33 beforehand.
 * work34..282 is compact scratch,
 * then work34..340 is the usual priority-aware composition key.
 */
#define PO_STREAM_FG_ABI 214
typedef struct {
    u8 key[307];
    PO_NativeForegroundSelection vector[8];
    u16 length;
    const PO_NativeImmutableFightJob *job;
    u8 start,end,epoch,owner,ready,vector_valid;
    PO_NativeRowSource source;
} PO_NativeStreamingForeground;

u8 PO_NativeStreamingForeground_Init(const PO_NativeImmutableFightJob*);
u8 PO_NativeStreamingForeground_Row(PO_NativeImmutableStream*,u8,PO_NativeDirectRow*);
u16 PO_NativeStreamingForeground_Normalize(const u8*,u16,u8*);
u16 PO_NativeStreamingForeground_FullKey(const PO_NativeRowSource*,u8*,u16,u8*);
