"""Lossless bounded-parent programs for native opponent row descriptors."""
import struct
from build_crowd_assets import descriptors as decode_descriptors


def patch(parent,target):
    dirty=[i for i,(x,y) in enumerate(zip(parent,target)) if x!=y]
    assert len(parent)==len(target)
    result=bytearray();index=0
    while index<len(dirty):
        first=dirty[index];last=first+1;index+=1
        while index<len(dirty) and dirty[index]-last<=3 and dirty[index]-first<255:
            last=dirty[index]+1;index+=1
        result+=struct.pack('<HB',first,last-first)+target[first:last]
    return bytes(result+b'\xff\xff\0')


def apply(parent,program):
    result=bytearray(parent);at=0
    while True:
        assert at+3<=len(program)
        offset,count=struct.unpack_from('<HB',program,at);at+=3
        if offset==65535:
            assert not count and at==len(program);return bytes(result)
        assert count and offset+count<=len(result) and at+count<=len(program)
        result[offset:offset+count]=program[at:at+count];at+=count


def choose(commands,full,max_depth=3):
    result=[]
    for index,(raw,coded) in enumerate(zip(commands,full)):
        best=dict(parent=None,program=bytes(coded),depth=0)
        for parent in range(index):
            if result[parent]['depth']>=max_depth:continue
            candidate=patch(commands[parent],raw);depth=result[parent]['depth']+1
            if (len(candidate),depth)<(len(best['program']),best['depth']):
                best=dict(parent=parent,program=candidate,depth=depth)
        assert len(best['program'])<=448
        result.append(best)
    return result


def restore(programs,height):
    rows=[]
    for index,item in enumerate(programs):
        parent=item['parent']
        if parent is None:
            rows.append(bytes(v for row in decode_descriptors(item['program'],height) for v in row))
        else:
            assert parent<index;rows.append(apply(rows[parent],item['program']))
    return rows
