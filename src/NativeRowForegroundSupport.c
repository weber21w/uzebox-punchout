/* Portable bounded oracle/fallback plus the unchanged seven-byte row key.
 * Select with NativeRowForeground.s instead of PunchOutNativeRow.c.
 */
#define PO_NativeRow_Foreground PO_NativeRow_ForegroundBounded
#include "PunchOutNativeRow.c"
#include <stddef.h>
_Static_assert(sizeof(PO_NativeRowSource)==8,"row foreground source ABI");
_Static_assert(offsetof(PO_NativeRowSource,scroll)==7,"row foreground viewport ABI");
