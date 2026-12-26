"""Resolve all 145 defined Mac pose descriptors from the supplied ROM."""
import argparse
import hashlib
from pathlib import Path

def main():
    p=argparse.ArgumentParser();p.add_argument('--check',action='store_true');a=p.parse_args()
    root=Path(__file__).resolve().parents[1];rom=(root/'assets/punchout.nes').read_bytes()
    assert hashlib.sha256(rom).hexdigest()=='0435f6d9bcfeb474a592c3a950530a99c03a6f6cacff793dc88f822bb8cc6952'
    bank=rom[16+11*8192:16+12*8192]
    def rb(address):return bank[address-0x8000]
    def word(address):return rb(address)|(rb(address+1)<<8)
    data=bytearray()
    for pose in (*range(98),*range(0x80,0xAF)):
        pointer=word((0x88C4 if pose&0x80 else 0x8800)+((pose<<1)&255))
        destination=word(0x8A3F+rb(pointer))
        high=destination>>8;stream_high=rb(pointer+2)
        assert 0<=high-0x21<16 and 0<=stream_high-0x88<16
        data.extend((destination&255,rb(pointer+1),((high-0x21)<<4)|(stream_high-0x88)))
    text='/* Generated from bank $0B:$8280 descriptors; 98 normal + 47 alternate poses.\n * Per pose: destination low, stream low, (destination high-$21)<<4 |\n * (stream high-$88). Original addresses are restored before queuing. */\n'
    text+='static const u8 po_mac_pose_data[435] PROGMEM = {\n'
    text+='\n'.join(','.join(f'0x{x:02X}' for x in data[i:i+16])+',' for i in range(0,len(data),16))+'\n};\n'
    path=root/'src/PunchOutMacPoseData.h'
    if a.check:assert path.read_text()==text,'Stale pose descriptors'
    else:path.write_text(text)
    print('Mac pose descriptors: 145 poses, 435 bytes, source ROM verified')
if __name__=='__main__':main()
