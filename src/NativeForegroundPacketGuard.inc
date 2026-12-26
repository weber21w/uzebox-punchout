/* PT52 may contain1..5 physical segments with21-byte logical overlap. The
 * field's writable pose table and FC67 snapshot tail must miss EVERY physical
 * segment, not a fictitious contiguous span of the packet's logical size.
 * Helpers/types are supplied by the source-derived foreground row producer.
 */
static __attribute__((noinline)) u8 packet_safe(PO_NativeForegroundIndex *s,
    const u8 *raw,u32 target,u16 length){
    u16 size=word(raw+4),end=0;u8 count=raw[6];
    if(word(raw)!=0x5450 || word(raw+2)!=0x3235 || size<15 ||
       !count || count>5 || raw[7]!=s->match)return fail(s,PO_FOREGROUND_INDEX_FORMAT);
    const u8 *p=raw+8;
    for(u8 i=0;i<count;++i,p+=7){
        u16 begin=word(p),n=word(p+5);u32 at=triple(p+2);
        if((i?end<21 || begin!=end-21:begin!=0) || !n || (count>1 && n<22) ||
           begin>=size || n>size-begin || !range(at,n) ||
           overlap(target,length,at,n))return fail(s,PO_FOREGROUND_INDEX_FORMAT);
        end=begin+n;
    }
    return end==size?1:fail(s,PO_FOREGROUND_INDEX_FORMAT);
}
