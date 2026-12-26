#include "PunchOutNativeRowLookup.h"

static u16 input_word(const u8 *p){return p[0]|((u16)p[1]<<8);}
static u8 byte(PO_NativeRowStorage *s,u16 at,u8 *to){return PO_NativeRowStorage_Read(s,at,to);}
static u8 word(PO_NativeRowStorage *s,u16 at,u16 *to){
    u8 a,b;
    if(!byte(s,at,&a) || !byte(s,at+1,&b))return 0;
    *to=a|((u16)b<<8);return 1;
}
static u8 format(PO_NativeRowStorage *s){s->error=PO_ROW_STORAGE_FORMAT;return 0;}
static u8 bits(u8 v){v-=((v>>1)&85);v=(v&51)+((v>>2)&51);return (v+(v>>4))&15;}

static u8 selected(PO_NativeRowStorage *s,u16 at,u8 size,u8 mask,u8 fine,PO_NativeRowSelection *to){
    if(!mask || !size || at>=s->logical_size || size>s->logical_size-at)return format(s);
    if(!(mask&(1<<fine)))return 0;
    PO_NativeRowSelection result={at,size,bits(mask),bits(mask&((1<<fine)-1)),mask,0};
    *to=result;return 1;
}

static u8 foreground_equal(PO_NativeRowStorage *s,u8 id,const u8 *fg,u16 length){
    u16 at;u8 n;
    if(!id || id>s->keys)return format(s);
    if(!word(s,s->dictionary+(u16)id*2,&at) || !byte(s,at,&n))return 0;
    if(n<6 || (n-1)%5 || at>=s->logical_size || (u16)n+1>s->logical_size-at)return format(s);
    if(n!=length-1)return 0;
    for(u8 i=0;i<n;++i){u8 value;if(!byte(s,at+1+i,&value))return 0;if(value!=fg[i+1])return 0;}
    return 1;
}

u8 PO_NativeRowLookup_Find(PO_NativeRowStorage *s,const u8 *key,const u8 *fg,u16 length,
                         PO_NativeRowSelection *to){
    if(!s || !key || !to || (length && !fg))return 0;
    u16 mac=input_word(key),ref=input_word(key+2);u8 fine=key[4],mo=key[5],ro=key[6];
    if(mac>s->classes || ref>s->classes || fine>7)return 0;
    if(length){
        if(length<7 || length>307 || (length-2)%5 || fg[0]!=s->match)return 0;
        for(u16 at=2;at<length;at+=5){if(fg[at]>31 || fg[at+2]>7 || (fg[at+3]&28) || fg[at+4]<=8 || fg[at+4]>=240)return 0;}
    }
    u16 width_at=2*(s->classes+1);u8 mw,rw;
    if(!byte(s,width_at+mac,&mw) || !byte(s,width_at+ref,&rw))return 0;
    if((mac && (!(mw&64) || mo<9 || mo>16)) || (!mac && mo) ||
       (ref && (!(rw&128) || !(ro<=7 || (ro>=16 && ro<=32)))) || (!ref && ro))return 0;
    s16 relative=mac && ref?(s16)ro-mo:0;
    u8 anchor=mac?mo:ro;
    s16 extent=mac?mw&63:0,other_extent=ref?relative+(rw&63):0;
    if(other_extent>extent)extent=other_extent;
    s16 right=((s16)28-anchor)*8;u8 clip=right<extent*8?(u8)right:255;
    u16 pointer,vector=0,exceptions=0;
    if(!word(s,(mac?mac:ref)*2,&pointer))return 0;
    if(pointer&32768){
        /* A direct root was compiled for an unclipped SOLO glyph only. */
        if((mac && ref) || clip!=255)return 0;
        vector=pointer&32767;
    }else if(pointer){
        u8 count,found=0;
        if(!byte(s,pointer++,&count))return 0;
        if(!count)return format(s);
        for(u8 index=0;index<count;++index){
            u8 first,flags,rel=0,edge=255,origin=255;u16 other,vp,ep=0;
            if(!byte(s,pointer++,&first))return 0;
            other=first;
            if(first==255){if(!word(s,pointer,&other))return 0;pointer+=2;}
            if(!byte(s,pointer++,&flags))return 0;
            if(flags&240 || other>s->classes || !!(flags&1)!=!!other)return format(s);
            if(flags&1){if(!byte(s,pointer++,&rel))return 0;}
            if(flags&2){if(!byte(s,pointer++,&edge))return 0;}
            if(flags&4){if(!byte(s,pointer++,&origin))return 0;}
            if(!word(s,pointer,&vp))return 0;pointer+=2;
            if(flags&8){if(!word(s,pointer,&ep))return 0;pointer+=2;}
            if(other==(mac?ref:0) && rel==(u8)relative && edge==clip && (origin==255 || origin==anchor)){
                if(found)return format(s);
                vector=vp;exceptions=ep;found=1;
            }
        }
    }
    if(exceptions && length){
        u8 count;
        if(!byte(s,exceptions++,&count))return 0;
        if(!count)return format(s);
        for(u8 index=0;index<count;++index){
            u8 id,origin,mask,size;
            if(!byte(s,exceptions++,&id) || !byte(s,exceptions++,&origin) ||
               !byte(s,exceptions++,&mask) || !byte(s,exceptions++,&size))return 0;
            if(!mask || !size || exceptions>=s->logical_size || size>s->logical_size-exceptions)return format(s);
            if(origin==anchor && (mask&(1<<fine))){
                if(foreground_equal(s,id,fg,length))return selected(s,exceptions,size,mask,fine,to);
                if(s->error)return 0;
            }
            exceptions+=size;
        }
    }
    if(!vector)return 0;
    if(vector==32767){
        PO_NativeRowSelection result={0,0,8,fine,255,PO_ROW_SELECTION_BLANK};*to=result;return 1;
    }
    u8 tag,valid,empty,size;
    if(!byte(s,vector++,&tag))return 0;
    size=tag&63;u8 mode=tag>>6;
    if(size==63){if(!byte(s,vector++,&size))return 0;}
    if(mode<2){valid=255;empty=mode?255:0;}
    else if(mode==2){valid=255;if(!byte(s,vector++,&empty))return 0;}
    else if(!byte(s,vector++,&valid) || !byte(s,vector++,&empty))return 0;
    if(!valid || (empty&~valid))return format(s);
    if(!(valid&(1<<fine)) || (length && (empty&(1<<fine))))return 0;
    return selected(s,vector,size,valid,fine,to);
}
