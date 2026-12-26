/* Optional host accelerator for resident_lz._optimal, not AVR code.
 * Usage: resident_lz_fast input output window_bytes
 * Callers must round-trip output with resident_lz.unpack before using it.
 */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int main(int argc,char **argv){
    if(argc!=4)return 2;
    unsigned window=(unsigned)strtoul(argv[3],0,10);
    if(!window||window>16384)return 2;
    FILE *f=fopen(argv[1],"rb");if(!f)return 3;
    if(fseek(f,0,SEEK_END))return 3;
    long length=ftell(f);if(length<0||length>1048576)return 3;
    rewind(f);size_t size=(size_t)length;
    uint8_t *data=malloc(size+1),*out=malloc(size*2+32);
    int32_t *heads=malloc((1u<<24)*sizeof(*heads)),*previous=malloc((size+1)*sizeof(*previous));
    uint16_t *longest=calloc(size+1,sizeof(*longest)),*distance=calloc(size+1,sizeof(*distance)),*steps=calloc(size+1,sizeof(*steps));
    uint32_t *cost=calloc(size+1,sizeof(*cost));
    if(!data||!out||!heads||!previous||!longest||!distance||!steps||!cost)return 4;
    if(fread(data,1,size,f)!=size)return 3;
    fclose(f);memset(heads,255,(1u<<24)*sizeof(*heads));
    for(size_t i=0;i+2<size;i++){
        uint32_t key=data[i]|((uint32_t)data[i+1]<<8)|((uint32_t)data[i+2]<<16);
        unsigned limit=(unsigned)(size-i);if(limit>258)limit=258;
        unsigned best=2,best_d=0;
        for(int32_t j=heads[key];j>=0&&i-(size_t)j<=window;j=previous[j]){
            if(best==limit)break;
            if(data[j+best]!=data[i+best]||memcmp(data+j,data+i,best+1))continue;
            unsigned lo=best+1,hi=limit;
            while(lo<hi){unsigned mid=(lo+hi+1)/2;if(!memcmp(data+j,data+i,mid))lo=mid;else hi=mid-1;}
            best=lo;best_d=(unsigned)(i-(size_t)j);
        }
        previous[i]=heads[key];heads[key]=(int32_t)i;
        if(best_d){longest[i]=(uint16_t)best;distance[i]=(uint16_t)best_d;}
    }
    for(size_t i=size;i-->0;){
        uint32_t best=9+cost[i+1];unsigned step=1;
        for(unsigned n=3;n<=longest[i];n++){
            uint32_t v=(n<6?17:25)+cost[i+n];if(v<=best){best=v;step=n;}
        }
        cost[i]=best;steps[i]=(uint16_t)step;
    }
    size_t used=0,flag=0;unsigned bit=0;
    for(size_t i=0;i<size;){
        if(!bit){flag=used;out[used++]=0;}
        unsigned n=steps[i];
        if(n==1)out[used++]=data[i];
        else{
            unsigned token=distance[i]-1|((n<6?n-3:3)<<14);
            out[flag]|=(uint8_t)(1u<<bit);out[used++]=(uint8_t)token;out[used++]=(uint8_t)(token>>8);
            if(n>=6)out[used++]=(uint8_t)(n-6);
        }
        i+=n;bit=(bit+1)&7;
    }
    f=fopen(argv[2],"wb");if(!f)return 3;
    if(fwrite(out,1,used,f)!=used)return 3;
    if(fclose(f))return 3;
    free(data);free(out);free(heads);free(previous);free(longest);free(distance);free(steps);free(cost);
    return 0;
}
