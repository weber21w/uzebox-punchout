#include <stddef.h>
#include "NativeFightPlan.h"
_Static_assert(sizeof(PO_NativeFightPlan)==13 &&
    offsetof(PO_NativeFightPlan,commands)==0 && offsetof(PO_NativeFightPlan,foreground)==2 &&
    offsetof(PO_NativeFightPlan,command)==4 && offsetof(PO_NativeFightPlan,epoch)==6 &&
    offsetof(PO_NativeFightPlan,error)==7 && offsetof(PO_NativeFightPlan,phase)==8 &&
    offsetof(PO_NativeFightPlan,rows)==9 && offsetof(PO_NativeFightPlan,used)==10 &&
    offsetof(PO_NativeFightPlan,limit)==11,"assembly plan callback state");
_Static_assert(sizeof(PO_NativeDirectCommands)==50 &&
    offsetof(PO_NativeDirectCommands,cache)==0 && offsetof(PO_NativeDirectCommands,batch)==2 &&
    offsetof(PO_NativeDirectCommands,capacity)==46 && offsetof(PO_NativeSourceCache,records)==0 &&
    offsetof(PO_NativeDirectRecords,rows)==10,"assembly plan callback commands");
_Static_assert(sizeof(PO_NativeDirectRow)==11 && offsetof(PO_NativeDirectRow,id)==0 &&
    offsetof(PO_NativeDirectRow,a)==4 && offsetof(PO_NativeDirectRow,b)==6 &&
    offsetof(PO_NativeDirectRow,x)==8 && offsetof(PO_NativeDirectRow,ax)==9 &&
    offsetof(PO_NativeDirectRow,bx)==10 && sizeof(PO_NativeForegroundRows)==6 &&
    offsetof(PO_NativeForegroundRows,address)==0,"assembly plan callback row/foreground");
