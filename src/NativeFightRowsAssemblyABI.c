#include <stddef.h>
#include "NativeFightRowsAssembly.h"
#include "PunchOutNativeGlyph.h"
#include "PunchOutNativeRowLookup.h"
_Static_assert(sizeof(PO_NativeRowSource)==8 && offsetof(PO_NativeRowSource,scroll)==7,
    "assembly row source ABI");
_Static_assert(sizeof(PO_NativeRowStorage)==28 && offsetof(PO_NativeRowStorage,match)==23 &&
    offsetof(PO_NativeRowStorage,blank)==18 && offsetof(PO_NativeRowStorage,error)==27,
    "assembly row storage ABI");
_Static_assert(sizeof(PO_NativeGlyph)==9 && offsetof(PO_NativeGlyph,bank)==5 &&
    offsetof(PO_NativeGlyph,actor)==7 && offsetof(PO_NativeGlyph,first)==8,
    "assembly glyph ABI");
_Static_assert(sizeof(PO_NativeRowProgram)==16 && offsetof(PO_NativeRowProgram,flags)==15 &&
    sizeof(PO_NativeRowView)==5 && offsetof(PO_NativeRowView,tired)==4 &&
    sizeof(PO_NativeRowSelection)==7 && offsetof(PO_NativeRowSelection,flags)==6,
    "assembly program/view/selection ABI");
_Static_assert(sizeof(PO_NativeDirectRow)==11 && offsetof(PO_NativeDirectRow,a)==4 &&
    offsetof(PO_NativeDirectRow,b)==6 && offsetof(PO_NativeDirectRow,x)==8 &&
    offsetof(PO_NativeDirectRow,ax)==9 && offsetof(PO_NativeDirectRow,bx)==10,
    "assembly direct output ABI");
