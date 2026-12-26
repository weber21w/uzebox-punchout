#!/usr/bin/env python3
"""Run the exact matcher epoch/malformed suite against allocated FG64 images."""
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def main():
    base=ROOT/'tools/test_native_foreground_matcher_faults.py';source=base.read_text()
    def replace(old,new):
        nonlocal source
        assert source.count(old)==1,old
        source=source.replace(old,new)
    replace("elf=a.matcher/'vector.elf'", "elf=a.matcher/'rows.elf'")
    replace("a.matcher/'vector.bin'", "a.matcher/'rows.bin'")
    replace("call('PO_NativeForegroundIndex_Init'", "call('PO_NativeForegroundFixed_Init'")
    replace("'PO_NativeForegroundVector_FindReference'", "'PO_NativeForegroundFixed_FindReference'")
    replace("payload=encode_vector([(1,0)]*8,7);image[address+vector]=len(payload)\n    image[address+vector+1:address+vector+1+len(payload)]=payload", "payload=bytes((255,))+b''.join(struct.pack('<HB',1,0) for _ in range(8))\n    image[address+vector:address+vector+len(payload)]=payload")
    replace("address,vector+1+len(payload),1,entry", "address,vector+len(payload),1,entry")
    replace("    cases=[];differentials=0;", """    malformed_headers=0
    for match,image,q,saved in fixtures[:3]:
        address=int.from_bytes(saved[:4],'little')
        for at,raw in ((31264,b'FG62'),(31269,b'\\0'),(address,b'FG62'),(address+22,b'\\1'),
                       (address+23,b'\\1'),(address+8,b'\\3\\0'),(address+18,b'\\0\\0'),
                       (address+16,b'\\0\\0'),(address+14,(int.from_bytes(saved[10:12],'little')+1).to_bytes(2,'little'))):
            changed=bytearray(image);changed[at:at+len(raw)]=raw
            mem[state:state+22]=bytes((165,))*22;mem[epoch]=77
            bus=CacheSPI(changed,mem)
            assert not call('PO_NativeForegroundFixed_Init',{24:state&255,25:state>>8,22:match},bus)[0]
            assert bytes(mem[state:state+22])==bytes((165,))*22
            malformed_headers+=1
    cases=[];differentials=0;""")
    replace("logical_epoch_faults_not_real_preempting_ISR=True", "logical_epoch_faults_not_real_preempting_ISR=True,malformed_header_rejections=malformed_headers,format='FG64'")
    replace("for p,h in bindings.items():assert", "for p in (ROOT/'tools/test_native_foreground_fixed_faults.py',ROOT/'tools/test_native_foreground_matcher_faults.py',ROOT/'src/PunchOutNativeForegroundFixed.c',ROOT/'src/PunchOutNativeForegroundFixedReference.c',ROOT/'src/NativeForegroundFixedDecode.s',ROOT/'src/PunchOutNativeForegroundFixed.h'):bind(p)\n    for p,h in bindings.items():assert")
    exec(compile(source,str(base),'exec'),dict(__name__='__main__',__file__=str(base)))

if __name__=='__main__':main()
