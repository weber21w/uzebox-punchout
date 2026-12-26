"""Build a separate AVR crowd-compositor demo; leave the release UZE untouched."""
from pathlib import Path
import json,struct,subprocess,sys,shutil,zlib
from avr_tools import tool
R=Path(__file__).resolve().parents[1];prepared='--prepared-rows' in sys.argv;full='--full-raster' in sys.argv or prepared
O=R/('default/crowd-runtime-prepared-prototype' if prepared else 'default/crowd-runtime-full-prototype' if full else 'default/crowd-runtime-prototype');O.mkdir(exist_ok=True)
P=R/'default/playable';K=R.parents[1]/'kernel'
match=next((int(v) for v in sys.argv[1:] if not v.startswith('--')),6)
lines=232 if full else 80
b=(P/f'PF{match:02}.DAT').read_bytes();h=b[12];base=struct.unpack_from('<I',b,32)[0]-32768
def descriptors(pose):
    at,count=struct.unpack_from('<HH',b,320+pose*4);data=b[base+at:base+at+count];at=0;planes=[]
    for c in range(3):
        values=[]
        while len(values)<h:
            n=data[at];at+=1
            if n&128:
                d=data[at];at+=1
                for _ in range((n&127)+3):values.append(values[-d])
            else:values+=data[at:at+n];at+=n
        total=0;plane=[]
        for v in values:total=(total+v)&255;plane.append(total)
        planes.append(plane)
    assert at==len(data);return list(zip(*planes))
lookup=[bytes(t) for t in json.loads((P/'ring-spi-report.json').read_text())['lookup']]
clean=b''.join(lookup[v] for v in (P/f'ring-spi-{match:02}.bin').read_bytes()[:6400])
selectors=[0,next(s for s in (8,18,22) if b[64+s]!=255)];pictures=[];height=32
for selector in selectors:
    rows=[]
    for low,high,x in descriptors(b[64+selector]):
        address=low+(high<<8)+((x>>7)<<16)-32768
        pixels=[b[48+v] if v else None for byte in b[address:address+32] for v in (byte>>4,byte&15)]
        rows.append(((x&127)+24,pixels))
    first=next(i for i,(_,row) in enumerate(rows) if any(v is not None for v in row));rows=rows[first:first+height]
    while len(rows)<height:rows.append((0,[None]*64))
    xmin=min(x+i for x,row in rows for i,v in enumerate(row) if v is not None)
    xmax=max(x+i for x,row in rows for i,v in enumerate(row) if v is not None)
    picture=[]
    for x,row in rows:
        line=[None]*96
        for i,v in enumerate(row):
            if v is not None:line[x+i-xmin]=v
        picture.append(line)
    assert xmax-xmin<96;pictures.append(picture)
width=(max(max(i for row in p for i,v in enumerate(row) if v is not None) for p in pictures)+2)&~1
pictures=[[row[:width] for row in p] for p in pictures]
colors=[b[48]]+sorted((set(clean)|{v for p in pictures for row in p for v in row if v is not None})-{b[48]})
assert len(colors)<=16
color_ids={v:i for i,v in enumerate(colors)};indexed=bytes(color_ids[v] for v in clean)
sprites=[bytes(0 if v is None else color_ids[v] for row in p for v in row) for p in pictures]
assert sprites[0]!=sprites[1], "Choose visibly distinct cropped source poses"
frames=[]
for pose in range(2):
    for phase in range(3):
        frame=bytearray(indexed)
        for y in range(height):
            for x,v in enumerate(sprites[pose][y*width:(y+1)*width]):
                if v:frame[(48+y)*240+80+phase+x]=v
        frames.append(bytes(frame))
triples=sorted({raw[i:i+3] for raw in [indexed,*frames] for i in range(0,len(raw),3)}|{bytes(3)})
assert len(triples)<255,len(triples)
codes={v:i for i,v in enumerate(triples)}
def encode(raw):return bytes(codes[raw[i:i+3]] for i in range(0,len(raw),3))
payload=bytearray(0x9400+width//2*height*2)
payload[:9600]=bytes(indexed[i]<<4|indexed[i+1] for i in range(0,len(indexed),2))
encoded=encode(indexed)
for address in (0x2600,0x4000,0x6000):payload[address:address+6400]=encoded
payload[0x8000:0x9000]=bytes([255])*4096
for i,t in enumerate(triples):payload[0x8000+(t[0]<<8)+(t[1]<<4)+t[2]]=i
palette=bytearray(colors[triples[i][c]] if i<len(triples) else 0 for c in range(3) for i in range(256))
# Build a collision-free XOR displacement for the 12-bit indexed triplets.
# Its byte codes and membership tags live only in unused display-palette slots.
entries=len(triples);free=256-entries;overflow=max(0,256-free*2)
disp_offset=512+entries+overflow;tag_offset=disp_offset+16
assert tag_offset+(entries+1)//2<=768,'Codebook metadata exceeds palette holes'
buckets={high:[(t[1]<<4)|t[2] for t in triples if t[0]==high] for high in range(16)}
order=sorted((high for high in buckets if buckets[high]),key=lambda high:(-len(buckets[high]),high))
occupied=set();displacements=[0]*16
def place(at):
    if at==len(order):return True
    high=order[at]
    for displacement in range(256):
        slots={low^displacement for low in buckets[high]}
        if slots&occupied:continue
        occupied.update(slots);displacements[high]=displacement
        if place(at+1):return True
        occupied.difference_update(slots)
    return False
assert place(0),'No XOR displacement found'
hashed=[255]*256;tags=bytearray((entries+1)//2)
for code,t in enumerate(triples):
    slot=((t[1]<<4)|t[2])^displacements[t[0]];assert hashed[slot]==255;hashed[slot]=code
    tags[code//2]|=t[0]<<(0 if code&1 else 4)
for slot,code in enumerate(hashed):palette[(slot//free)*256+entries+slot%free]=code
palette[disp_offset:disp_offset+16]=bytes(displacements);palette[tag_offset:tag_offset+len(tags)]=tags
for key in range(4096):
    slot=(key&255)^palette[disp_offset+(key>>8)]
    code=palette[(slot//free)*256+entries+slot%free]
    if code<entries:
        tag=palette[tag_offset+code//2];tag=(tag&15) if code&1 else tag>>4
        if tag!=key>>8:code=255
    else:code=255
    assert code==payload[0x8000+key]
payload[0x9000:0x9300]=palette
for i,raw in enumerate(sprites):payload[0x9400+i*width//2*height:0x9400+(i+1)*width//2*height]=bytes(raw[j]<<4|raw[j+1] for j in range(0,len(raw),2))
payload+=bytes((-len(payload))%512)
for i,raw in enumerate(frames):
    packed=encode(raw);assert bytes(colors[triples[v][c]] for v in packed for c in range(3))==bytes(colors[v] for v in raw)
    (O/f'expected-{i}.bin').write_bytes(packed+bytes([codes[bytes(3)]])*(lines-80)*80)
(O/'payload.bin').write_bytes(payload)
(O/'prototype_assets.h').write_text(f'#define CROWD_WIDTH {width}\n#define CROWD_HEIGHT {height}\n#define CROWD_ASSET_BYTES {len(payload)}\n#define CROWD_RENDER_LINES {lines}\n#define CROWD_RENDER_BANK {int(full)}\n#define CROWD_FRONT_ADDRESS {0 if full else 0x4000}\n#define CROWD_BACK_ADDRESS {0x8000 if full else 0x6000}\n#define CROWD_FLOOR_CODE {codes[bytes(3)]}\n#define CROWD_CODEBOOK_COUNT {entries}\n#define CROWD_LOOKUP_FREE {free}\n#define CROWD_DISP_OFFSET {disp_offset}\n#define CROWD_TAG_OFFSET {tag_offset}\n')
with (O/'prototype_assets.h').open('a') as f:f.write(f'#define CROWD_PREPARED_ROWS {int(prepared)}\n#define CROWD_AUTO_INTERVAL {1 if "--benchmark" in sys.argv else 20}\n')
(O/'prototype_data.s').write_text('.section .progmem.data,"a",@progbits\n.global prototype_data\nprototype_data:\n .incbin "'+(O/'payload.bin').as_posix()+'"\n')
mode=O/'CrowdMode';mode.mkdir(exist_ok=True)
for n in ('videoMode.c','videoMode.h','videoMode.def.h'):
    text=(R/'src/RealtimeMode'/n).read_text().replace('RealtimeMode','CrowdMode').replace('#define FRAME_LINES 232',f'#define FRAME_LINES {lines}')
    text=text.replace('extern uint8_t po_lines[448],po_commands[152][9],po_enabled,po_blue;','extern volatile uint8_t po_enabled;')
    (mode/n).write_text(text)
s=(R/'src/playable_scene_video.inc').read_text().replace('ldi r20,232',f'ldi r20,{lines}')
s='''#include <avr/io.h>
.section .bss
.global po_enabled
.section .text
.global sub_video_realtime
sub_video_realtime:
 lds r20,po_enabled
 tst r20
 brne .Lscene
 WAIT r19,1347
 ldi r16,80
.Lblank:
 call hsync_pulse
 WAIT r19,1000
 WAIT r19,651
 dec r16
 brne .Lblank
 jmp .Lend_sync
'''.replace('ldi r16,80',f'ldi r16,{lines}')+s+'''
.Lend_sync:
 call hsync_pulse
 lds ZL,po_epoch
 inc ZL
 sts po_epoch,ZL
 lds ZL,sync_flags
 ldi r20,SYNC_FLAG_FIELD
 eor ZL,r20
 ori ZL,SYNC_FLAG_VSYNC
 sts sync_flags,ZL
 ldi ZL,(1<<OCF1A)
 sts _SFR_MEM_ADDR(TIFR1),ZL
 clr r1
 ret
'''
(mode/'videoMode.s').write_text(s)
for n in ('2a03_inline.s','PlayableAudio.c','PlayableAudio.h','PlayableAudioControls.s'):shutil.copyfile(R/'src'/n,O/n)
flags=['-mmcu=atmega644','-DF_CPU=28636360UL','-Os','-std=gnu99','-fsigned-char','-ffreestanding','-fno-inline-small-functions','-fomit-frame-pointer','-mcall-prologues','-ffunction-sections','-fdata-sections','-flto','-DNO_EEPROM_FORMAT=1','-DVIDEO_MODE=0','-DVIDEO_MODE_PATH=CrowdMode','-DINTRO_LOGO=0','-DSOUND_MIXER=3','-DCUSTOM_MIXER_FILE="2a03_inline.s"','-DAUDIO_OUT_HSYNC_CYCLES=175','-DAUDIO_OUT_VSYNC_CYCLES=66','-DUART=0','-I'+str(O),'-I'+str(K)]
sources=[K/'uzeboxVideoEngineCore.s',K/'uzeboxSoundEngineCore.s',K/'uzeboxCore.c',K/'uzeboxVideoEngine.c',K/'spiram.s',R/'src/CrowdPrototype.c',R/'src/CrowdBlend.s',O/'PlayableAudio.c',O/'PlayableAudioControls.s',O/'prototype_data.s'];objects=[]
for p in sources:
    obj=O/(p.stem+'.o');objects.append(str(obj));extra=['-x','assembler-with-cpp'] if p.suffix=='.s' else []
    subprocess.run([tool('avr-gcc'),*flags,*extra,'-c',str(p),'-o',str(obj)],check=True)
elf=O/'Crowd.elf'
subprocess.run([tool('avr-gcc'),*flags,'-Wl,--defsym=prototype_palette=0x800100,-Tdata=0x800400,--gc-sections,-Map='+str(O/'Crowd.map'),*objects,'-o',str(elf)],check=True)
subprocess.run([tool('avr-objcopy'),'-O','binary','-R','.eeprom',str(elf),str(O/'Crowd.bin')],check=True)
(O/'symbols.txt').write_text(subprocess.check_output([tool('avr-nm'),'-n','-S',str(elf)],text=True))
program=(O/'Crowd.bin').read_bytes();header=bytearray(512);header[:7]=b'UZEBOX\x01';header[409]=2;struct.pack_into('<IH',header,8,len(program),2026);title=b'Crowd Strip Prototype';header[14:14+len(title)]=title;struct.pack_into('<I',header,334,zlib.crc32(program))
directory=bytearray(512);directory[:4]=b'CRW1';directory[4:7]=bytes((len(payload)//512,width,height))
(O/'PUNCHOUT.UZE').write_bytes(header+program)
report=dict(match=match,selectors=selectors,width=width,height=height,codebook_entries=len(triples),palette_hole_metadata_bytes=256+16+len(tags),host_lookup_keys_checked=4096,lookup_spi_reads=0,prepared_rows=prepared,prepared_row_cache_bytes=6*32*((82+width+2)//3-80//3) if prepared else 0,benchmark='--benchmark' in sys.argv,spi_fixture_bytes=len(payload),maximum_spi_address=0x8000+65536+lines*80 if full else len(payload),flash=len(program),fixture_flash_bytes=len(payload),rendered_lines=lines,expected_states=6,scope='Separate AVR prototype with embedded fixtures, fixed codebook and two source poses. Full-raster mode tests display load, without fight simulation or the complete fighter atlas. Not a playable release or proof of integrated 128KB fit.')
(O/'build-report.json').write_text(json.dumps(report,indent=2));print(report)
