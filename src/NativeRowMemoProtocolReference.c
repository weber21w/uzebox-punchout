/* Executable portable transaction specification, not the final ASM backend. */
#include <string.h>
#include "NativeRowMemoProtocol.h"
#include "PunchOutNativeTileStorage.h"
extern u8 PO_NativeSourceCache_IsOpen(void);
extern u8 PO_NativeSourceCache_Epoch(void);
extern u8 PO_NativeSourceCache_Read(u32,u8*,u8);
extern u8 PO_NativeSourceCache_Write(u32,const u8*,u8);
static u16 word(const u8 *p){return p[0]|((u16)p[1]<<8);}
static u32 triple(const u8 *p){return word(p)|((u32)p[2]<<16);}
static u8 fail(PO_NativeRowMemoState *s,u8 error){s->error=error;s->phase=0;return 0;}
static u8 active(PO_NativeRowMemoState *s){return PO_NativeSourceCache_IsOpen() && PO_NativeSourceCache_Epoch()==s->epoch;}
static u8 io(PO_NativeRowMemoState *s,u32 address,u8 *data,u8 bytes,u8 write){
    if(!bytes || address>=131072UL || address+bytes>131072UL || (u32)(u16)address+bytes>65536UL)return fail(s,PO_ROW_MEMO_FORMAT);
    if(!active(s))return fail(s,PO_ROW_MEMO_WINDOW);
    u8 ok=write?PO_NativeSourceCache_Write(address,data,bytes):PO_NativeSourceCache_Read(address,data,bytes);
    if(!active(s))return fail(s,PO_ROW_MEMO_WINDOW);
    return ok?1:fail(s,PO_ROW_MEMO_IO);
}
static u16 sum(const u8 *p,u16 n){u16 result=0;while(n--)result+=*p++;return result;}
static u16 crc16(const u8 *p,u8 n){
    u16 crc=65535;
    while(n--){crc^=(u16)*p++<<8;for(u8 i=0;i<8;++i)crc=crc&32768?(crc<<1)^0x1021:crc<<1;}
    return crc;
}
static u8 checksum(const u8 *row,u8 y){u8 value=y^0xa7;for(u8 i=0;i<11;++i)value^=row[i];return value;}
static u8 valid_row(PO_NativeRowMemoState *s,const u8 *row){
    return word(row)<s->rows && word(row+4) && word(row+4)<16384 && word(row+6) && word(row+6)<32768 && row[8]>=16 && row[8]<144;
}
u8 PO_NativeRowMemoReference_Init(PO_NativeRowMemoState *to,u8 match,u16 generation,u16 rows){
    if(!to || match>13 || !rows || rows>=32768)return 0;
    PO_NativeRowMemoState s={0};s.match=match;s.generation=generation;s.rows=rows;s.epoch=PO_NativeSourceCache_Epoch();u8 raw[24];
    if(!io(&s,PO_ROW_MEMO_DIRECTORY,raw,24,0))return 0;
    if(memcmp(raw,"RM01",4) || raw[4]!=match || raw[5]!=144 || raw[6]!=12 || raw[7] || word(raw+11)!=2240 || word(raw+13)!=512 || raw[15]!=1 || word(raw+19)!=(2240U^65535U) || word(raw+21)!=crc16(raw,21) || raw[23])return 0;
    for(u8 i=0;i<3;++i)if((u8)(raw[8+i]^raw[16+i])!=255)return 0;
    s.base=triple(raw+8);
    if(s.base>=131072UL || s.base+2240>131072UL || (u32)(u16)s.base+2240>65536UL || (s.base<PO_ROW_MEMO_DIRECTORY+24 && PO_ROW_MEMO_DIRECTORY<s.base+2240))return 0;
    u8 reset[5]={'R','M','0','1',0};if(!io(&s,s.base,reset,5,1))return 0;
    *to=s;return 1;
}
u8 PO_NativeRowMemoReference_Begin(PO_NativeRowMemoState *s,const u8 *cfg,const u8 *oam,u8 *work){
    if(!s || !cfg || !oam || !work)return 0;
    u8 previous_error=s->error;s->error=0;s->phase=0;s->ready=0;s->next=0;s->epoch=PO_NativeSourceCache_Epoch();
    if(cfg[0]!=s->match || word(cfg+7)!=s->generation || (cfg[1]!=8 && cfg[1]!=16) || cfg[2]>=32 || cfg[3]>=4 || cfg[6]>1)return fail(s,PO_ROW_MEMO_FORMAT);
    u8 header[16];if(!io(s,s->base,header,16,0))return 0;
    if(memcmp(header,"RM01",4) || header[4]>1)return fail(s,PO_ROW_MEMO_FORMAT);
    s->ready=header[4] && !previous_error && !PO_NativeRowMemo_ConfigChanged(header+5,cfg);
    memset(s->mask,s->ready?0:255,18);
    u8 invalid=0;if(!io(s,s->base+4,&invalid,1,1))return 0;
    u16 old_sum=sum(header+5,9),new_sum=sum(cfg,9);
    if(s->ready){
        if(!io(s,s->base+16,work,128,0) || !io(s,s->base+144,work+128,128,0))return 0;
        old_sum+=sum(work,256);
        PO_NativeRowMemo_MarkOAM(work,oam,cfg[1],s->mask);
        PO_NativeRowMemo_MarkView(work[0],header[9],header[10],oam[0],cfg[4],cfg[5],s->mask);
    }
    new_sum+=sum(oam,256);
    if(!io(s,s->base+16,(u8*)oam,128,1) || !io(s,s->base+144,(u8*)oam+128,128,1))return 0;
    if(s->ready){if(!io(s,s->base+272,work,211,0))return 0;old_sum+=sum(work,211);}
    if(!io(s,PO_NATIVE_TILE_SHADOW,work+211,211,0))return 0;
    if(s->ready){
        if(old_sum!=word(header+14))return fail(s,PO_ROW_MEMO_FORMAT);
        PO_NativeRowMemo_MarkShadow(work,work+211,s->mask);
    }
    new_sum+=sum(work+211,211);
    if(!io(s,s->base+272,work+211,211,1) || !io(s,s->base+5,(u8*)cfg,9,1))return 0;
    u8 raw_sum[2]={new_sum,new_sum>>8};if(!io(s,s->base+14,raw_sum,2,1))return 0;
    s->phase=1;return 1;
}
static u8 row_phase(PO_NativeRowMemoState *s,u8 y,u8 high){
    if(s->phase!=1 || s->next>=144 || y!=80+s->next)return fail(s,PO_ROW_MEMO_PHASE);
    if(high>1)return fail(s,PO_ROW_MEMO_FORMAT);
    return active(s)?1:fail(s,PO_ROW_MEMO_WINDOW);
}
u8 PO_NativeRowMemoReference_Load(PO_NativeRowMemoState *s,u8 y,u8 high,u8 viewport,u8 *to){
    if(!s || !to)return 0;if(!row_phase(s,y,high))return 0;
    if(!s->ready || (s->mask[s->next>>3]&(1U<<(s->next&7))))return PO_ROW_MEMO_MISS;
    u8 raw[12];if(!io(s,s->base+512+(u16)s->next*12,raw,12,0))return 0;
    if(raw[11]!=checksum(raw,y) || raw[2]>1 || !valid_row(s,raw))return fail(s,PO_ROW_MEMO_FORMAT);
    if(raw[2]!=high || raw[3]!=viewport)return PO_ROW_MEMO_MISS;
    raw[2]=raw[3]=0;memcpy(to,raw,11);++s->next;return PO_ROW_MEMO_HIT;
}
u8 PO_NativeRowMemoReference_Store(PO_NativeRowMemoState *s,u8 y,u8 high,u8 viewport,const u8 *from){
    if(!s || !from)return 0;if(!row_phase(s,y,high))return 0;
    if(from[2] || from[3] || !valid_row(s,from))return fail(s,PO_ROW_MEMO_FORMAT);
    u8 raw[12];memcpy(raw,from,11);raw[2]=high;raw[3]=viewport;raw[11]=checksum(raw,y);
    if(!io(s,s->base+512+(u16)s->next*12,raw,12,1))return 0;
    ++s->next;return 1;
}
u8 PO_NativeRowMemoReference_Commit(PO_NativeRowMemoState *s){
    if(!s)return 0;if(s->phase!=1 || s->next!=144)return fail(s,PO_ROW_MEMO_PHASE);
    u8 valid=1;if(!io(s,s->base+4,&valid,1,1))return 0;
    s->phase=2;return 1;
}
