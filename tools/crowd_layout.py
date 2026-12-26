"""Build-time invariants for the shipping crowd renderer's fixed memory map."""
import struct

def require(condition,message):
    if not condition:raise ValueError(message)

def validate_link(symbols,storage_bytes):
    at=lambda name:symbols[name]&65535
    storage=at('po_storage');lookup=(storage+255)&0xff00
    require(32<=(storage&255)<=64,'po_storage must begin at page offset 32..64 for the crowd scratch layout')
    require(storage_bytes>=620,'po_storage must include all crowd and HUD-cache bytes')
    require(at('po_ring_lookup')==lookup,'po_ring_lookup must be the next page boundary within po_storage')
    require(at('po_palette')==0x100 and at('po_commands')==0x200,'Fixed raster palette/command pages moved')
    require(at('po_crowd_front')==storage+536,'Crowd front-buffer alias moved')
    require(at('po_window')==at('po_lines')+265,'Resident inflater window alias moved')
    return dict(storage=storage,storage_bytes=storage_bytes,page_offset=storage&255,ring_lookup=lookup)

def validate_fight(match,pf):
    require(pf[:4]==b'PFA4' and len(pf)%512==0,'Invalid aligned fight resource')
    require(struct.unpack_from('<I',pf,4)[0]==len(pf),'Fight resource size differs from its header')
    ring,common=struct.unpack_from('<II',pf,40)
    require(65536<=ring<common<131072,f'Fight {match}: ring and common sources must both remain in SPI bank 1')
    offset=ring-32768
    require(offset+4<=len(pf),f'Fight {match}: ring header lies outside the resource')
    size,blocks=struct.unpack_from('<HH',pf,offset)
    require(size>4 and ring+size==common,f'Fight {match}: compressed ring does not end at the common source')
    require(blocks==28 and common+blocks*256<=131072,f'Fight {match}: expanded ring must fit in SPI bank 1')
    return dict(match=match,ring_source=ring,common_source=common,ring_blocks=blocks,source_bank=1,destination_bank=1)
