"""Wire the hybrid pixel body into the existing isolated native ISR sources.

No playable target is selected. Caller must provide a ten-byte command table,
full22-byte row80 seed, field-stable initial trim and erase-gap bytes, immutable
literal sources, a complete expansion cache, and an atomic publication scheme.
"""
from native_mac_video import sources as base_sources
from native_direct_masked import hybrid,masks


def sources(video,mixer):
    video,_,mixer,old_plan=base_sources(video,mixer)
    code,plan=hybrid();assert code[-1]==' ret';code.pop()
    # Keep the loop head between the two bodies so all backward RJMPs stay
    # inside their4KiB range. SBRs+RJMP/NOP keeps the same3-clock dispatch.
    split=code.index('.Lhybrid_full:')
    fast=['.Lhybrid_fast:',*code[7:split]]
    packed='\n'.join(['.global hybrid_test','hybrid_test:',' out SPDR,r23',
        ' sbrs r8,7',' rjmp .Lhybrid_fast',' nop',*code[split+1:]])+'\n'
    def io(source):
        source=source.replace('KOFLAG','po_triplet_meta+1').replace('META','po_triplet_meta')
        source=source.replace('SPDR','_SFR_IO_ADDR(SPDR)').replace('PORTA','_SFR_IO_ADDR(PORTA)')
        for i in range(3):source=source.replace('GPIOR'+str(i),f'_SFR_IO_ADDR(GPIOR{i})')
        return source.replace('VIDEO','VIDEO_PORT')
    packed=io(packed);fast=io('\n'.join(fast)+'\n')
    old_swap=' movw r22,r12\n movw r12,r4\n movw r4,r22'
    assert video.count(old_swap)==1
    video=video.replace(old_swap,' in r2,_SFR_IO_ADDR(SPDR)\n movw r12,r4\n movw r4,r0')
    top=' CROWD_BODY_PALETTE\n WAIT r19,2\n lds r16,po_mac_color'
    assert video.count(top)==1
    video=video.replace(top,' CROWD_BODY_PALETTE\n lds r2,po_native_initial_trim')
    # The far top-done jump adds2 clocks only on the last upper row. Loading
    # black during the hidden wait removes those2 clocks from top-done.
    marker=' cpi r20,80\n breq .Ltopdone\n cpi r20,48'
    assert video.count(marker)==1
    video=video.replace(marker,' cpi r20,80\n brne .Lhybrid_upper_more\n jmp .Ltopdone\n.Lhybrid_upper_more:\n cpi r20,48')
    assert video.count(' WAIT r19,92\n')==1
    video=video.replace(' WAIT r19,92\n',' WAIT r19,91\n')
    marker=' WAIT r19,16\n rjmp .Ltop\n.Ltopdone:'
    assert video.count(marker)==1
    video=video.replace(marker,' WAIT r19,15\n rjmp .Ltop\n'+fast+'\n.Ltopdone:')
    marker=' WAIT r19,488\n';assert video.count(marker)==1
    video=video.replace(marker,' lds r16,po_mac_color\n WAIT r19,486\n')
    assert video.count('lo8(-1359)')==1 and video.count('hi8(-1359)')==1
    video=video.replace('lo8(-1359)','lo8(-1510)').replace('hi8(-1359)','hi8(-1510)')
    table=masks();video+='\n.balign 256\n.global po_native_masks\npo_native_masks:\n'
    for at in range(0,len(table),16):video+='.byte '+','.join(map(str,table[at:at+16]))+'\n'
    # Native A224 is outside the visible body. The publisher must use this
    # blank for that terminal draw; other empty actor rows can use it too.
    # A17-clock lead-in covers even a receive launched at the body boundary.
    video+='\n.global po_native_blank\npo_native_blank:\n WAIT r21,17\n sbi _SFR_IO_ADDR(PORTA),4\n WAIT r21,54\n ret\n'
    assert mixer.count(' ldi r23,9\n')==1;mixer=mixer.replace(' ldi r23,9\n',' ldi r23,10\n')
    begin=mixer.index('po_body_sound:');prefix,body=mixer[:begin],mixer[begin:]
    old=' APU_WAIT_CYCLES 5\n';assert body.count(old)==1
    body=body.replace(old,' mov ZL,r2\n ldi ZH,hi8(po_native_masks)\n lpm r6,Z\n',1)
    old=' bld r23,0\n APU_WAIT_CYCLES 8'
    assert body.count(old)==1
    body=body.replace(old,' bld r23,0\n inc ZH\n lpm r7,Z\n inc ZH\n lpm r8,Z',1)
    old=' APU_WAIT_CYCLES 3\n';assert body.count(old)==1
    body=body.replace(old,' lds r0,po_native_erase_gap\n out _SFR_IO_ADDR(GPIOR2),r0\n',1)
    return video,packed,prefix+body,dict(old_plan,hybrid=plan,command_stride=10,
        record_format='OP(i),A(i-1),B(i-1),trim(i)',masked_source_bytes=19,full_source_bytes=22,
        pending_trim_across_font=True,old_line_base_in_r0_r1=True,
        initial_trim_is_front_metadata=True,extra_field_bytes=2,
        terminal_blank_required='po_native_blank',terminal_blank_clocks=77,
        complete_ISR_timing_verified=False,runtime_integrated=False)
