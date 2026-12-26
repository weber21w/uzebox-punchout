"""Protect hand-timed AVR object code before relaxing compiler-generated code.

For this 64-KiB target a CALL/JMP's upper address bits are always zero. Move
its relocation to the low operand word (R_AVR_16_PM), retaining the original
four-byte instruction and its cycles. Resolve relative branches within their
own section so the linker cannot fold RCALL/RET pairs. Cross-section relative
branches are rejected: silently changing their timing would be unsafe.
"""
import struct
from pathlib import Path


def freeze(source, target):
    data=bytearray(Path(source).read_bytes())
    assert data[:7]==b'\x7fELF\x01\x01\x01'
    header=struct.unpack_from('<16sHHIIIIIHHHHHH',data)
    assert header[1:3]==(1,83), 'Expected AVR relocatable object'
    sections=[struct.unpack_from('<IIIIIIIIII',data,header[6]+i*header[11]) for i in range(header[12])]
    counts=dict(long_transfers=0,local_relative=0)
    for rel in sections:
        if rel[1]!=4:continue
        dest=sections[rel[7]];syms=sections[rel[6]]
        if not dest[2]&4:continue
        for at in range(rel[4],rel[4]+rel[5],rel[9]):
            offset,info,addend=struct.unpack_from('<IIi',data,at)
            typ=info&255;symbol=info>>8
            if typ not in (2,3,18):continue
            op_at=dest[4]+offset;opcode=struct.unpack_from('<H',data,op_at)[0]
            if typ==18:
                assert opcode in (0x940c,0x940e),(source,offset,hex(opcode))
                assert struct.unpack_from('<H',data,op_at+2)[0]==0
                struct.pack_into('<IIi',data,at,offset+2,(symbol<<8)|5,addend)
                counts['long_transfers']+=1
                continue
            _,value,_,_,_,section=struct.unpack_from('<IIIBBH',data,syms[4]+symbol*syms[9])
            assert section==rel[7],('Cross-section relative branch',source,offset,section,rel[7])
            delta=value+addend-offset-2;assert not delta&1
            words=delta//2
            if typ==2:
                assert -64<=words<64
                opcode=(opcode&~0x3f8)|((words&127)<<3)
            else:
                assert -2048<=words<2048
                opcode=(opcode&0xf000)|(words&4095)
            struct.pack_into('<H',data,op_at,opcode)
            struct.pack_into('<I',data,at+4,symbol<<8) # R_AVR_NONE
            counts['local_relative']+=1
    Path(target).write_bytes(data)
    return counts
