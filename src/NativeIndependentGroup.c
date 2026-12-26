#include <string.h>
#include "NativeIndependentGroup.h"
static u16 input_word(const u8 *p){return p[0]|((u16)p[1]<<8);}
static u8 byte(PO_NativeRowStorage *s,u16 at,u8 *to){return PO_NativeRowStorage_Read(s,at,to);}
static u8 word(PO_NativeRowStorage *s,u16 at,u16 *to){
    u8 a,b;if(!byte(s,at,&a) || !byte(s,at+1,&b))return 0;*to=a|((u16)b<<8);return 1;
}
static u8 format(PO_NativeRowStorage *s){s->error=PO_ROW_STORAGE_FORMAT;return 0;}
static u8 bits(u8 v){v-=((v>>1)&85);v=(v&51)+((v>>2)&51);return (v+(v>>4))&15;}
static u8 foreground_equal(PO_NativeRowStorage *s,u8 id,const u8 *fg,u16 length){
    u16 at;u8 n;
    if(!id || id>s->keys)return format(s);
    if(!word(s,s->dictionary+(u16)id*2,&at) || !byte(s,at,&n))return 0;
    if(n<6 || (n-1)%5 || at>=s->logical_size || (u16)n+1>s->logical_size-at)return format(s);
    if(n!=length-1)return 0;
    for(u8 i=0;i<n;++i){u8 value;if(!byte(s,at+1+i,&value))return 0;if(value!=fg[i+1])return 0;}
    return 1;
}
/* Exact independently encoded record; inactive records never contribute
 * predictor state and are not parsed. Slot assignment is atomic. */
static u8 expand(PO_NativeRowStorage *s,const u8 *raw,u8 n,PO_NativeRowProgram *to){
    if(!n || n>12)return format(s);
    u8 flags=raw[0],i=1;
    if(flags&192 || ((flags&4) && !(flags&2)) || ((flags&8) && (flags&3)!=3) || ((flags&48) && !(flags&1)))return format(s);
    u8 needed=1+((flags&1)?3:0)+((flags&32)?2:0)+((flags&2)?3:0)+((flags&4)?3:0);
    if(n!=needed)return format(s);
    PO_NativeRowProgram value={0};value.flags=flags&31;
    if(flags&1){value.normal=input_word(raw+i);value.sx=raw[i+2];i+=3;
        if(flags&32){value.tired=input_word(raw+i);i+=2;}else value.tired=value.normal;
        if(value.normal>=32768 || value.tired>=32768)return format(s);
    }
    if(flags&2){value.a=input_word(raw+i);value.ax=raw[i+2];i+=3;if(!value.a || value.a>=16384)return format(s);}
    if(flags&4){value.b=input_word(raw+i);value.bx=raw[i+2];if(!value.b || value.b>=32768)return format(s);}
    *to=value;return 1;
}
static u8 payload(PO_NativeRowStorage *s,u16 at,u8 size,u8 mask,u8 wanted,PO_NativeRowProgram *to){
    if(!mask || !size || at>=s->logical_size || size>s->logical_size-at)return format(s);
    u8 count=bits(mask);
    /* Valid NR54 payloads need at most104 bytes. Retain scalar handling of
     * larger bounded payloads so unused malformed/padded records do not
     * change the original selected-record acceptance contract. */
    if(size>104){
        u8 index=0;
        for(u8 fine=0;fine<8;++fine)if(mask&(1<<fine)){
            if(wanted&(1<<fine))if(!PO_NativeIndependent_Decode(s,at,size,count,index,to+fine))return 0;
            ++index;
        }
        return 1;
    }
    u8 raw[104];
    if(size<=count || !PO_NativeIndependent_Read(s,at,raw,size))return size<=count?format(s):0;
    if(raw[0]!=count)return format(s);
    for(u8 i=0;i<count;++i)if(raw[i]<count || raw[i]>=size || (i && raw[i]<=raw[i-1]))return format(s);
    u8 index=0;
    for(u8 fine=0;fine<8;++fine)if(mask&(1<<fine)){
        if(wanted&(1<<fine)){
            u8 begin=raw[index],end=index+1<count?raw[index+1]:size;
            if(!expand(s,raw+begin,end-begin,to+fine))return 0;
        }
        ++index;
    }
    return 1;
}
static u8 resolve(PO_NativeRowStorage *s,const u8 *key,const u8 *fg,u16 length,PO_NativeRowProgram *to,u8 *accepted){
    u16 mac=input_word(key),ref=input_word(key+2);u8 mo=key[5],ro=key[6];
    /* Extended_Find's fine-independent admission is performed once. */
    if(ref>214 || mac>s->classes || ref>s->classes || key[4]>7)return 1;
    if(length){
        if(length<7 || length>307 || (length-2)%5 || fg[0]!=s->match)return 1;
        for(u16 at=2;at<length;at+=5)if(fg[at]>31 || fg[at+2]>7 || (fg[at+3]&28) || fg[at+4]<=8 || fg[at+4]>=240)return 1;
    }
    if(mac>214){
        if(ref || mo<9 || mo>16 || ro)return 1;
        if(length){
            u8 width;if(!byte(s,2*(s->classes+1)+mac,&width))return 0;
            if(!(width&64) || !(width&63))return 1;
            s16 left=(u8)(mo*8)+(s16)176-fg[1],right=left+(u16)(width&63)*8;
            for(u16 at=2;at<length;at+=5){s16 x=(s16)fg[at+4]-16;if(!(fg[at+3]&32) && x<right && x+8>left)return 1;}
        }
    }
    u16 width_at=2*(s->classes+1);u8 mw,rw;
    if(!byte(s,width_at+mac,&mw) || !byte(s,width_at+ref,&rw))return 0;
    if((mac && (!(mw&64) || mo<9 || mo>16)) || (!mac && mo) ||
       (ref && (!(rw&128) || !(ro<=7 || (ro>=16 && ro<=32)))) || (!ref && ro))return 1;
    s16 relative=mac && ref?(s16)ro-mo:0;
    u8 anchor=mac?mo:ro;
    s16 extent=mac?mw&63:0,other_extent=ref?relative+(rw&63):0;
    if(other_extent>extent)extent=other_extent;
    s16 right=((s16)28-anchor)*8;u8 clip=right<extent*8?(u8)right:255;
    u16 pointer,vector=0,exceptions=0;
    if(!word(s,(mac?mac:ref)*2,&pointer))return 0;
    if(pointer&32768){if((mac && ref) || clip!=255)return 1;vector=pointer&32767;}
    else if(pointer){
        u8 count,found=0;if(!byte(s,pointer++,&count))return 0;if(!count)return format(s);
        for(u8 index=0;index<count;++index){
            u8 first,flags,rel=0,edge=255,origin=255;u16 other,vp,ep=0;
            if(!byte(s,pointer++,&first))return 0;other=first;
            if(first==255){if(!word(s,pointer,&other))return 0;pointer+=2;}
            if(!byte(s,pointer++,&flags))return 0;
            if(flags&240 || other>s->classes || !!(flags&1)!=!!other)return format(s);
            if(flags&1){if(!byte(s,pointer++,&rel))return 0;}
            if(flags&2){if(!byte(s,pointer++,&edge))return 0;}
            if(flags&4){if(!byte(s,pointer++,&origin))return 0;}
            if(!word(s,pointer,&vp))return 0;pointer+=2;
            if(flags&8){if(!word(s,pointer,&ep))return 0;pointer+=2;}
            if(other==(mac?ref:0) && rel==(u8)relative && edge==clip && (origin==255 || origin==anchor)){
                if(found)return format(s);vector=vp;exceptions=ep;found=1;
            }
        }
    }
    u8 remaining=255;
    if(exceptions && length){
        u8 count;if(!byte(s,exceptions++,&count))return 0;if(!count)return format(s);
        for(u8 index=0;index<count && remaining;++index){
            u8 id,origin,mask,size;
            if(!byte(s,exceptions++,&id) || !byte(s,exceptions++,&origin) || !byte(s,exceptions++,&mask) || !byte(s,exceptions++,&size))return 0;
            if(!mask || !size || exceptions>=s->logical_size || size>s->logical_size-exceptions)return format(s);
            if(origin==anchor && (mask&remaining)){
                u8 equal=foreground_equal(s,id,fg,length);if(s->error)return 0;
                if(equal){
                    u8 wanted=mask&remaining;if(!payload(s,exceptions,size,mask,wanted,to))return 0;
                    *accepted|=wanted;remaining&=~mask;
                }
            }
            exceptions+=size;
        }
    }
    if(!remaining || !vector)return 1;
    if(vector==32767){
        for(u8 fine=0;fine<8;++fine)if(remaining&(1<<fine))memset(to+fine,0,sizeof(*to));
        *accepted|=remaining;return 1;
    }
    u8 tag,valid,empty,size;
    if(!byte(s,vector++,&tag))return 0;size=tag&63;u8 mode=tag>>6;
    if(size==63){if(!byte(s,vector++,&size))return 0;}
    if(mode<2){valid=255;empty=mode?255:0;}
    else if(mode==2){valid=255;if(!byte(s,vector++,&empty))return 0;}
    else if(!byte(s,vector++,&valid) || !byte(s,vector++,&empty))return 0;
    if(!valid || (empty&~valid))return format(s);
    u8 wanted=remaining&valid;if(length)wanted&=~empty;
    if(!wanted)return 1;
    if(!payload(s,vector,size,valid,wanted,to))return 0;
    *accepted|=wanted;return 1;
}
u8 PO_NativeIndependent_Group(PO_NativeRowStorage *s,const u8 *key,const u8 *fg,u16 length,PO_NativeRowProgram *to,u8 *valid){
    if(!s || !s->cache || !key || !to || !valid || (length && !fg))return 0;
    if(s->error && s->error!=PO_ROW_STORAGE_INTERRUPTED)return 0;
    u8 epoch=PO_NativeRowStorage_Epoch(),mask=0;s->error=0;
    u8 ok=resolve(s,key,fg,length,to,&mask);
    if(epoch!=PO_NativeRowStorage_Epoch()){s->cache_valid=0;s->error=PO_ROW_STORAGE_INTERRUPTED;return 0;}
    if(!ok || s->error)return 0;
    *valid=mask;return 1;
}
