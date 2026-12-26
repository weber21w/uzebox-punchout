"""Map resident RGB codes back to native crowd-blend indices losslessly."""


def inverse_lut(fight):
    palette=fight[48:54];colors=set(palette)
    shift=next(s for s in range(3) if len({(c>>s)&63 for c in colors})==len(colors))
    inverse=bytearray([255])*64
    for i,c in enumerate(palette):
        key=(c>>shift)&63
        if inverse[key]==255:inverse[key]=i
    assert all(palette[inverse[(c>>shift)&63]]==c for c in colors)
    return bytes(inverse),shift


def indexed_lut(fight,tables):
    palette=fight[48:54];first=bytearray(256);third=bytearray(128);valid=[]
    for code in range(256):
        colors=[tables[k*256+code] for k in range(3)]
        available=all(value in palette for value in colors);valid.append(available)
        if not available:continue  # Font-only or unused codes never enter the crowd.
        a,b,c=(palette.index(value) for value in colors)
        first[code]=(a<<4)|b;third[code>>1]|=c<<(4*(code&1))
    assert first[0]==third[0]&15==0
    return bytes(first+third),tuple(valid)


def expand(source,lut,last):
    assert len(source)==22 and len(lut)==384 and 0<=last<16
    pixels=[]
    for code in source[:21]:
        pair=lut[code];third=(lut[256+(code>>1)]>>(4*(code&1)))&15
        pixels.extend((pair>>4,pair&15,third))
    pixels.append(last)
    return bytes((pixels[i]<<4)|pixels[i+1] for i in range(0,64,2))
