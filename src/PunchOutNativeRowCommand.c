#include "PunchOutNativeRowCommand.h"

static void drawing(u8 *to,u16 address,u8 x){to[0]=address;to[1]=address>>8;to[2]=x;}
static s16 position(const PO_NativeRowView *view,u8 relative){
    return (u8)(view->origin*8+relative)+(s16)176-view->scroll;
}
static u8 record(u32 address){
    return address<131072UL && (u16)address<=65514;
}

u8 PO_NativeRowCommand_Build(const PO_NativeRowProgram *row,
    const PO_NativeRowView *view,const u8 *fallback,PO_NativeRowCommand *to){
    if(!row || !view || !to || !view->blank || view->blank>=32768U ||
       view->origin>32 || view->tired>1 || (row->flags&224) ||
       ((row->flags&PO_ROW_B) && !(row->flags&PO_ROW_A)) ||
       ((row->flags&PO_ROW_KO) && (row->flags&(PO_ROW_SPI|PO_ROW_A))!=(PO_ROW_SPI|PO_ROW_A)) ||
       ((row->flags&PO_ROW_SCROLL) && !(row->flags&PO_ROW_SPI)))return 0;
    PO_NativeRowCommand result;
    if(row->flags&PO_ROW_SPI){
        u32 address=view->tired?row->tired:row->normal;
        s16 x=(u8)(view->origin*8+row->sx);
        if(row->flags&PO_ROW_SCROLL)x+=(s16)176-view->scroll;
        if(!record(address) || x<24 || x>151)return 0;
        result.op[0]=address;result.op[1]=address>>8;
        result.op[2]=(x-24)|((address>>9)&128);
    }else{
        if(!fallback || !record(fallback[0]|((u32)fallback[1]<<8)|((u32)(fallback[2]&128)<<9)))return 0;
        for(u8 i=0;i<3;++i)result.op[i]=fallback[i];
    }
    drawing(result.a,view->blank,88);drawing(result.b,view->blank,88);
    if(row->flags&PO_ROW_A){
        s16 x=position(view,row->ax);
        if(!row->a || row->a>=16384 || x<0 || x>255)return 0;
        drawing(result.a,row->a,x);
    }
    if(row->flags&PO_ROW_B){
        s16 x=position(view,row->bx);
        if(!row->b || row->b>=32768U || x<0 || x>255)return 0;
        drawing(result.b,row->b,x);
    }
    *to=result;return 1;
}

u8 PO_NativeRowCommand_Record(const PO_NativeRowCommand *current,
    const PO_NativeRowCommand *previous,PO_NativeRowCommand *to){
    if(!current || !previous || !to)return 0;
    /* Capture every source byte first, including when to aliases either row.
     * Explicit scalar copies avoid an AVR stack buffer and two small loops. */
    u8 o0=current->op[0],o1=current->op[1],o2=current->op[2];
    u8 a0=previous->a[0],a1=previous->a[1],a2=previous->a[2];
    u8 b0=previous->b[0],b1=previous->b[1],b2=previous->b[2];
    to->op[0]=o0;to->op[1]=o1;to->op[2]=o2;
    to->a[0]=a0;to->a[1]=a1;to->a[2]=a2;
    to->b[0]=b0;to->b[1]=b1;to->b[2]=b2;
    return 1;
}
