"""Execute complete native/triplet fields and compare pixels and timestamps.

Uses the assembled native mixer and every scanline/prefetch instruction.
Main-thread crowd composition and game loading are outside this test.
"""
import hashlib,json,random,struct,sys
from pathlib import Path
from pose_avr_test_cpu import load,run
from probe_128k_round_buffers import resource
from probe_128k_handoff_prep import pose_pixels
from build_crowd_assets import descriptors
from build_triplet_video_probe import build,OUT,NATIVE,ROOT


class Bus:
    def __init__(self,image,mem):
        self.image=image;self.mem=mem;self.port=mem[0x22];self.phase=0
        self.address=0;self.last=None;self.incoming=0;self.minimum=999
        self.opcode=3;self.writes=0
    def read(self,at,cycle):
        if at!=0x4e:return self.mem[at]
        assert self.last is not None and cycle-self.last>=17,(cycle,self.last)
        self.minimum=min(self.minimum,cycle-self.last);return self.incoming
    def write(self,at,value,cycle):
        if at==0x22:
            assert (value&~16)==(self.port&~16)
            if value&16:
                assert self.last is None or cycle-self.last>=16
                self.phase=0
            self.port=value
        if at!=0x4e:return
        assert not self.port&16
        assert self.last is None or cycle-self.last>=16,(cycle,self.last)
        self.last=cycle
        if self.phase==0:assert value in (2,3);self.opcode=value;self.phase=1
        elif self.phase==1:assert value<len(self.image)//65536;self.address=value<<16;self.phase=2
        elif self.phase==2:self.address|=value<<8;self.phase=3
        elif self.phase==3:self.address|=value;self.phase=4
        else:
            if self.opcode==3:self.incoming=self.image[self.address]
            else:self.image[self.address]=value;self.writes+=1
            self.address=(self.address+1)&(len(self.image)-1)


def main():
    build();cartridge=(ROOT/'default/PUNCHOUT.UZE').read_bytes()
    (OUT/'validation.json').write_text(json.dumps(dict(passed=False,status='running'))+'\n')
    linked={name:load(OUT/name/'raster.elf') for name in ('native','triplet')}
    rng=random.Random(469);reports=[]
    matrix=[]
    for match in range(14):
        f=resource(cartridge,match);cw=resource(cartridge,96+match)
        count=struct.unpack_from('<H',f,10)[0]
        matrix.extend((match,pose,0) for pose in (0,count//2,count-1))
        matrix.extend((match,(profile*7)%count,profile) for profile in range(1,cw[10]))
    if len(sys.argv)>1:matrix=[tuple(map(int,sys.argv[1].split(",")))]
    mac_cache={}
    _,shipping_symbols=load(NATIVE/'Playable.elf')
    native_mac_labels={address//2:name for name,address in shipping_symbols.items() if name.startswith('po_mac_row_')}
    for match,pose,profile in matrix:
        native=resource(cartridge,match);crowd=resource(cartridge,96+match)
        atlas=(ROOT/f'build/128k-triplet-atlas/fight-{match:02}.bin').read_bytes()
        count,height=struct.unpack_from('<HB',native,10)
        top=(48,64,72)[pose%3];dx=struct.unpack('bb',native[16:18])[pose%2] if pose%3 else 0
        mac_pose=(pose+match*9+profile*3)%108
        ma,mac_top,mac_height=struct.unpack_from('<HBB',atlas,mac_pose*4)
        mac_x=-18 if mac_pose==5 else 18 if mac_pose==6 else 0;mac_hide=bool(profile%2)
        mac_planes=3738
        mac_expected={}
        # Native tables and sprites stay byte-exact. The two command layouts
        # receive independently reconstructed native and new row addresses.
        native_base=struct.unpack_from('<I',native,32)[0]-32768
        off,n=struct.unpack_from('<HH',native,320+pose*4)
        oldrows=descriptors(native[native_base+off:native_base+off+n],height)
        newbase=struct.unpack_from('<I',atlas,32768+32)[0]
        off,n=struct.unpack_from('<HH',atlas,32768+320+pose*4)
        newrows=descriptors(atlas[newbase+off:newbase+off+n],height)
        colors=native[48:64];blue=colors[0];body=pose_pixels(native,pose)
        extra=struct.unpack_from('<I',atlas,32768+36)[0]
        table_at=struct.unpack_from('<I',atlas,extra+316)[0]
        mutable=atlas[extra+320];tables=atlas[table_at:table_at+768]
        profile_at=512+count*32+3840+profile*896
        upper=crowd[profile_at+320:profile_at+896]
        ringcodes=bytes(rng.randrange(64,256) for _ in range(1280))
        crowdcodes=bytes(rng.randrange(64,256) for _ in range(2560))
        expected_body=[]
        for y in range(80,224):
            pixels=bytearray([blue])*224;sy=y-top
            if 0<=sy<height:
                x=body[height*32+sy]+dx+16
                raw=body[sy*32:sy*32+32]
                pixels[x:x+64]=bytes(colors[v] for b in raw for v in (b>>4,b&15))
            expected_body+=list(bytes([blue])*8+pixels+bytes([blue])*8)+[0]
        outputs=[]
        audio_state={name:rng.randrange(256) for name in shipping_symbols if name.startswith('Apu')}
        for variant in ('native','triplet'):
            program,symbols=linked[variant];mem=bytearray(65536)
            flash=(OUT/variant/'raster.bin').read_bytes().ljust(65536,b'\0')
            def at(name):return symbols[name]&65535
            storage=at('po_storage');workspace=at('po_ring_lookup') if 'po_ring_lookup' in symbols else (storage+255)&~255
            def put(name,value,n=1):mem[at(name):at(name)+n]=value.to_bytes(n,'little')
            put('po_enabled',1);put('po_blue',blue);put('po_epoch',77);put('sync_pulse',250)
            ring_base=struct.unpack_from('<I',native,44)[0]&65535 if variant=='native' else 0
            assert ring_base+1280<=65536
            put('po_ring_palette',workspace>>8);put('po_ring_base',ring_base,2);put('po_crowd_front',0xe000,2)
            mem[0x22]=0xb5;mem[0x25]=1
            for name,value in audio_state.items():
                if name in symbols:put(name,value)
            put('po_mac_color',0)
            mem[at('po_mac_fade'):at('po_mac_fade')+4]=bytes((114,183,23,255))
            mem[workspace+64:workspace+256]=upper[:192]
            mem[workspace-192:workspace]=upper[192:384]
            mem[0x140:0x200]=upper[384:]
            mem[storage+588:storage+594]=colors[:6]
            blank_mac=symbols['po_mac_row_0']//2
            oldblank=struct.unpack_from('<I',native,24)[0]
            newblank=struct.unpack_from('<I',atlas,32768+24)[0]
            image=bytearray(262144) if variant=='native' else bytearray(atlas)
            if variant=='native':
                image[32768:32768+len(native)]=native
                for code in range(256):mem[0x100+code]=colors[code>>4]
                # Initial upper palette and native gapped shadow cells.
                mem[0x140:0x200]=upper[384:]
                shadow=[16*hi+lo for hi in range(6) for lo in range(6)]
                for i,code in enumerate(shadow):mem[storage+552+i]=upper[384+code-64] if code>=64 else colors[code>>4]
                for i,y in enumerate(list(range(81,232))+[80]):
                    sy=y-top
                    if 0<=sy<height:lo,hi,flags=oldrows[sy];flags=(flags&128)|((flags&127)+dx)
                    else:lo,hi,flags=oldblank&255,oldblank>>8&255,64|(oldblank>>16)*128
                    mem[0x200+i*6:0x200+i*6+6]=bytes((lo,hi,flags,blank_mac&255,blank_mac>>8,88))
            else:
                mem[0x100:0x400]=tables
                mem[0x140:0x200]=upper[384:]
                mem[storage+552:storage+588]=upper[384+mutable-64:384+mutable-64+36]
                put('po_triplet_mutable',mutable);put('po_command_front',0xf480,2)
                for i,y in enumerate(list(range(81,232))+[80]):
                    sy=y-top
                    if 0<=sy<height:lo,hi,flags=newrows[sy];flags=(flags&128)|((flags&127)+dx)
                    else:lo,hi,flags=newblank&255,newblank>>8&255,64|(newblank>>16)*128
                    image[128128+i*3:128128+i*3+3]=bytes((lo,hi,flags))
                    image[128128+512+i*3:128128+512+i*3+3]=bytes((blank_mac&255,blank_mac>>8,88))
            for i,y in enumerate(range(81,233)):
                sy=y-mac_top;mp=blank_mac;mx=88
                if 0<=sy<mac_height and not(mac_hide and y>=190):
                    oldmp=atlas[ma+sy]|atlas[ma+mac_planes+sy]<<8
                    label=native_mac_labels[oldmp];mp=symbols[label]//2
                    mx=(atlas[ma+2*mac_planes+sy]+mac_x+16)&255
                    if variant=='native':
                        if label not in mac_cache:
                            rowmem=bytearray([1])*65536
                            run(program,symbols[label],rowmem,0,0,0,0,registers={16:0,17:114,18:255,19:183,20:23,28:0,29:9})
                            mac_cache[label]=bytes(rowmem[0x900:0x920])
                        mac_expected[y]=(mx,mac_cache[label])
                if variant=='native':mem[0x200+i*6+3:0x200+i*6+6]=bytes((mp&255,mp>>8,mx))
                else:image[128128+512+i*3:128128+512+i*3+3]=bytes((mp&255,mp>>8,mx))
            image[65536+ring_base:65536+ring_base+1280]=ringcodes
            crowd_at=(196608 if variant=='native' else 65536)+0xe000
            image[crowd_at:crowd_at+2560]=crowdcodes
            bus=Bus(image,mem);video=[];sync=[];audio=[]
            if variant=='triplet':
                front_before=bytes(bus.image[128128:128128+1024])
                upper_before=(bytes(mem[workspace-192:workspace]),bytes(mem[workspace+64:workspace+256]))
                body_before=bytes(mem[0x100:0x400])
                # Run both real C components against the same memory map and
                # SPI library as the complete new raster. The old front stays
                # untouched while the hidden back frame is prepared.
                off,n=struct.unpack_from('<HH',atlas,32768+320+pose*4)
                address=newbase+off
                regs={i:v for i,v in zip((22,23,24,25),address.to_bytes(4,'little'))}
                regs.update({20:n&255,21:n>>8,18:height,16:77})
                result=run(program,symbols['PO_TripletDecode'],mem,0,77,at('po_lines'),at('po_epoch'),
                    registers=regs,flash=flash,io_read=bus.read,io_write=bus.write)
                assert result[0]==1
                back=0xf880;bus.last=None
                regs={24:back&255,25:back>>8,22:top&255,23:top>>8,20:height,18:dx&255,12:0,10:77}
                regs.update({i:v for i,v in zip((14,15,16,17),newblank.to_bytes(4,'little'))})
                result=run(program,symbols['PO_TripletPublish'],mem,0,77,at('po_lines'),at('po_epoch'),
                    registers=regs,flash=flash,io_read=bus.read,io_write=bus.write)
                assert result[0]==1
                mac_rows=bytearray()
                for row in range(mac_height):
                    oldmp=atlas[ma+row]|atlas[ma+mac_planes+row]<<8
                    mp=symbols[native_mac_labels[oldmp]]//2
                    mac_rows+=bytes((mp&255,mp>>8,atlas[ma+2*mac_planes+row]))
                mem[at('po_lines'):at('po_lines')+len(mac_rows)]=mac_rows
                mac_base=back+512;bus.last=None
                regs={24:mac_base&255,25:mac_base>>8,22:mac_top,23:0,20:mac_height,18:(mac_x+16)&255,12:3 if mac_hide else 1,10:77}
                regs.update({i:v for i,v in zip((14,15,16,17),blank_mac.to_bytes(4,'little'))})
                result=run(program,symbols['PO_TripletPublish'],mem,0,77,at('po_lines'),at('po_epoch'),
                    registers=regs,flash=flash,io_read=bus.read,io_write=bus.write)
                assert result[0]==1 and bus.writes==912
                assert front_before==bus.image[128128:128128+1024]
                assert upper_before==(bytes(mem[workspace-192:workspace]),bytes(mem[workspace+64:workspace+256]))
                assert body_before==mem[0x100:0x400]
                put('po_command_front',back,2);bus.last=None
            before_render=bytearray(mem)
            def io_write(address,value,cycle):
                bus.write(address,value,cycle)
                if address==0x28:video.append((cycle,value))
                if address==0x25:sync.append((cycle,value&1))
            def instruction(pc,cycle,r,m):
                op,args,_,_=program[pc]
                if op=='sts' and int(args[0],0)==0xb3:audio.append((cycle+2,r[int(args[1][1:])]))
            _,cycles,_,writes,_=run(program,symbols['sub_video_realtime'],mem,0,77,at('po_lines'),at('po_epoch'),
                registers={i:0 for i in range(32)},preserved_registers=(),flash=flash,
                io_read=bus.read,io_write=io_write,max_steps=500000,instruction_hook=instruction)
            assert mem[at('po_epoch')]==78
            if variant=='triplet':assert bus.writes==912
            allowed=set(range(at('po_lines'),at('po_lines')+448))
            allowed.update(range(0x100+mutable,0x100+mutable+36) if variant=='triplet'
                else (0x100+hi*16+lo for hi in range(6) for lo in range(6)))
            allowed.update(at(name) for name in ('sync_pulse','sync_flags','po_epoch','po_pcm_read','po_pcm_div',
                'ApuLastSample','ApuPulse1PhaseLo','ApuPulse1PhaseHi','ApuPulse2PhaseLo','ApuPulse2PhaseHi',
                'ApuTriPhaseLo','ApuTriPhaseHi','ApuNoiseDivider8','ApuNoiseLfsr'))
            allowed.add(at('ApuNoiseLfsr')+1)
            allowed.update((0x22,0x25,0x28,0x36,0x4e,0xb3))
            if variant=='triplet':allowed.update((0x3e,0x4a,0x4b,0x580,0x581,0x582))
            assert set(writes)<=allowed,(variant,'guard writes',set(writes)-allowed)
            assert all(mem[i]==before_render[i] for i in range(65536) if i not in allowed)
            assert len(video)==192*241,(variant,len(video))
            expected=list(expected_body)
            for y,(x,pixels) in mac_expected.items():
                if not 80<=y<224:continue
                for i,value in enumerate(pixels):
                    if value!=1:
                        assert 0<=x+i<224,(mac_pose,y,x,i)
                        expected[(y-80)*241+8+x+i]=value
            assert [v for _,v in video[48*241:]]==expected,(variant,'native body/Mac pixels',match,pose,profile,mac_pose,next((i,a,b) for i,(a,b) in enumerate(zip([v for _,v in video[48*241:]],expected)) if a!=b))
            outputs.append(dict(video=video,sync=sync,audio=audio,cycles=cycles,min_spi=bus.minimum))

        before,after=outputs
        for key in ('cycles','video','sync','audio'):assert before[key]==after[key],(key,next(((i,a,b) for i,(a,b) in enumerate(zip(before[key],after[key])) if a!=b),None) if isinstance(before[key],list) else (before[key],after[key]))
        reports.append(dict(match=match,pose=pose,profile=profile,mac_pose=mac_pose,mac_hide=mac_hide,top=top,x=dx,cycles=after['cycles'],
            pixels=len(after['video']),min_spi=after['min_spi']))
        print(json.dumps(reports[-1]),flush=True)
    report=dict(passed=True,cases=reports,complete_fight_raster_verified=True,
        exact_native_video=True,exact_sync_timestamps=True,exact_audio_timestamps=True,
        c_preparation_connected=True,front_frame_preserved=True,sram_write_guards_verified=True,
        main_thread_integrated=False,field_469_handoff_verified=False,whole_bout_pacing_verified=False)
    report.update(case_count=len(reports),matches=len({r['match'] for r in reports}),
        video_outputs=sum(r['pixels'] for r in reports),
        source_sha256={name:hashlib.sha256((ROOT/name).read_bytes()).hexdigest() for name in
            ('tools/triplet_video.py','tools/build_triplet_video_probe.py','tools/test_triplet_video.py',
             'tools/pose_avr_test_cpu.py','src/TripletPose.c','src/TripletPublish.c','src/triplet_layout.ld',
             'kernel/spiram.s','kernel/uzeboxVideoEngineCore.s','kernel/uzeboxSoundEngineCore.s',
             'default/training-runtime/2a03_inline.s','default/training-runtime/PlayableMode/videoMode.s',
             'default/training-runtime/PlayableMode/mac_rows.inc')},
        elf_sha256={variant:hashlib.sha256((OUT/variant/'raster.elf').read_bytes()).hexdigest()
            for variant in ('native','triplet')},
        source_cartridge_sha256=hashlib.sha256(cartridge).hexdigest())
    (OUT/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))


if __name__=='__main__':main()
