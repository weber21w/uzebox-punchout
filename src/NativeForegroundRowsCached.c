/* FC67 exact input cache. Select INSTEAD OF PunchOutNativeForegroundRows.c.
 * The432-byte table persists in private pose scratch; no raster reads it.
 * All users of that scratch must use this entry or invalidate FC67 first.
 * The249-byte snapshot is244 contributing OAM bytes plus height/low/high/
 * match/scroll. OAM0..11 and source.y do not enter the foreground resolver.
 * Immutable image/directory and working OAM must remain stable throughout.
 * New match/image requires asset reload. No static SRAM is allocated.
 */
#define PO_NativeForegroundRows_Fill PO_NativeForegroundRows_FillUncached
#include "PunchOutNativeForegroundRows.c"
#undef PO_NativeForegroundRows_Fill

#define CACHE_DIRECTORY (PO_T3_EXTRA+76UL)
#define SNAPSHOT_INLINE (PO_T3_EXTRA+88UL)
#define CACHE_VALID (PO_T3_EXTRA+86UL)
extern u8 PO_NativeForegroundCache_Check(const PO_NativeRowSource*,u16,const u8*,u8);

/* FC67 is emitted only by the source-bound allocator. Check mutable/index/
 * packet/NR52 overlaps as well as pointer/range fields before any write.
 * The allocator additionally proves disjointness from every immutable region.
 */
static u8 cache_setup(PO_NativeForegroundIndex *s,u8 *w,PO_NativeForegroundRows *f,u32 *tail,u8 *valid){
    if(!staging(s,w,f) || !io(s,f->epoch,CACHE_DIRECTORY,w,12,0))return 0;
    if(word(w)!=0x4346 || word(w+2)!=0x3736 || w[4]!=s->match || w[5]!=1 || w[9] || w[10]>1 || w[11])
        return fail(s,PO_FOREGROUND_INDEX_FORMAT);
    *tail=triple(w+6);*valid=w[10];
    if(!range(*tail,49) || overlap(*tail,49,PO_T3_EXTRA,512) || overlap(*tail,49,PO_T3_HEADER,512) ||
       overlap(*tail,49,PO_T3_CROWD_CACHE,5632) || overlap(*tail,49,s->address,s->size))return fail(s,PO_FOREGROUND_INDEX_FORMAT);
    for(u8 i=0;i<5;++i)if(overlap(*tail,49,address(w+KEY_AT,i),region(i)))return fail(s,PO_FOREGROUND_INDEX_FORMAT);
    if(overlap(*tail,49,triple(w+64+10),word(w+64+4)))return fail(s,PO_FOREGROUND_INDEX_FORMAT);
    if(!io(s,f->epoch,PO_T3_EXTRA+48UL,w+80,28,0))return 0;
    if(word(w+80)!=0x5044 || word(w+82)!=0x3636 || w[84]!=s->match || w[85]!=144 || w[86]!=22 || w[87]!=1 ||
       overlap(*tail,49,triple(w+94),3168) || overlap(*tail,49,triple(w+97),288))return fail(s,PO_FOREGROUND_INDEX_FORMAT);
    if(!io(s,f->epoch,PO_T3_EXTRA+398UL,w+112,39,0))return 0;
    if(word(w+112)!=0x524e || word(w+114)!=0x3235 || word(w+116)!=704 || !w[118] || w[118]>6)
        return fail(s,PO_FOREGROUND_INDEX_FORMAT);
    for(u8 i=0;i<w[118];++i){const u8 *p=w+121+i*5;
        if(overlap(*tail,49,triple(p),word(p+3)))return fail(s,PO_FOREGROUND_INDEX_FORMAT);}
    return 1;
}
static u32 snapshot_at(u32 tail,u16 offset){return offset<200?SNAPSHOT_INLINE+offset:tail+offset-200;}
static u8 count(u16 offset){u16 remaining=offset<200?200-offset:249-offset;return remaining>32?32:remaining;}
static u8 snapshot_byte(const PO_NativeRowSource *source,u16 offset){
    return offset<244?source->oam[12+offset]:(&source->height)[offset-244];
}
u8 PO_NativeForegroundRows_Fill(PO_NativeForegroundIndex *s,const PO_NativeRowSource *source,
    u8 *work,u16 capacity,PO_NativeForegroundRows *f){
    if(!f)return 0;f->valid=0;
    if(!s || !source || !source->oam || !work || capacity<PO_NATIVE_FOREGROUND_ROWS_WORK_BYTES ||
       !s->rows || !s->groups || source->match!=s->match ||
       (s->error && s->error!=PO_FOREGROUND_INDEX_INTERRUPTED))return 0;
    f->epoch=PO_NativeSourceCache_Epoch();s->error=0;
    u32 tail;u8 valid;
    if(!cache_setup(s,work,f,&tail,&valid))return 0;
    if(valid){
        u16 at=0;
        while(at<249){
            u8 n=count(at);
            if(!io(s,f->epoch,snapshot_at(tail,at),work,n,0))return 0;
            if(!PO_NativeForegroundCache_Check(source,at,work,n))break;
            at+=n;
        }
        if(at==249){if(!admitted(f->epoch))return fail(s,PO_FOREGROUND_INDEX_INTERRUPTED);f->valid=1;return 1;}
    }
    /* Invalidate BEFORE allowing even one byte of the table to change. A
     * failed resolver/transfer must never bless a partially replaced table. */
    work[0]=0;if(!io(s,f->epoch,CACHE_VALID,work,1,1))return 0;
    if(!PO_NativeForegroundRows_FillUncached(s,source,work,capacity,f))return 0;
    f->valid=0;
    for(u16 at=0;at<249;){
        u8 n=count(at);
        for(u8 i=0;i<n;++i)work[i]=snapshot_byte(source,at+i);
        if(!io(s,f->epoch,snapshot_at(tail,at),work,n,1))return 0;
        at+=n;
    }
    work[0]=1;if(!io(s,f->epoch,CACHE_VALID,work,1,1))return 0;
    f->valid=1;return 1;
}
