#include <stddef.h>
#include "PunchOutNativeForegroundIndex.h"
_Static_assert(sizeof(PO_NativeForegroundIndex)==22,"read state size");
_Static_assert(offsetof(PO_NativeForegroundIndex,address)==0,"read address");
_Static_assert(offsetof(PO_NativeForegroundIndex,size)==4,"read size");
_Static_assert(offsetof(PO_NativeForegroundIndex,source_epoch)==20,"read epoch");
_Static_assert(offsetof(PO_NativeForegroundIndex,error)==21,"read error");
