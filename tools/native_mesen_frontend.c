/* Task-local libretro runner. Executes unmodified Mesen CPU/PPU/MMC2 and
 * decodes its documented Raw filter to6-bit NES palette values. No GUI,
 * emulator config, color approximation, gameplay injection or runtime shim.
 */
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <stdbool.h>
#include <string.h>
#include <dlfcn.h>
#include "libretro.h"

static const char *directory;
static uint8_t frame[256*240];
static int frame_error,frame_received;
static bool environment(unsigned command,void *data){
    switch(command){
    case RETRO_ENVIRONMENT_GET_SYSTEM_DIRECTORY:
    case RETRO_ENVIRONMENT_GET_SAVE_DIRECTORY:*(const char**)data=directory;return true;
    case RETRO_ENVIRONMENT_SET_PIXEL_FORMAT:return *(unsigned*)data==RETRO_PIXEL_FORMAT_XRGB8888;
    case RETRO_ENVIRONMENT_GET_CORE_OPTIONS_VERSION:*(unsigned*)data=0;return true;
    case RETRO_ENVIRONMENT_GET_LANGUAGE:*(unsigned*)data=0;return true;
    case RETRO_ENVIRONMENT_SET_VARIABLES:return true;
    case RETRO_ENVIRONMENT_GET_VARIABLE_UPDATE:*(bool*)data=false;return true;
    case RETRO_ENVIRONMENT_GET_VARIABLE:{
        struct retro_variable *v=data;
        if(!strcmp(v->key,"mesen_palette"))v->value="Raw";
        else if(!strcmp(v->key,"mesen_region"))v->value="NTSC";
        else if(!strcmp(v->key,"mesen_ramstate"))v->value="All 0s (Default)";
        else if(strstr(v->key,"mesen_overscan_"))v->value="0px";
        else v->value="disabled";
        return true;
    }
    default:return false;
    }
}
static void video(const void *data,unsigned width,unsigned height,size_t pitch){
    if(!data)return;
    if(width!=256 || height!=240){frame_error=1;return;}
    for(unsigned y=0;y<240;++y){
        const uint32_t *row=(const uint32_t*)((const uint8_t*)data+y*pitch);
        for(unsigned x=0;x<256;++x){
            unsigned r=(row[x]>>16)&255,g=(row[x]>>8)&255,b=row[x]&255;
            if(r%17 || g%85 || b){frame_error=1;return;}
            frame[y*256+x]=r/17+(g/85)*16;
        }
    }
    frame_received=1;
}
static void audio(int16_t left,int16_t right){(void)left;(void)right;}
static size_t batch_audio(const int16_t *data,size_t frames){(void)data;return frames;}
static void poll(void){}
static int16_t input(unsigned port,unsigned device,unsigned index,unsigned id){(void)port;(void)device;(void)index;(void)id;return 0;}
static uint8_t *read_file(const char *path,size_t *size){
    FILE *f=fopen(path,"rb");if(!f){perror(path);exit(2);}
    fseek(f,0,SEEK_END);long n=ftell(f);rewind(f);if(n<0)exit(2);
    uint8_t *data=malloc(n);if(!data || fread(data,1,n,f)!=(size_t)n)exit(2);
    fclose(f);*size=n;return data;
}
#define LOAD(name) do{*(void**)(&name)=dlsym(core,"retro_"#name);if(!name){fprintf(stderr,"Missing %s\n",#name);return 2;}}while(0)
int main(int argc,char **argv){
    if(argc!=7){fprintf(stderr,"core.so fixture.nes fixtures.bin pixels.bin directory record_bytes\n");return 2;}
    unsigned record_bytes=strtoul(argv[6],NULL,10);
    if(record_bytes!=2341 && record_bytes!=2342)return 2;
    directory=argv[5];void *core=dlopen(argv[1],RTLD_NOW);if(!core){fprintf(stderr,"%s\n",dlerror());return 2;}
    void (*set_environment)(retro_environment_t);void (*init)(void),(*deinit)(void),(*run)(void),(*unload_game)(void);
    void (*set_video_refresh)(retro_video_refresh_t),(*set_audio_sample)(retro_audio_sample_t),(*set_audio_sample_batch)(retro_audio_sample_batch_t);
    void (*set_input_poll)(retro_input_poll_t),(*set_input_state)(retro_input_state_t);
    bool (*load_game)(const struct retro_game_info*);void *(*get_memory_data)(unsigned);size_t (*get_memory_size)(unsigned);
    LOAD(set_environment);LOAD(init);LOAD(deinit);LOAD(run);LOAD(unload_game);LOAD(set_video_refresh);
    LOAD(set_audio_sample);LOAD(set_audio_sample_batch);LOAD(set_input_poll);LOAD(set_input_state);LOAD(load_game);LOAD(get_memory_data);LOAD(get_memory_size);
    set_environment(environment);init();set_video_refresh(video);set_audio_sample(audio);set_audio_sample_batch(batch_audio);set_input_poll(poll);set_input_state(input);
    size_t rom_size,payload_size;uint8_t *rom=read_file(argv[2],&rom_size),*payload=read_file(argv[3],&payload_size);
    if(rom_size<16+record_bytes || payload_size%record_bytes)return 2;
    FILE *output=fopen(argv[4],"wb");if(!output)return 2;
    char state_path[4096];
    if(snprintf(state_path,sizeof(state_path),"%s/states.bin",directory)>=(int)sizeof(state_path))return 2;
    FILE *states=fopen(state_path,"wb");if(!states)return 2;
    for(size_t index=0;index<payload_size/record_bytes;++index){
        memcpy(rom+16,payload+index*record_bytes,record_bytes);
        /* This core declares need_fullpath and opens the file itself. */
        FILE *image=fopen(argv[2],"wb");if(!image)return 2;
        if(fwrite(rom,1,rom_size,image)!=rom_size)return 2;
        fclose(image);
        struct retro_game_info info={argv[2],rom,rom_size,NULL};frame_error=frame_received=0;
        if(!load_game(&info)){fprintf(stderr,"Load failed case%zu\n",index);return 2;}
        for(unsigned i=0;i<8;++i)run();
        uint8_t *ram=get_memory_data(RETRO_MEMORY_SYSTEM_RAM);
        if(!ram || get_memory_size(RETRO_MEMORY_SYSTEM_RAM)<2048 || ram[0xe0]!=1 || ram[0xe1]<2 || !frame_received || frame_error){
            fprintf(stderr,"Fixture setup/video failed case%zu (%d,%d,%d)\n",index,frame_received,frame_error,ram?ram[0xe0]:-1);return 2;
        }
        if(fwrite(frame,1,sizeof(frame),output)!=sizeof(frame))return 2;
        uint8_t state[]={ram[0xe0],ram[0xe1],ram[0xe2],ram[0x10],ram[0x15],ram[0x16]};
        if(fwrite(state,1,sizeof(state),states)!=sizeof(state))return 2;
        unload_game();
    }
    fclose(states);fclose(output);free(rom);free(payload);deinit();dlclose(core);return 0;
}
