"""Native defensive Mac planes with five-bit origins in retired common data."""
import struct

POSES=(5,6,7,9,82,83,84)
DIRECTORY_BYTES=32


def packet(cartridge,address,symbols=None):
    from probe_128k_handoff_stream import opening_mac,mac_row_ids
    data=bytearray(DIRECTORY_BYTES)
    for pose in POSES:
        record=opening_mac(cartridge,11,pose);top,height=record[:2]
        index=pose-5 if pose<10 else pose-77
        struct.pack_into('<HBB',data,index*4,(address+len(data))&65535,top,height)
        planes=bytearray(record[2:2+2*height])
        if symbols is not None:
            for y,row in enumerate(mac_row_ids(height,pose)):
                word=symbols[f'po_mac_row_{row}']//2
                planes[y]=word&255;planes[height+y]=word>>8
        data.extend(planes)
        packed=0
        for y,origin in enumerate(record[2+2*height:]):
            assert 72<=origin<104
            packed|=(origin-72)<<(y*5)
        data.extend(packed.to_bytes((height*5+7)//8,'little'))
    assert len(data)==1094
    return bytes(data)
