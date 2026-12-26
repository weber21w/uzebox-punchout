/* Prepare the hidden SPI command frame without exposing a partial pose.
 * Caller publishes its front pointer only after both opponent and Mac pass.
 * po_lines contains interleaved commands from the resident decoder/loader.
 * Mode: bit 0 = Mac; bit 1 = hide Mac at rows 190 and below.
 * Mac X receives its existing +16 screen bias from the caller.
 */
#include <stdint.h>
#include <spiram.h>

extern uint8_t po_lines[448];
extern uint8_t po_ring_lookup[];
extern volatile uint8_t po_epoch;
#define BLANK po_ring_lookup
#define SEED (po_ring_lookup+288)

static uint8_t write_frame(uint16_t at,const uint8_t *source,uint16_t n,uint8_t epoch){
    if(po_epoch!=epoch)return 0;
    SpiRamWriteFrom(1,at,(void *)source,n);
    return po_epoch==epoch;
}

static uint8_t blank_span(uint16_t at,uint16_t n,uint8_t epoch){
    while(n){
        uint8_t size=n<63?n:63;
        if(!write_frame(at,BLANK,size,epoch))return 0;
        at+=size;n-=size;
    }
    return 1;
}

uint8_t PO_TripletPublish(uint16_t back,int16_t top,uint8_t height,int8_t x,
                       uint32_t blank,uint8_t mode,uint8_t epoch){
    if(!height || height>149 || top < -1000 || top > 1000)return 0;
    uint8_t mac=mode&1,total=mac?152:151,limit=mode&2?109:total;
    BLANK[0]=blank;BLANK[1]=blank>>8;
    BLANK[2]=mac?88:64|((blank>>9)&128);
    for(uint8_t i=3;i<63;++i)BLANK[i]=BLANK[i-3];
    uint8_t *p=po_lines+2;
    for(uint8_t i=0;i<height;++i,p+=3){
        if(mac)*p+=x;
        else{
            int16_t position=(*p&127)+x;
            if(position<0 || position>127)return 0;
            *p=(*p&128)|position;
        }
    }
    int16_t source=81-top,destination=top-81;
    if(source<0)source=0;
    if(destination<0)destination=0;
    uint8_t n=0;
    if(source<height && destination<limit){
        n=height-source;
        if(n>limit-destination)n=limit-destination;
    }else destination=0;
    if(!blank_span(back,(uint16_t)destination*3,epoch))return 0;
    if(n && !write_frame(back+(uint16_t)destination*3,po_lines+(uint16_t)source*3,(uint16_t)n*3,epoch))return 0;
    uint16_t end=destination+n;
    if(!blank_span(back+end*3,(total-end)*3,epoch))return 0;
    if(!mac){
        int16_t row=80-top;
        p=row>=0 && row<height?po_lines+(uint16_t)row*3:BLANK;
        for(uint8_t i=0;i<3;++i)SEED[i]=p[i];
        if(!write_frame(back+453,SEED,3,epoch))return 0;
    }
    return po_epoch==epoch;
}
