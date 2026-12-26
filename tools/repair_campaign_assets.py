"""Native initialization and persistent-tile corrections without new RAM."""
import struct

def victory_stores():
    from pathlib import Path
    from extract_chr_graphics import read_ines
    from build_animation_demo import mac_background
    from build_spi_fight_assets import Renderer,extract_background
    from extract_palette_profiles import read_fight_profiles,NES_RGB,rgb_to_uzebox332
    root=Path(__file__).resolve().parents[1];rom=read_ines(root/'assets/punchout.nes');base=extract_background(rom.prg)
    palette=read_fight_profiles(rom.prg)[0].masked
    bg,high=mac_background(rom,base,86);bg,high=mac_background(rom,bg,87)
    pixels=Renderer(rom.chr_rom,bg).render(bytes([248])*256,5,high&31)[1];registers={0:16,114:17,183:19,255:18,23:20};result={}
    for row,y in ((970,214),(971,215)):
        used=[x for x in range(240) if pixels[y][x] and palette[pixels[y][x]]!=palette[0]];assert min(used)==108
        result['po_mac_row_'+str(row)]=tuple(f' std Y+{x-108},r{registers[rgb_to_uzebox332(NES_RGB[palette[pixels[y][x]]])]}' for x in used)
    return result

def recovery_initializer(raw,image_offset,crowd_native):
    raw=bytearray(raw);at=image_offset+crowd_native+struct.unpack_from('<H',raw,image_offset+crowd_native+32)[0]
    positions={}
    while True:
        target,count=struct.unpack_from('<HB',raw,at);at+=3
        if target==65535:break
        for i in range(count):positions[target+i]=at+i
        at+=count
    # $Axx initialization converts profile $5A7/$5A8 from BCD to the four
    # $32D..$330 refill digits. These were zero in the cached start record.
    for i,source in enumerate((0x2d7,0x2d8)):
        value=raw[positions[source]]
        for j,digit in enumerate((value>>4,value&15)):
            assert digit<10
            raw[positions[0x12d+i*2+j]]=digit
    return bytes(raw)

def victory_descriptors(rows,poses):
    rows=[list(v) for v in rows];before=list(map(list,rows))
    standing,raised=poses[80],poses[81]
    assert standing['pose']==[86] and raised['pose']==[87]
    # Pose $57 updates only part of the feet. Its preceding $56 tile write
    # remains visible at NES rows208..215; reuse those already resident rows.
    corrected=((932,87),(931,87),(932,87),(931,87),(933,86),(935,84),(970,84),(971,84))
    for y,row in zip(range(208,216),corrected):
        rows[raised['start']+y-raised['origin']]=list(row)
    return rows

def continue_music(raw,match,round_no):
    """Bridge captured entrance controls into the ongoing resident song."""
    from pathlib import Path
    import pickle,zlib
    from capture_bout_intros import capture
    if round_no==1:data=capture(match)
    else:
        path=Path(__file__).resolve().parents[1]/f'build/complete-round-returns/m{match:02}-r{round_no}.bin'
        data=pickle.loads(zlib.decompress(path.read_bytes()))
    trigger=[t for t,song in data['events'] if song==31][-1]
    age=data['duration']-trigger-1
    raw=bytearray(raw);image=1024;audio=struct.unpack_from('<I',raw,12)[0];size=struct.unpack_from('<H',raw,6)[0]
    # Reconstruct the canonical track state and next record at this age.
    at=10;elapsed=0;state=bytearray(14)
    while True:
        duration,mask=struct.unpack_from('<BH',raw,image+24576+at);assert duration
        at+=3
        for i in range(14):
            if mask>>i&1:state[i]=raw[image+24576+at];at+=1
        if elapsed+duration>age:break
        elapsed+=duration
    hold=elapsed+duration-age;assert 0<hold<256 and 256<=at<4161
    end=10;fields=0
    while raw[image+audio+end]:
        duration,mask=struct.unpack_from('<BH',raw,image+audio+end);fields+=duration;end+=3+mask.bit_count()
    assert fields==struct.unpack_from('<H',raw,26)[0]
    tail=bytes((hold,255,63))+state+bytes((0,at&255,at>>8))+bytes(17)
    assert end+len(tail)<=size+17
    raw[image+audio+end:image+audio+end+len(tail)]=tail
    return bytes(raw)
