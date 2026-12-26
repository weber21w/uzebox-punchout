"""Create native/triplet held-frame fixtures from unchanged shipping art."""
import struct
from pathlib import Path
from build_crowd_assets import descriptors
from probe_128k_round_buffers import resource
from probe_128k_handoff_prep import pose_pixels
from pose_avr_test_cpu import load

ROOT=Path(__file__).resolve().parents[1]


def fixture(symbols,variant,match,pose,top=64,x=0,mac_pose=0):
    cart=(ROOT/'default/PUNCHOUT.UZE').read_bytes();f=resource(cart,match);cw=resource(cart,96+match)
    atlas=(ROOT/f'build/128k-triplet-atlas/fight-{match:02}.bin').read_bytes()
    count,height=struct.unpack_from('<HB',f,10);blue=f[48]
    _,shipping=load(ROOT/'default/training-runtime/Playable.elf')
    mac_labels={value//2:name for name,value in shipping.items() if name.startswith('po_mac_row_')}
    ma,mac_top,mac_height=struct.unpack_from('<HBB',atlas,mac_pose*4);mac_planes=3738
    profile=cw[512+pose*32+((top+128)>>3)]
    profile_at=512+count*32+3840+profile*896
    columns=cw[profile_at+320:profile_at+896]
    clean=cw[512+count*32:512+count*32+3840]
    pixels=[v for b in clean for v in (b>>4,b&15)];body=pose_pixels(f,pose)
    for sy in range(height):
        y=top+sy
        if not 48<=y<80:continue
        sx=body[height*32+sy]+24+x
        for dx,value in enumerate(v for b in body[sy*32:sy*32+32] for v in (b>>4,b&15)):
            if value and 0<=sx+dx<240:pixels[(y-48)*240+sx+dx]=value
    codes=bytearray()
    for i in range(0,len(pixels),3):
        a,b,c=pixels[i:i+3]
        slot=((a|(b<<4))+cw[profile_at+(c<<2)+(a>>2)])&255
        code=cw[profile_at+64+slot];assert code<192,(match,pose,top,x,profile)
        assert bytes(columns[k*192+code] for k in range(3))==bytes(cw[16+v] for v in (a,b,c))
        codes.append(code+64)
    spans=[]
    def span(at,data):spans.append((at&65535,bytes(data)))
    def put(name,value,n=1):span(symbols[name],value.to_bytes(n,'little'))
    storage=symbols['po_storage']&65535;lookup=symbols['po_ring_lookup']&65535
    image=bytearray(131072)
    if variant=='native':
        image[32768:32768+len(f)]=f
        span(256,bytes(f[48+(v>>4)] for v in range(256)))
        descriptor_at=struct.unpack_from('<I',f,32)[0]-32768
        off,n=struct.unpack_from('<HH',f,320+pose*4)
        rows=descriptors(f[descriptor_at+off:descriptor_at+off+n],height)
        blank=struct.unpack_from('<I',f,24)[0]
        shadow=bytes(f[48+hi] if 16*hi+lo<64 else columns[384+16*hi+lo-64] for hi in range(6) for lo in range(6))
        ring_base=struct.unpack_from('<I',f,44)[0]&65535
    else:
        image[:]=atlas
        extra=struct.unpack_from('<I',atlas,32768+36)[0]
        table_at=struct.unpack_from('<I',atlas,extra+316)[0];mutable=atlas[extra+320]
        span(256,atlas[table_at:table_at+768]);put('po_triplet_mutable',mutable)
        descriptor_at=struct.unpack_from('<I',atlas,32768+32)[0]
        off,n=struct.unpack_from('<HH',atlas,32768+320+pose*4)
        rows=descriptors(atlas[descriptor_at+off:descriptor_at+off+n],height)
        blank=struct.unpack_from('<I',atlas,32768+24)[0]
        shadow=columns[384+mutable-64:384+mutable-64+36];ring_base=0
        put('po_command_front',0xf480,2)
    span(lookup+64,columns[:192]);span(lookup-192,columns[192:384]);span(320,columns[384:])
    span(storage+552,shadow);span(storage+588,f[48:54])
    span(symbols['po_mac_fade'],bytes((114,183,23,255)));put('po_mac_color',0)
    blank_mac=symbols['po_mac_row_0']//2;commands=bytearray(912)
    for i,y in enumerate(list(range(81,232))+[80]):
        sy=y-top
        if 0<=sy<height:
            lo,hi,flags=rows[sy];flags=(flags&128)|((flags&127)+x)
        else:lo,hi,flags=blank&255,(blank>>8)&255,64|((blank>>16)&1)*128
        commands[i*6:i*6+3]=bytes((lo,hi,flags))
        sy=81+i-mac_top;mp=blank_mac;mx=88
        if 0<=sy<mac_height:
            oldmp=atlas[ma+sy]|atlas[ma+mac_planes+sy]<<8
            mp=symbols[mac_labels[oldmp]]//2;mx=atlas[ma+2*mac_planes+sy]+16
        commands[i*6+3:i*6+6]=bytes((mp&255,mp>>8,mx))
    if variant=='native':span(512,commands)
    else:
        for i in range(152):
            image[128128+i*3:128128+i*3+3]=commands[i*6:i*6+3]
            image[128128+512+i*3:128128+512+i*3+3]=commands[i*6+3:i*6+6]
    ring=atlas[65536:65536+7168]
    assert ring_base+1280<=65536
    image[65536+ring_base:65536+ring_base+1280]=ring[:1280]
    image[122880:122880+2560]=codes
    for name,value,n in (('po_enabled',1,1),('po_scene',0,1),('po_blue',blue,1),
        ('po_ring_palette',lookup>>8,1),('po_ring_base',ring_base,2),('po_crowd_front',0xe000,2)):
        put(name,value,n)
    return bytes(image),spans,dict(match=match,pose=pose,top=top,x=x,mac_pose=mac_pose,profile=profile)
