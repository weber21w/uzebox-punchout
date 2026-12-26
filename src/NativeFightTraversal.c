#include "NativeFightTraversal.h"

/* Deliberately absent from the public header: call only after the identical
 * pointers/scalars were checked by the first row of this immutable traversal.
 */
extern u8 PO_NativeFightRows_ContinueBuild(PO_NativeRowStorage*,
    const PO_NativeRowSource*,u8,u8,u16,u8,u8*,u16,PO_NativeDirectRow*);
extern volatile u8 po_epoch,po_native_prepare_open;

static u8 active(u8 epoch){
    __asm__ __volatile__("":::"memory");
    return po_native_prepare_open && po_epoch==epoch;
}

u8 PO_NativeFightRows_Visit(PO_NativeRowStorage *reader,
    const PO_NativeRowSource *source,u8 top,u8 tired,u8 *work,u16 capacity,
    PO_NativeFightVisitor visitor,void *context){
    if(!reader || !source || !visitor)return 0;
    u8 epoch=po_epoch;
    if(!active(epoch))return 0;
    PO_NativeRowSource row_source=*source;
    PO_NativeDirectRow row;
    for(u8 y=80;y<224;++y){
        row_source.y=y;row.id=0;row.x=88;
        if(!active(epoch) || !visitor(context,y,0,&row) || !active(epoch) ||
           row.id>65535UL)return 0;
        u8 ok;
        if(y==80)ok=PO_NativeFightRows_TraversalBuild(reader,&row_source,top,tired,
            row.id,row.x,work,capacity,&row);
        else ok=PO_NativeFightRows_ContinueBuild(reader,&row_source,top,tired,
            row.id,row.x,work,capacity,&row);
        if(!ok || !active(epoch) || !visitor(context,y,1,&row) || !active(epoch))return 0;
    }
    return 1;
}
