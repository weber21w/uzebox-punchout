#pragma once
#include "NativeImmutableReuse.h"
/* Selected delta protocol owns this entire38-byte object. The original
 * 34-byte prefix and every ASM offset remain unchanged. A Run transaction
 * owns immutable cfg/OAM/shadow until commit, as in NativeReusedFight.h. */
typedef struct {
    PO_NativeImmutableReuse core;
    u16 shadow_sum;
    u8 changed,verified;
} PO_NativeDeltaReuse;
#ifdef __AVR__
#include <stddef.h>
_Static_assert(sizeof(PO_NativeDeltaReuse)==38 && offsetof(PO_NativeDeltaReuse,shadow_sum)==34 && offsetof(PO_NativeDeltaReuse,changed)==36 && offsetof(PO_NativeDeltaReuse,verified)==37,"delta protocol tail ABI");
#endif
