#include <stdint.h>
extern uint8_t po_commands[152][6];
void PO_PublishOpponentBaseline(int16_t top,uint8_t height,int8_t po_x,uint32_t dummy){
    uint8_t visible=height;
    if(top<81){
        uint16_t skip=81-top;if(skip>visible)skip=visible;visible-=skip;
        for(uint8_t y=0;y<visible;++y)for(uint8_t c=0;c<3;++c)po_commands[y][c]=po_commands[y+skip][c];
        top=81;
    }
    uint8_t *cmd=(uint8_t*)po_commands+151*6;
    for(int16_t row=232;row>=81;--row){
        int16_t sy=row-top;uint8_t low=dummy,mid=dummy>>8,high=dummy>>16,x=64;
        if(sy>=0 && sy<visible){uint8_t *p=(uint8_t*)po_commands+sy*6;low=p[0];mid=p[1];x=(p[2]&127)+po_x;high=p[2]>>7;}
        cmd[0]=low;cmd[1]=mid;cmd[2]=x|(high<<7);cmd-=6;
    }
}
