"""Integrate the dual-actor prefetch into an isolated complete fight raster.

Records are OP(i), A(i-1), B(i-1). The current drawing pointers arrive during
the active line, after their source FIFO registers have become available.
The hidden seed needs only OP(80) pixels and the OP(81) descriptor.
"""
from functools import partial
from native_mac_dual import generate
from triplet_video import hidden_seed, read_commands, video_source, mixer_source


def dual_hidden_seed(restart):
    source=hidden_seed(restart)
    assert source.count('subi r24,lo8(-453)')==1
    source=source.replace('subi r24,lo8(-453)','subi r24,lo8(-1359)')
    source=source.replace('sbci r25,hi8(-453)','sbci r25,hi8(-1359)')
    previous=read_commands(2,[' sts po_triplet_meta+1,r20',
        ' sts po_triplet_meta+2,r20',' out _SFR_IO_ADDR(GPIOR2),r20'])
    assert source.count(previous)==1
    return source.replace(previous,'')


def sources(video,mixer,*,ko_strip=True):
    video,packed,plan=video_source(video,seed_builder=dual_hidden_seed,
        pixel_generator=partial(generate,ko_strip,clear_right=True))
    packed=packed.replace('KOFLAG','po_triplet_meta+1')
    mixer=mixer_source(mixer,command_stride=9,dual_actors=True)
    old=' movw ZL,r4\n adiw ZL,48'
    assert mixer.count(old)==1
    mixer=mixer.replace(old,' movw ZL,r4\n lds r20,po_triplet_meta+2\n add ZL,r20\n adc ZH,r3')
    # The extra two cursor clocks replace two wait clocks before the same
    # SPI/audio edges; no mixer, field or pixel period changes.
    start=mixer.index('po_body_sound:')
    prefix=mixer[:start];body=mixer[start:]
    assert ' APU_WAIT_CYCLES 10' in body
    mixer=prefix+body.replace(' APU_WAIT_CYCLES 10',' APU_WAIT_CYCLES 8',1)
    return video,packed,mixer,dict(plan,command_stride=9,
        record_format='OP(i), A(i-1), B(i-1)',direct_ko_strip=ko_strip,
        clears_native_right_edge=True,erase_band_selected_per_field=True,runtime_integrated=False)
