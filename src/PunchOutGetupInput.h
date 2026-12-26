#pragma once
#include <uzebox.h>

/* Compact native recovery input rules.
 * Caller owns the referee gate/queue, refill lookup and animation submission.
 * remaining includes the original $03C3 pending-pose bit. */
typedef struct { u8 remaining, decay, pose; } PO_GetupInput;
#define PO_GETUP_INPUT_DRAW 1
#define PO_GETUP_INPUT_REFILL 2


/* ROM $B457-$B52D. Keep the pending branch ahead of input consumption:
 * retrying a pose does not accept a new press or advance the decay timer. */
static inline u8 PO_GetupInput_Frame(PO_GetupInput *s, u8 *zero, u8 period)
{
    u8 result=0;
    if(!zero[0xCF])return 0;
    if(s->remaining&128)s->remaining&=127;
    else {
        if(!s->remaining)return 0;
        if((zero[0xD5]|zero[0xD7])&128){
            zero[0xD5]&=127;zero[0xD7]&=127;
            if(!--s->remaining)result=PO_GETUP_INPUT_REFILL;
            s->pose=s->remaining>=5?0x3A:0x48-s->remaining;
        } else if(s->remaining>=5){
            if(zero[0xD4] || zero[0xD6] || s->pose!=0x3A)return 0;
            s->pose=0x43;
        } else {
            if(--s->decay)return 0;
            s->decay=period;
            ++s->remaining;
            s->pose=0x48-s->remaining;
        }
    }
    if(zero[0x60])s->remaining|=128;
    else result|=PO_GETUP_INPUT_DRAW;
    return result;
}
