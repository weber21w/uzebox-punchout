"""Compare held scattered movie frames with the native contiguous raster.

Debug fixtures load RAM here; this proves rendering and clocks, not an SD
streaming runtime or the field-469 gameplay handoff.
"""
import argparse,hashlib,json,shutil,struct,subprocess
from pathlib import Path
from PIL import Image,ImageChops
from pose_avr_test_cpu import load
from test_triplet_hardware import Client
from triplet_movie import HEADER,PALETTE_FLAG
from probe_128k_round_buffers import ROOT,resource,original_frames

OUT=ROOT/'build/triplet-movie-raster'


def states(payload,meta):
    image=bytearray(payload[1024:132096]);palette=bytearray(payload[256:1024]);stream=payload[132096:132096+meta['stream_bytes']]
    front=0;at=0;index=0;yield index,0,bytes(image),bytes(palette),front
    while at<len(stream):
        due=struct.unpack_from('<H',stream,at)[0];at+=2
        while True:
            n=stream[at];at+=1
            if n in (0,255):break
            if payload[:4] in (b'TMI3',b'TMI4',b'TMI5',b'TMI6') and n&127==82:
                address=struct.unpack_from('<H',stream,at)[0]|((n>>7)<<16)
                tag=stream[at+2];source=struct.unpack_from('<H',stream,at+3)[0]|((tag>>7)<<16)
                at+=5;n=tag&127;data=bytes(image[source:source+n])
            else:
                if payload[:4]==b'TMI1':address=int.from_bytes(stream[at:at+3],'little');at+=3
                elif n==128:n=stream[at];address=PALETTE_FLAG|struct.unpack_from('<H',stream,at+1)[0];at+=3
                else:address=struct.unpack_from('<H',stream,at)[0]|((n>>7)<<16);at+=2;n&=127
                data=stream[at:at+n];at+=n
            if address&PALETTE_FLAG:palette[(address&~PALETTE_FLAG):(address&~PALETTE_FLAG)+n]=data
            else:image[address:address+n]=data
        if n==255:return
        front^=1;index+=1;yield index,due,bytes(image),bytes(palette),front


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--matches',type=int,nargs='+',default=[11])
    parser.add_argument('--rounds',type=int,nargs='+',default=[2]);parser.add_argument('--all-frames',action='store_true')
    parser.add_argument('--report',default='validation.json')
    parser.add_argument('--resources',type=Path,default=ROOT/'build/triplet-movies-stable');args=parser.parse_args()
    args.resources=args.resources.resolve()
    (OUT/args.report).unlink(missing_ok=True);sd=OUT/'sd';sd.mkdir(exist_ok=True)
    if (sd/'coderom.bin').exists():(sd/'coderom.bin').replace(OUT/'hardware-coderom.bin')
    shutil.copyfile(OUT/'PORASTER.UZE',sd/'PORASTER.UZE')
    cfg=OUT/'hardware.cfg';cfg.write_text('Version=1\nDisplayGameOnly=1\nSystemMessages=0\nFrameRateLimiter=0\nRenderPath=3\nFrameMerge=1\nSpiRamPagesMode=3\nSdAllowNewFiles=0\nSdTimingPreset=2\n')
    _,symbols=load(OUT/'Playable.elf');cases=[];sources={};cart=(ROOT/'default/PUNCHOUT.UZE').read_bytes()
    with subprocess.Popen(['/home/datastream/dev/cuzebox-ex/cuzebox','--headless','--paused','--unthrottled',
        '--api-port','19902','--config',str(cfg),str(sd/'PORASTER.UZE')],cwd=OUT,
        stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL) as process:
        c=Client(19902,process)
        try:
            def put(name,value,n=1):c.write('SRAM',symbols[name]&4095,int(value).to_bytes(n,'little'))
            c.run(300);assert c.read(symbols['crop_ready'])==b'\1' and c.read(symbols['crop_banks'])==b'\2',(
                c.read(symbols['crop_ready']),c.read(symbols['crop_banks']),c.cmd('READ_REGS'))
            assert c.cmd('MEM_SIZE SPIRAM')['size']==131072
            put('first_render_line',32)
            for match in args.matches:
                for round_no in args.rounds:
                    path=args.resources/f'm{match:02}-r{round_no}.bin';payload=path.read_bytes();meta=json.loads(path.with_suffix('.json').read_text())
                    sources[str(path.relative_to(ROOT))]=hashlib.sha256(payload).hexdigest()
                    bundle=resource(cart,(53 if round_no==2 else 67)+match);movie=bundle[struct.unpack_from('<H',bundle,288)[0]*512:]
                    frames,handoff=original_frames(movie);selected=set(range(len(frames))) if args.all_frames else {0,len(frames)//2,len(frames)-1}
                    for index,due,image,palette,front in states(payload,meta):
                        if index not in selected:continue
                        assert due==frames[index][0]
                        put('render_lines_count',0);c.run(2)
                        c.write('SPIRAM',0,frames[index][1]);c.write('SRAM',256,frames[index][2])
                        put('po_scene_bank',0);put('po_scene_offset',0,2);put('crop_mode',0)
                        put('render_lines_count',192);c.run(4);c.cmd(f'SCREENSHOT {OUT/"raw.png"}');native=Image.open(OUT/'raw.png').convert('RGB')
                        put('render_lines_count',0);c.run(2);c.write('SPIRAM',0,image)
                        c.write('SRAM',256,palette)
                        at=meta['row_maps_address']+front*384;row_map=image[at:at+384]
                        c.write('SRAM',symbols['po_lines']&4095,row_map+bytes([165])*64)
                        first=struct.unpack_from('<H',row_map)[0]<<1
                        put('po_scene_bank',first>>16);put('po_scene_offset',first&65535,2);put('crop_mode',1)
                        c.cmd('SCANLINE_PROFILE ENABLE');put('render_lines_count',192);c.run(4)
                        c.cmd(f'SCREENSHOT {OUT/"scattered.png"}');actual=Image.open(OUT/'scattered.png').convert('RGB')
                        difference=ImageChops.difference(native,actual)
                        if difference.getbbox():difference.save(OUT/'difference.png')
                        assert difference.getbbox() is None,(match,round_no,index,difference.getbbox())
                        scratch=b''.join(c.read(symbols['po_lines']+j,min(128,448-j)) for j in range(0,448,128))
                        assert scratch==row_map+bytes([165])*64,('row map changed',len(scratch),
                            [(j,a,b) for j,(a,b) in enumerate(zip(scratch,row_map+bytes([165])*64)) if a!=b][:8])
                        lines=[]
                        for y in range(31,223,16):lines+=c.cmd(f'SCANLINE_PROFILE ROWS {y} 16')['rows']
                        assert len(lines)==192 and all(v['valid'] and v['line_cycles']==1820 and not v['overrun'] for v in lines)
                        case=dict(match=match,round=round_no,index=index,field=due,pixels=native.width*native.height)
                        cases.append(case);print(case,flush=True)
        finally:c.close();process.terminate()
    report=dict(passed=True,diagnostic_only=True,ram_injection=True,capacity=131072,
        exact_native_captures=True,first_render_line=32,scanline_cycles=1820,no_overruns=True,active_row_map_preserved=True,
        field_469_handoff_verified=False,sd_streaming_verified=False,cases=cases,total_pixels=sum(v['pixels'] for v in cases),
        elf_sha256=hashlib.sha256((OUT/'Playable.elf').read_bytes()).hexdigest(),resource_sha256=sources,
        source_sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in
            (Path(__file__),ROOT/'tools/triplet_movie_raster.py')})
    (OUT/args.report).write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':main()
