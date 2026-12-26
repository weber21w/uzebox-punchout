#include <stddef.h>
#include "NativeFightStream.h"
_Static_assert(sizeof(PO_NativeFightStream)==13 && sizeof(PO_NativeFightStreamJob)==21 &&
    offsetof(PO_NativeFightStream,commands)==0 && offsetof(PO_NativeFightStream,foreground)==2 &&
    offsetof(PO_NativeFightStream,epoch)==6 && offsetof(PO_NativeFightStream,error)==7 &&
    offsetof(PO_NativeFightStream,phase)==8 && offsetof(PO_NativeFightStream,rows)==9 &&
    offsetof(PO_NativeFightStream,capacity)==10 && offsetof(PO_NativeFightStream,log)==11,
    "assembly streaming callback ABI");
