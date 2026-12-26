#include "NativeSoloMac.h"
#include <stddef.h>
#ifdef __AVR__
_Static_assert(sizeof(PO_NativeSoloMacRow)==5 && offsetof(PO_NativeSoloMacRow,pc)==0 &&
    offsetof(PO_NativeSoloMacRow,x)==2 && offsetof(PO_NativeSoloMacRow,width)==3 &&
    offsetof(PO_NativeSoloMacRow,dual)==4,"solo flash lookup ABI");
#endif

u16 PO_NativeSoloMac_Foreground(const PO_NativeRowSource *s,u8 *to,u16 capacity){
    u16 n=PO_NativeRow_Foreground(s,to,capacity);
    if(n)return n;
    if(capacity<2)return PO_NATIVE_ROW_BAD;
    to[0]=s->match;to[1]=s->scroll;return 2;
}

static u8 solo(PO_NativeRowStorage *s,const u8 *key,const u8 *fg,
    u16 length,PO_NativeRowSelection *to){
    if(!s || !key || !to || s->error || (length && !fg))return 0;
    u16 mac=key[0]|((u16)key[1]<<8);
    if(!mac || mac>s->classes || key[2] || key[3] || key[4]>7 ||
       key[5]<9 || key[5]>16 || key[6])return 0;
    PO_NativeSoloMacRow row;
    if(!PO_NativeSoloMac_Select(mac,key[4],&row))return 0;
    if(!length)return 0;
    {
        if((length!=2 && length<7) || length>307 || (length-2)%5 || fg[0]!=s->match)return 0;
        s16 left=(u8)(key[5]*8)+(s16)176-fg[1],right=left+row.width;
        if(left<-8 || right>216)return 0;
        for(u16 at=2;at<length;at+=5){
            if(fg[at]>31 || fg[at+2]>7 || (fg[at+3]&28) || fg[at+4]<=8 || fg[at+4]>=240)return 0;
            s16 x=(s16)fg[at+4]-16;
            /* Behind sprites still own pixels before later sprites, but
             * the exact source already carries that first-owner result.
             * A front sprite touching the Mac rectangle needs an explicit
             * composed plan; do not paint Mac through it.
             */
            if(!(fg[at+3]&32) && x<right && x+8>left)return 0;
        }
    }
    PO_NativeRowSelection selected={32768U|(mac<<3)|key[4],0,0,0,0,0};
    *to=selected;return 1;
}

u8 PO_NativeSoloMac_Find(PO_NativeRowStorage *s,const u8 *key,const u8 *fg,
    u16 length,PO_NativeRowSelection *to){
    if(length==2 && (!s || !fg || fg[0]!=s->match))return 0;
    if(solo(s,key,fg,length,to))return 1;
    u16 original_length=length==2?0:length;
    return PO_NativeRowExtended_Find(s,key,original_length?fg:0,original_length,to);
}

u8 PO_NativeSoloMac_Decode(PO_NativeRowStorage *s,u16 address,u8 bytes,
    u8 count,u8 index,PO_NativeRowProgram *to){
    if(!(address&32768U))return PO_NativeRowPredict_DecodeStorage(s,address,bytes,count,index,to);
    if(!s || s->error || !to || bytes || count || index)return 0;
    u16 glyph=(address&32767U)>>3;
    if(glyph>s->classes)return 0;
    PO_NativeSoloMacRow row;
    if(!PO_NativeSoloMac_Select(glyph,address&7,&row))return 0;
    PO_NativeRowProgram program={0};program.a=row.pc;program.ax=row.x+8;program.flags=PO_ROW_A;
    if(row.dual){
        program.a=PO_NativeSoloMac_BridgePC();program.b=row.pc;program.bx=program.ax;
        program.flags|=PO_ROW_B;
    }
    *to=program;return 1;
}

u8 PO_NativeSoloMac_Row(const PO_NativeRowProgram *program,const PO_NativeRowView *view,
    u32 fallback_id,u8 fallback_x,PO_NativeDirectRow *to){
    if(!program)return 0;
    if(!(program->flags&PO_ROW_SPI)){
        if(fallback_x<32)return 0;
        fallback_x-=16;
    }
    return PO_NativeDirectCommands_Row(program,view,fallback_id,fallback_x,to);
}
