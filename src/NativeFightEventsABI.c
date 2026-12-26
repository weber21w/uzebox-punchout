#include <stddef.h>
#include "NativeFightEvents.h"
_Static_assert(sizeof(PO_NativeFightEvents)==31 && offsetof(PO_NativeFightEvents,base)==0 &&
    offsetof(PO_NativeFightEvents,events)==13 && sizeof(PO_NativeFightEventsJob)==21,
    "immutable event context ABI");
