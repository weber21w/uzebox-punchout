#include "PunchOutNativeRowPredict.h"

typedef PO_NativeRowPredictCursor Cursor;

static u8 take(Cursor *c,u8 n){
    if(c->bad)return 0;
    u16 value=c->bits;
    if(n>c->left){
        if(c->at==c->end){c->bad=1;return 0;}
        u8 byte;
#if PO_NATIVE_ROW_STORAGE
        if(!c->reader || !PO_NativeRowStorage_Read(c->reader,c->at,&byte)){c->bad=1;return 0;}
#else
        byte=PO_NativeRowPredict_Read(c->at);
#endif
        ++c->at;
        value|=(u16)byte<<c->left;
        c->left+=8;
    }
    c->bits=value>>n;
    c->left-=n;
    return value&((1U<<n)-1);
}

static u16 wide(Cursor *c,u8 n){
    u16 value=take(c,8);
    return value|((u16)take(c,n-8)<<8);
}

static u32 address(Cursor *c){
    u32 value=wide(c,16);
    return value|((u32)take(c,1)<<16);
}

static u8 position(Cursor *c,u8 previous){
    u8 code=take(c,2);
    return code==3?take(c,8):(u8)(previous+code-1);
}

u8 PO_NativeRowPredict_Begin(PO_NativeRowPredictState *state,
                           u16 at,u8 bytes,u8 count){
    if(!state || !bytes || !count || count>8 || bytes>(u16)(65535U-at))return 0;
    PO_NativeRowPredictState initial={0};
    initial.cursor.at=at;initial.cursor.end=at+bytes;initial.remaining=count;
    *state=initial;
    return 1;
}

static u8 advance(PO_NativeRowPredictState *state,PO_NativeRowProgram *to){
    if(!state || state->failed || !state->remaining || state->remaining>8)return 0;
    Cursor *c=&state->cursor;
    PO_NativeRowProgram *value=&state->previous;
    /* Once decoding starts, a failure makes this iterator unusable until a
     * successful Begin. The destination remains untouched on every failure. */
    state->failed=1;
        u8 flags=0,draws=0;
        if(!take(c,1)){draws=1;}
        else if(!take(c,1)){flags=PO_ROW_SPI;}
        else if(take(c,1)){
            u8 mode=take(c,2);
            if(mode==3){flags=PO_ROW_SPI|PO_ROW_KO;draws=take(c,1)+1;}
            else if(mode==2){draws=2;}
            else {flags=PO_ROW_SPI;draws=mode+1;}
        }
        if(flags&PO_ROW_SPI){
            if(take(c,1))value->normal=address(c);
            else value->normal+=take(c,7);
            if(value->normal>=131072UL)return 0;
            value->sx=position(c,value->sx);
            if(take(c,1))flags|=PO_ROW_SCROLL;
            value->tired=take(c,1)?address(c):value->normal;
        }
        if(draws){
            if(take(c,1))value->a=wide(c,14);
            else value->a+=take(c,5);
            if(!value->a || value->a>=16384)return 0;
            value->ax=position(c,value->ax);
            flags|=PO_ROW_A;
            if(draws==2){
                if(take(c,1))value->b=wide(c,15);
                else value->b+=take(c,5);
                if(!value->b || value->b>=32768U)return 0;
                value->bx=position(c,value->bx);
                flags|=PO_ROW_B;
            }
        }
        value->flags=flags;
        if(c->bad)return 0;
    --state->remaining;
    if(!state->remaining && (c->at!=c->end || c->bits))return 0;
    if(to){
    PO_NativeRowProgram saved=*value;
    /* Clear inactive predictor history from the public selected-row result. */
    if(!(saved.flags&PO_ROW_SPI)){saved.normal=0;saved.tired=0;saved.sx=0;}
    if(!(saved.flags&PO_ROW_A)){saved.a=0;saved.ax=0;}
    if(!(saved.flags&PO_ROW_B)){saved.b=0;saved.bx=0;}
    *to=saved;
    }
    state->failed=0;
    return 1;
}

u8 PO_NativeRowPredict_Next(PO_NativeRowPredictState *state,PO_NativeRowProgram *to){
    return to?advance(state,to):0;
}

#if PO_NATIVE_ROW_STORAGE
u8 PO_NativeRowPredict_BeginStorage(PO_NativeRowPredictState *state,PO_NativeRowStorage *reader,
                                  u16 at,u8 bytes,u8 count){
    if(!reader || !PO_NativeRowPredict_Begin(state,at,bytes,count))return 0;
    state->cursor.reader=reader;return 1;
}
u8 PO_NativeRowPredict_DecodeStorage(PO_NativeRowStorage *reader,u16 at,u8 bytes,u8 count,u8 selected,
                                   PO_NativeRowProgram *to){
#else
u8 PO_NativeRowPredict_Decode(u16 at,u8 bytes,u8 count,u8 selected,PO_NativeRowProgram *to){
#endif
    PO_NativeRowPredictState state;
    PO_NativeRowProgram saved;
    if(!to || selected>=count)return 0;
#if PO_NATIVE_ROW_STORAGE
    if(!PO_NativeRowPredict_BeginStorage(&state,reader,at,bytes,count))return 0;
#else
    if(!PO_NativeRowPredict_Begin(&state,at,bytes,count))return 0;
#endif
    for(u8 row=0;row<count;++row){
        if(!advance(&state,row==selected?&saved:0))return 0;
    }
    *to=saved;
    return 1;
}
