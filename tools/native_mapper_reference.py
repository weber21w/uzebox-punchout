"""MMC2 sprite/background fetch reference, checked independently with Mesen.

Uniform horizontal scroll, nametable1, vertical0. Selected sprites are fetched
before that row's first two background prefetches;32 more background fetches
follow. Empty8x16 slots fetch the upper half of tileFF (patternFE), which
sets the high latch toFE. Empty8x8 slots fetch patternFF and do not trigger.
No source frame/context ID selects any pixels. Output is raw NES palette data.
"""

def trigger(address):
    if address==0x0fd8 or 0x1fd8<=address<=0x1fdf:return 0
    if address==0x0fe8 or 0x1fe8<=address<=0x1fef:return 1
    return None


def selected_sprites(oam,y,height):
    selected=[]
    for index in range(64):
        top=oam[index*4]+1
        if top<=y<top+height:
            selected.append(index)
            if len(selected)==8:break
    return selected


def render(chr_rom,f,*,frames=2,prerender_dummy_override=False,sprite_transfer=None):
    assert len(f['ppu'])==2048 and len(f['oam'])==256 and len(f['palette'])==32
    ppu,oam,palette=f['ppu'],f['oam'],f['palette'];height=f['height'];assert height in (8,16)
    mask=f.get('mask',10)
    def scroll(y):
        # The sprite-zero CPU write misses horizontal reload on the hit row.
        # On the next row the old coarse position remains while fineX changes;
        # only the following row starts wholly at the lower viewport. The CPU
        # can change fineX inside the intermediate row: its exact transition
        # pixel is deliberately not modeled by this row-level reference.
        if 'split_after_row' not in f or y<f['split_after_row']:return f['scroll']
        if y==f['split_after_row']:return (f['scroll']&248)|(f['bottom_scroll']&7)
        return f['bottom_scroll']
    low=high=1;patterns={};background_rows={};observations=[];sprite_events=[]
    def pattern(bank,tile,row):
        key=(bank,tile,row)
        if key not in patterns:
            at=bank*4096+tile*16+row;lo,hi=chr_rom[at],chr_rom[at+8]
            patterns[key]=bytes(((lo>>bit)&1)|(((hi>>bit)&1)<<1) for bit in range(7,-1,-1))
        return patterns[key]
    def fetch(y,i):
        column=(32+scroll(y)//8+i)&63;nt=column>>5;col=column&31;band=y>>3
        tile=ppu[nt*1024+band*32+col]
        attribute=ppu[nt*1024+960+(band>>2)*8+(col>>2)]
        p=(attribute>>(((band&2)<<1)|(col&2)))&3
        return tile,p
    def stale_sprite_phase(indices):
        # No sprite evaluation on prerender: secondary OAM still contains
        # the results selected for offscreen line240. These pattern reads
        # can affect MMC2 even though no sprite is displayed on line0.
        nonlocal low,high
        for index in indices:
            sy,tile,attr,_=oam[index*4:index*4+4]
            offset=((height-1)-(-1-sy) if attr&128 else -1-sy)&255
            address=(((tile&1)<<12)+((tile&254)<<4)+offset+(8 if offset>=8 else 0)
                     if height==16 else (tile<<4)+offset)
            for a in (address,address+8):
                t=trigger(a)
                if t is not None:
                    if a&4096:high=t
                    else:low=t
        if height==16 and len(indices)<8:high=1
    stale=[]
    for frame in range(frames):
        output=bytearray();backgrounds=[];observations=[];sprite_events=[]
        for i in range(2,34):
            tile,_=fetch(0,i);t=trigger(0x1000+tile*16+8)
            if t is not None:high=t
        stale_sprite_phase([] if prerender_dummy_override else stale)
        for y in range(240):
            before=low|(high<<1)
            sprites=[]
            selected=selected_sprites(oam,y,height) if y else []
            for index in selected:
                sy,tile,attr,x=oam[index*4:index*4+4];row=y-sy-1
                if attr&128:row=height-1-row
                table=bool(tile&1) if height==16 else False
                number=(tile&254)+row//8 if height==16 else tile
                bank=(f['high_fe'] if high else 0) if table else (f['low_fe'] if low else 5)
                pixels=pattern(bank,number,row&7)
                sprites.append((index,x,attr,pixels))
                address=(4096 if table else 0)+number*16+(row&7)+8;t=trigger(address)
                if t is not None:
                    sprite_events.append((y,index,address,t))
                    if table:high=t
                    else:low=t
            if y and height==16 and len(selected)<8:
                high=1
            if y and sprite_transfer is not None:
                assert sprite_transfer(oam,y,height,before)==low|(high<<1),('native sprite transfer',y)
            initial=high;bgkey=(y,initial)
            if bgkey in background_rows:
                pixels,high,starts=background_rows[bgkey]
            else:
                pixels=bytearray();starts=[]
                for i in range(34):
                    starts.append(high);tile,p=fetch(y,i)
                    pixels.extend(p*4+v if v else 0 for v in pattern(f['high_fe'] if high else 0,tile,y&7))
                    t=trigger(4096+tile*16+(y&7)+8)
                    if t is not None:high=t
                fine=scroll(y)&7
                pixels=bytes(pixels[fine:fine+256]);background_rows[bgkey]=(pixels,high,starts)
            observations.append((initial,tuple(starts),high));backgrounds.append(pixels)
            line=bytearray(palette[v] if mask&8 else palette[0] for v in pixels)
            if mask&16:
                owned=bytearray(256)
                for index,x,attr,values in sprites:
                    for dx in range(8):
                        at=x+dx;value=values[7-dx if attr&64 else dx]
                        if at>=256 or not value or owned[at]:continue
                        owned[at]=1
                        if not(attr&32 and pixels[at]&3 and mask&8):line[at]=palette[16+(attr&3)*4+value]
            output+=line
        # Visible line239 also fetches the sprites selected for line240 and
        # two background tiles. The latter wrap vertical mirroring to row0.
        stale=selected_sprites(oam,240,height)
        before=low|(high<<1)
        for index in stale:
            sy,tile,attr,_=oam[index*4:index*4+4];row=240-sy-1
            if attr&128:row=height-1-row
            address=(((tile&1)<<12)+((tile&254)<<4)+(row//8)*16+(row&7)
                     if height==16 else tile*16+row)
            t=trigger(address+8)
            if t is not None:
                if address&4096:high=t
                else:low=t
        if height==16 and len(stale)<8:high=1
        if sprite_transfer is not None:
            assert sprite_transfer(oam,240,height,before)==low|(high<<1),('native sprite transfer',240)
        for i in range(2):
            tile,_=fetch(0,i);t=trigger(4096+tile*16+8)
            if t is not None:high=t
    return bytes(output),dict(background=backgrounds,background_latches=observations,sprite_events=sprite_events,
                             prerender_dummy_override=prerender_dummy_override)
