/* Include with the native SPI descriptor implementation. Compile only the
 * original record C file with Describe renamed to DescribeReference; other
 * consumers retain the public name and select assembly. */
#include <stddef.h>
#include "PunchOutNativeDirectRecords.h"
_Static_assert(sizeof(PO_NativeDirectRecords)==16 &&
    offsetof(PO_NativeDirectRecords,segment_address)==0 &&
    offsetof(PO_NativeDirectRecords,segment_begin)==4 &&
    offsetof(PO_NativeDirectRecords,segment_end)==6 &&
    offsetof(PO_NativeDirectRecords,size)==8 &&
    offsetof(PO_NativeDirectRecords,rows)==10 &&
    offsetof(PO_NativeDirectRecords,segments)==12 &&
    offsetof(PO_NativeDirectRecords,source_epoch)==14 &&
    offsetof(PO_NativeDirectRecords,error)==15,"assembly record state ABI");
_Static_assert(sizeof(PO_NativeDirectSpan)==6 &&
    offsetof(PO_NativeDirectSpan,prefix)==4 && offsetof(PO_NativeDirectSpan,length)==5,
    "assembly record span ABI");
