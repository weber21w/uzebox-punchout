/* Test-only independent C oracle for the changed-entry bitmap assembly. */
#include <uzebox.h>
static void mark(u8 *bits,u8 y,u8 x,u8 height){
    if(x<=8 || x>=240)return;
    for(u8 dy=0;dy<height;++dy){
        u16 line=(u16)y+1+dy;
        if(line>=80 && line<224){u8 at=line-80;bits[at>>3]|=1<<(at&7);}
    }
}
u8 PO_NativeForegroundDelta_MarkReference(const u8 *old,const u8 *current,u8 sprites,u8 height,u8 *bits){
    if(!old || !current || !bits || !sprites || sprites>61 || (height!=8 && height!=16))return 0;
    for(u8 i=0;i<sprites;++i,old+=4,current+=4){
        if(old[0]==current[0] && old[1]==current[1] && old[2]==current[2] && old[3]==current[3])continue;
        mark(bits,old[0],old[3],height);mark(bits,current[0],current[3],height);
    }
    return 1;
}
u8 PO_NativeForegroundDelta_BanksReference(const u8 *oam,u8 height,u8 changed,u8 *bits){
    if(!oam || !bits || (height!=8 && height!=16) || changed>3)return 0;
    for(u8 i=0;i<61;++i,oam+=4){
        u8 bank=height==16 && (oam[1]&1)?2:1;
        if(changed&bank)mark(bits,oam[0],oam[3],height);
    }
    return 1;
}
u8 PO_NativeForegroundDelta_CountReference(const u8 *bits){
    u8 result=0;
    for(u8 i=0;i<18;++i)for(u8 b=0;b<8;++b)result+=(bits[i]>>b)&1;
    return result;
}
