#!/usr/bin/env python3
"""Extend paired ownership validation to all already-supported PT52 segments."""
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def generate():
    s=(ROOT/'src/PunchOutNativeSourcePair.c').read_text()
    start=s.index('    if(!io(&s,DIRECTORY+437,raw,15,0)')
    end=s.index('    if(!io(&s,DIRECTORY+398',start)
    s=s[:start]+'    if(!protected_packets(&s,at))return 0;\n'+s[end:]
    helper='''/* The caller initialized TR47; recheck PT52 continuity and every physical
 * segment against all mutable pair/command/staging regions before allowing
 * preparation. Both caches are covered. Logical neighbors overlap21 bytes.
 */
static __attribute__((noinline,section(".native_pair_segments"))) u8 protected_packets(PO_NativeSourcePair *s,const u32 *mutable){
    u8 raw[14];
    if(!io(s,DIRECTORY+437,raw,8,0) || word(raw)!=0x5450 || word(raw+2)!=0x3235 ||
       raw[7]!=s->cache.records->match || word(raw+4)!=s->cache.records->size ||
       raw[6]!=s->cache.records->segments || !raw[6] || raw[6]>5)return 0;
    u8 parts=raw[6];u16 total=word(raw+4),end=0;
    for(u8 part=0;part<parts;++part){
        if(!io(s,DIRECTORY+445+(u16)part*7,raw,7,0))return 0;
        u16 begin=word(raw),bytes=word(raw+5);u32 at=triple(raw+2);
        if((part?(end<21 || begin!=end-21):begin!=0) || !bytes || (parts>1 && bytes<22) ||
           begin>=total || bytes>total-begin || !range(at,bytes))return 0;
        for(u8 i=0;i<7;++i){u16 n=i<4?(i&1?288:3168):i<6?1520:448;
            if(overlap(mutable[i],n,at,bytes))return 0;}
        for(u8 prior=0;prior<part;++prior){
            if(!io(s,DIRECTORY+445+(u16)prior*7,raw+7,7,0))return 0;
            if(overlap(at,bytes,triple(raw+9),word(raw+12)))return 0;
        }
        end=begin+bytes;
    }
    return end==total;
}
'''
    anchor='u8 PO_NativeSourcePair_Init(';assert s.count(anchor)==1
    return s.replace(anchor,helper+'\n'+anchor)
if __name__=='__main__':
    import sys
    Path(sys.argv[1]).write_text(generate())
