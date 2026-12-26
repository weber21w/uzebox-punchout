#include "NativeReferee.h"
#include <stddef.h>
#define REF_PROGRAM 32
#ifdef __AVR__
_Static_assert(sizeof(PO_NativeRefereeRow)==5 && offsetof(PO_NativeRefereeRow,x)==2 &&
    offsetof(PO_NativeRefereeRow,span)==3 && offsetof(PO_NativeRefereeRow,spi)==4,"referee flash ABI");
#endif

static u8 referee(PO_NativeRowStorage *s,const u8 *key,const u8 *fg,u16 length,
    PO_NativeRowSelection *to){
    if(!s || !key || !fg || !to || s->error || s->match>13 || key[0] || key[1] || key[5] ||
       key[4]>7 || (key[6]>7 && (key[6]<16 || key[6]>32)) ||
       (length!=2 && length<7) || length>307 || (length-2)%5 || fg[0]!=s->match)return 0;
    u16 glyph=key[2]|((u16)key[3]<<8);
    if(glyph>s->classes)return 0;
    PO_NativeRefereeRow row;
    if(!PO_NativeReferee_Select(glyph,key[4],s->match,&row))return 0;
    s16 left=(s16)key[6]*8+row.x+8+(s16)176-fg[1],right=left+row.span;
    if(left<0 || left>224)return 0;
    u8 clip=0;
    if(row.spi){
        /* Replacing the SPI source would lose even a disjoint/behind sprite.
         * Only an explicit empty foreground permits a source replacement.
         */
        if(length!=2 || left<16 || left>143)return 0;
    }else{
        if(right>224){clip=225-left;right=224;}
        for(u16 at=2;at<length;at+=5){
            if(fg[at]>31 || fg[at+2]>7 || (fg[at+3]&28) || fg[at+4]<=8 || fg[at+4]>=240)return 0;
            s16 x=(s16)fg[at+4]-8;
            /* Actual sprites occupy buffer X-8. Behind-background sprites
             * may be painted through, after their original ownership has
             * already been resolved by FG64. Front overlaps need composition.
             */
            if(!(fg[at+3]&32) && right>left && x<right && x+8>left)return 0;
        }
    }
    PO_NativeRowSelection selected={0xC000U|(glyph<<3)|key[4],clip,0,0,0,0};
    *to=selected;return 1;
}

u8 PO_NativeReferee_Find(PO_NativeRowStorage *s,const u8 *key,const u8 *fg,
    u16 length,PO_NativeRowSelection *to){
    if(referee(s,key,fg,length,to))return 1;
    return PO_NativeSoloMac_Find(s,key,fg,length,to);
}

u8 PO_NativeReferee_Decode(PO_NativeRowStorage *s,u16 address,u8 bytes,
    u8 count,u8 index,PO_NativeRowProgram *to){
    if((address&0xC000U)!=0xC000U)return PO_NativeSoloMac_Decode(s,address,bytes,count,index,to);
    if(!s || s->error || !to || bytes>65 || count || index)return 0;
    u16 glyph=(address&0x3FFFU)>>3;
    if(glyph>s->classes)return 0;
    PO_NativeRefereeRow row;
    if(!PO_NativeReferee_Select(glyph,address&7,s->match,&row))return 0;
    u8 skipped=0;
    if(bytes){
        if(row.spi)return 0;
        skipped=PO_NativeReferee_Clip(&row,bytes-1);
        if(skipped>35)return 0;
    }
    PO_NativeRowProgram program={0};program.flags=REF_PROGRAM;
    if(row.spi){program.normal=program.tired=row.value;program.sx=row.x;program.flags|=PO_ROW_SPI;}
    else{program.b=row.value;program.ax=row.x;program.bx=row.span;program.sx=skipped;}
    *to=program;return 1;
}

u8 PO_NativeReferee_Row(const PO_NativeRowProgram *program,const PO_NativeRowView *view,
    u32 fallback_id,u8 fallback_x,PO_NativeDirectRow *to){
    if(!program)return 0;
    if(!(program->flags&REF_PROGRAM))return PO_NativeSoloMac_Row(program,view,fallback_id,fallback_x,to);
    if(!view || !to || !view->blank || view->blank>=16384 || view->origin>32 || view->tired>1 ||
       (program->flags&~(REF_PROGRAM|PO_ROW_SPI)))return 0;
    PO_NativeDirectRow row={fallback_id,view->blank,view->blank,88,88,88};
    if(program->flags&PO_ROW_SPI){
        s16 left=(s16)view->origin*8+(s8)program->sx+8+(s16)176-view->scroll;
        if(left<16 || left>143 || program->normal>=32768 || program->tired!=program->normal)return 0;
        row.id=program->normal;row.x=left;
    }else{
        s16 left=(s16)view->origin*8+(s8)program->ax+8+(s16)176-view->scroll;
        if(left<0 || left+program->bx>224 || program->bx>64 || program->b<16384 || program->b>=32768 || fallback_x<32 || program->sx>35)return 0;
        row.x=fallback_x-16;row.a=PO_NativeReferee_BridgePC(program->sx);row.b=program->b;
        row.ax=left;row.bx=program->sx<3?left:2*(program->sx-3);
    }
    if(row.id>=32768 || row.x<16 || row.x>143)return 0;
    *to=row;return 1;
}
