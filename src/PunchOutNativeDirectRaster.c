#include "PunchOutNativeDirectRaster.h"

static u8 range(u32 at,u8 n){
    return at<131072UL && at+n<=131072UL && (u32)(u16)at+n<=65536UL;
}
u8 PO_NativeDirectRaster_Plan(const PO_NativeDirectSpan *s,u8 x,
    u8 erase_start,u8 wide,PO_NativeDirectRasterPlan *to){
    if(!s || !to || x<16 || x>143 || wide>1 ||
       (wide?erase_start>64:erase_start>48) ||
       s->prefix>22 || s->length>22-s->prefix ||
       (!s->length && (s->prefix!=22 || s->address)) ||
       (s->length && !range(s->address,s->length)))return 0;
    PO_NativeDirectRasterPlan value={s->address,PO_DIRECT_RASTER_EXPAND,21};
    if(!s->length)value.kind=PO_DIRECT_RASTER_ZERO;
    else if(!s->prefix && s->length==22)value.kind=PO_DIRECT_RASTER_RAW;
    else if(s->prefix+s->length<=19 && s->address>=s->prefix){
        u8 begin=erase_start+(wide?4:20),end=erase_start+(wide?32:48);
        u32 at=s->address-s->prefix;
        if(x<=begin && (u16)x+64>=end && range(at,19)){
            value.address=at;value.kind=PO_DIRECT_RASTER_MASKED;
            value.code=(u16)s->prefix*(45-s->prefix)/2+s->length-1;
        }
    }
    *to=value;return 1;
}
