#include <stddef.h>
#include "PunchOutNativeForeground.h"

_Static_assert(sizeof(PO_NativeRowSource)==8,"Native foreground source ABI");
_Static_assert(offsetof(PO_NativeRowSource,oam)==0,"OAM pointer ABI");
_Static_assert(offsetof(PO_NativeRowSource,y)==2,"OAM Y ABI");
_Static_assert(offsetof(PO_NativeRowSource,height)==3,"OAM height ABI");
_Static_assert(offsetof(PO_NativeRowSource,low_fe)==4,"OAM low bank ABI");
_Static_assert(offsetof(PO_NativeRowSource,high_fe)==5,"OAM high bank ABI");
_Static_assert(offsetof(PO_NativeRowSource,match)==6,"OAM match ABI");
_Static_assert(PO_NATIVE_FOREGROUND_MAX_BYTES==249,"Native foreground output ABI");
