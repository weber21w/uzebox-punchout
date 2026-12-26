/* Shared exact catalog parser. The including unit supplies reader/name/limit. */
static u16 word(u16 at){
    u16 value=GLYPH_READ(at);
    return value|((u16)GLYPH_READ(at+1)<<8);
}
static u8 bits(u8 value){
    value-=((value>>1)&0x55);
    value=(value&0x33)+((value>>2)&0x33);
    return (value+(value>>4))&15;
}
GLYPH_LINKAGE u16 GLYPH_SELECTOR(PO_NativeGlyph *g){
    if(!g || !g->tiles || !g->palettes || g->count>17 || g->bank>3 || g->high>1 || g->actor>1)
        return PO_NATIVE_GLYPH_UNKNOWN;
    u8 first=0,last=g->count,high=g->high;
    while(first<last && g->tiles[first]>=253){
        if(g->tiles[first]==253)high=0;
        if(g->tiles[first]==254)high=1;
        ++first;
    }
    g->first=first;
    while(last>first && g->tiles[last-1]>=253)--last;
    if(first==last)return 0;
    u8 count=last-first,palette=g->palettes[first],uniform=1;
    if(palette>3)return PO_NATIVE_GLYPH_UNKNOWN;
    for(u8 i=first;i<last;++i){
        if(g->palettes[i]>3)return PO_NATIVE_GLYPH_UNKNOWN;
        if(g->palettes[i]!=palette)uniform=0;
    }
    u8 flags=uniform?128|(palette<<2):0;
    u16 group=word(2+(g->actor*8+g->bank*2+high)*2);
    if(!group || group>=GLYPH_LIMIT)return PO_NATIVE_GLYPH_UNKNOWN;
    u8 minimum=GLYPH_READ(group),maximum=GLYPH_READ(group+1);
    u8 tile=g->tiles[first];
    if(tile<minimum || tile>maximum)return PO_NATIVE_GLYPH_UNKNOWN;
    u8 range=maximum-minimum,index=tile-minimum,bytes=(range+8)/8,bit=index&7;
    u8 mask=GLYPH_READ(group+2+(index>>3));
    if(!(mask&(1<<bit)))return PO_NATIVE_GLYPH_UNKNOWN;
    u8 rank=GLYPH_READ(group+2+bytes+(index>>3))+bits(mask&((1<<bit)-1));
    u16 entry=group+2+(u16)bytes*2+(u16)rank*4;
    u16 at=word(entry),id=word(entry+2);
    if(at>=GLYPH_LIMIT || !id || id>512)return PO_NATIVE_GLYPH_UNKNOWN;
    u8 variants=GLYPH_READ(at++);
    for(u8 variant=0;variant<variants;++variant){
        u8 stored_flags=GLYPH_READ(at++),n=GLYPH_READ(at++);
        if(!n || n>17)return PO_NATIVE_GLYPH_UNKNOWN;
        u8 packed=stored_flags&128?0:(n+3)/4;
        u8 size=packed+n-1,equal=flags==stored_flags && count==n;
        for(u8 i=0;i<size && equal;++i){
            u8 value;
            if(i<packed){
                value=0;u8 start=i*4;
                for(u8 j=0;j<4 && start+j<count;++j)value|=g->palettes[first+start+j]<<(j*2);
            }else value=g->tiles[first+1+i-packed];
            if(GLYPH_READ(at+i)!=value)equal=0;
        }
        if(equal)return id+variant;
        at+=size;
    }
    return PO_NATIVE_GLYPH_UNKNOWN;
}
