"""Assign staged palette slots to minimize changed entrance pixel codes."""
import numpy as np


def assignment(cost):
    """Rectangular Hungarian assignment; each color gets one distinct slot."""
    n,m=cost.shape;assert n<=m
    u=np.zeros(n+1,dtype=np.int64);v=np.zeros(m+1,dtype=np.int64)
    p=np.zeros(m+1,dtype=np.int64);way=np.zeros(m+1,dtype=np.int64)
    infinity=1<<60
    for i in range(1,n+1):
        p[0]=i;j0=0;minimum=np.full(m+1,infinity,dtype=np.int64);used=np.zeros(m+1,dtype=bool)
        while True:
            used[j0]=True;i0=p[j0];cur=cost[i0-1]-u[i0]-v[1:]
            better=(~used[1:])&(cur<minimum[1:]);indices=np.flatnonzero(better)+1
            minimum[indices]=cur[indices-1];way[indices]=j0
            masked=np.where(used,infinity,minimum);j1=int(np.argmin(masked));delta=minimum[j1]
            u[p[used]]+=delta;v[used]-=delta;minimum[~used]-=delta;j0=j1
            if not p[j0]:break
        while j0:
            j1=way[j0];p[j0]=p[j1];j0=j1
    result=np.empty(n,dtype=np.uint8)
    for j in range(1,m+1):
        if p[j]:result[p[j]-1]=j-1
    assert len(set(map(int,result)))==n
    return result


def normalize(frames):
    slots=np.full(256,-1,dtype=np.int64);previous=None;result=[];changed=pal_changes=0
    for due,pixels,palette in frames:
        native=np.frombuffer(palette,dtype=np.uint8).reshape(3,256)[:,np.frombuffer(pixels,dtype=np.uint8)]
        packed=native[0].astype(np.int64)|(native[1].astype(np.int64)<<8)|(native[2].astype(np.int64)<<16)
        colors,inverse=np.unique(packed,return_inverse=True)
        if previous is None:indices=np.arange(len(colors),dtype=np.uint8)
        else:
            counts=np.bincount(inverse*256+previous,minlength=len(colors)*256).reshape(len(colors),256)
            scores=counts*1024+(colors[:,None]==slots[None,:])
            indices=assignment(-scores)
        before=slots.copy();slots[indices]=colors;codes=indices[inverse]
        pal=bytes((int(value)>>shift)&255 if value>=0 else 0 for shift in (0,8,16) for value in slots)
        actual=np.frombuffer(pal,dtype=np.uint8).reshape(3,256)[:,codes]
        assert np.array_equal(native,actual),('RGB changed',due)
        if previous is not None:changed+=int(np.count_nonzero(codes!=previous));pal_changes+=int(np.count_nonzero(slots!=before))
        previous=codes;result.append((due,codes.tobytes(),pal))
    return result,dict(palette_at_commit=True,minimum_change_palette_assignment=True,
        native_rgb_pixels_checked=len(frames)*15360*3,changed_pixel_codes=changed,palette_slot_changes=pal_changes)
