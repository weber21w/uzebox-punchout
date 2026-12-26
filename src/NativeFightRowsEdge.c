/* Exact background edge inside the existing producer's validation/commit.
 * There is no second full row entry or duplicate per-row alias/admission pass.
 */
#include "NativeFightRows.h"
#include "NativeSoloMac.h"
#include "NativeFightEdge.h"
#include "NativeMapperBackground.h"

static inline __attribute__((always_inline)) u8 edge_row(
    const PO_NativeRowProgram *program,const PO_NativeRowView *view,
    u32 fallback_id,u8 fallback_x,PO_NativeDirectRow *to,
    const PO_NativeRowSource *source,u8 top){
    PO_NativeDirectRow row;
    if(!PO_NativeSoloMac_Row(program,view,fallback_id,fallback_x,&row))return 0;
    if(source->y<88){
        /* This band precedes both actor strips. Preserve a future nonblank
         * actor plan and a sprite touching buffer0..7 as unknown composition,
         * rather than overwriting them with background. Sources start at16.
         */
        if(row.a!=view->blank || row.b!=view->blank)return 0;
        const u8 *oam=source->oam+12;
        for(u8 i=3;i<64;++i,oam+=4){
            u16 start=(u16)oam[0]+1;
            if(oam[3]>8 && oam[3]<16 && source->y>=start && source->y-start<source->height)return 0;
        }
        u8 scroll=PO_NativeMapper_Viewport(source->oam,source->y,top,source->scroll);
        u8 high=PO_NativeMapper_LineHigh(source->oam,source->y,source->height,top,source->scroll);
        if(high>1)return 0;
        row.a=PO_NativeFightEdge_Select(source->match,source->y,scroll,high?source->high_fe:0);
        if(!row.a)return 0;
        row.ax=0;
    }
    *to=row;return 1;
}

#ifndef PO_NativeFightRows_Build
#define PO_NativeFightRows_Build PO_NativeFightRows_EdgeBuild
#endif
#define PO_NativeRowExtended_Find PO_NativeSoloMac_Find
#define PO_NativeRowPredict_DecodeStorage PO_NativeSoloMac_Decode
#define PO_NativeRow_Foreground PO_NativeSoloMac_Foreground
#define PO_NativeDirectCommands_Row(p,v,id,x,to) edge_row(p,v,id,x,to,source,top)
#include "NativeFightRows.c"
