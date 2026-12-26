"""Stabilize movie triplet codes while checking every native RGB pixel."""
from collections import Counter
import numpy as np


def normalize(frames):
    colors=[];weight=Counter();used=[]
    for due,pixels,palette in frames:
        table=[bytes((palette[i],palette[256+i],palette[512+i])) for i in range(256)]
        values,counts=np.unique(np.frombuffer(pixels,dtype=np.uint8),return_counts=True)
        used.append({table[int(v)] for v in values});colors.append(table)
        for value,count in zip(values,counts):weight[table[int(value)]]+=int(count)
    initial=sorted(used[0]);initial+=sorted(set(weight)-set(initial),key=lambda t:(-weight[t],t))[:256-len(initial)]
    slots=initial+[None]*(256-len(initial));result=[];replacements=0;rgb_pixels=0
    for index,((due,pixels,palette),table,wanted) in enumerate(zip(frames,colors,used)):
        protected=wanted|(used[index-1] if index else set())
        assert len(protected)<=256
        present={color:i for i,color in enumerate(slots) if color is not None}
        for color in sorted(wanted-set(present)):
            options=[i for i,old in enumerate(slots) if old not in protected]
            assert options
            slot=min(options,key=lambda i:(weight.get(slots[i],0),i));slots[slot]=color;replacements+=1
        present={color:i for i,color in enumerate(slots) if color is not None}
        lut=np.array([present.get(color,0) for color in table],dtype=np.uint8)
        codes=lut[np.frombuffer(pixels,dtype=np.uint8)]
        new_palette=bytes((slots[i][channel] if slots[i] is not None else 0) for channel in range(3) for i in range(256))
        old_rgb=np.frombuffer(palette,dtype=np.uint8).reshape(3,256)[:,np.frombuffer(pixels,dtype=np.uint8)]
        new_rgb=np.frombuffer(new_palette,dtype=np.uint8).reshape(3,256)[:,codes]
        assert np.array_equal(old_rgb,new_rgb),('RGB changed',index,due)
        rgb_pixels+=len(pixels)*3;result.append((due,codes.tobytes(),new_palette))
    return result,dict(stable_triplet_codes=True,global_rgb_triplets=len(weight),
        palette_replacements=replacements,native_rgb_pixels_checked=rgb_pixels)
