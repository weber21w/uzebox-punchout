/* Portable test oracle; not a production link dependency. */
#include "NativeRowMemo.h"
static void span(u8 *mask,u16 first,u16 end){
    if(first<80)first=80;if(end>224)end=224;
    while(first<end){u8 i=first++-80;mask[i>>3]|=1U<<(i&7);}
}
u8 PO_NativeRowMemo_ConfigChanged(const u8 *old,const u8 *current){
    for(u8 i=0;i<9;++i)if(i!=4 && i!=5 && old[i]!=current[i])return 1;return 0;
}
void PO_NativeRowMemo_MarkOAM(const u8 *old,const u8 *current,u8 height,u8 *mask){
    if(height!=8 && height!=16){for(u8 i=0;i<18;++i)mask[i]=255;return;}
    for(u8 i=0;i<64;++i){const u8 *a=old+(u16)i*4,*b=current+(u16)i*4;
        if(a[0]!=b[0] || a[1]!=b[1] || a[2]!=b[2] || a[3]!=b[3]){
            span(mask,(u16)a[0]+1,(u16)a[0]+1+height);span(mask,(u16)b[0]+1,(u16)b[0]+1+height);
        }
    }
}
void PO_NativeRowMemo_MarkShadow(const u8 *old,const u8 *current,u8 *mask){
    for(u8 i=0;i<211;++i){if(old[i]==current[i])continue;u8 band;
        if(i<80)band=11+i/5;
        else if(i<85 || (i>=197 && i<200))band=27;
        else if(i<95)continue;
        else if(i<197)band=17+(i-95)/17;
        else if(i<203){span(mask,136,160);continue;}
        else band=24;
        span(mask,(u16)band*8,(u16)(band+1)*8);
    }
}
static u8 viewport(u8 y,u8 top,u8 bottom,u8 line){
    u16 split=(u16)y+2;
    return line<split?top:line==split?((top&248)|(bottom&7)):bottom;
}
void PO_NativeRowMemo_MarkView(u8 oy,u8 ot,u8 ob,u8 ny,u8 nt,u8 nb,u8 *mask){
    for(u8 y=80;y<224;++y)if(viewport(oy,ot,ob,y)!=viewport(ny,nt,nb,y))span(mask,y,y+1);
}
void PO_NativeRowMemo_MarkLatch(const u8 *old,const u8 *current,u8 *mask){
    for(u8 i=0;i<18;++i)mask[i]|=old[i]^current[i];
}
