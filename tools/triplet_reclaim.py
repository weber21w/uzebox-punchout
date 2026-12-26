"""Derive dead legacy ranges without moving any live fight asset."""
import struct


def dead_ranges(image):
    assert len(image)==131072 and image[32768:32772]==b'PFT3'
    # The linked Mac row descriptors have three planes after 137 headers.
    # Inspect every header, including contained/overlapping descriptor runs.
    metadata_bytes=137*4;planes=3738;mac_end=metadata_bytes+3*planes
    for i in range(137):
        at,origin,height=struct.unpack_from('<HBB',image,i*4)
        assert metadata_bytes<=at and at+height<=metadata_bytes+planes
    effects_end=12288+46*4;effects=[]
    for channel,limit in ((0,24),(1,21)):
        for effect in range(1,limit+1):
            at,frames,mask=struct.unpack_from('<HBB',image,12288+(effect+channel*24)*4)
            assert frames and mask and not mask&~15
            if channel:assert not mask&~6
            length=frames*sum(n for bit,n in enumerate((4,4,3,3)) if mask>>bit&1)
            start=12288+at;end=start+length
            assert 12288+46*4<=start<end<=19024
            effects.append((start,end));effects_end=max(effects_end,end)
    # Keep two lookahead bytes after each last live transfer. SPI devices
    # may fetch these while the CPU consumes the final requested byte.
    ranges=[dict(name='mac_descriptor_padding',address=mac_end+2,bytes=12288-mac_end-2),
        dict(name='legacy_announcements_and_effect_padding',address=effects_end+2,bytes=23024-effects_end-2),
        dict(name='pcm_tail_padding',address=23762,bytes=24576-23762),
        # Address setup and the final dummy transfer prefetch two bytes past
        # the HUD. Retain both although neither reaches VIDEO_PORT.
        dict(name='unused_ring_rows',address=65536+1282,bytes=2558)]
    for region in ranges:
        lo,hi=region['address'],region['address']+region['bytes']
        assert lo<hi and not any(lo<end and hi>start for start,end in effects)
        assert not(lo<23760 and hi>23024)
        assert not(lo<mac_end and hi>0)
    return ranges
