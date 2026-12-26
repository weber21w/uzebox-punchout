#include <stddef.h>
#include "PunchOutNativeForegroundVector.h"
_Static_assert(sizeof(PO_NativeForegroundIndex)==22,"FG62 state ABI");
_Static_assert(offsetof(PO_NativeForegroundIndex,rows)==12,"FG62 row-count ABI");
_Static_assert(offsetof(PO_NativeForegroundIndex,zero)==16,"FG62 zero ABI");
_Static_assert(offsetof(PO_NativeForegroundIndex,bits)==18,"FG62 bits ABI");
_Static_assert(offsetof(PO_NativeForegroundIndex,error)==21,"FG62 error ABI");
_Static_assert(sizeof(PO_NativeForegroundSelection)==3,"FG62 result ABI");
