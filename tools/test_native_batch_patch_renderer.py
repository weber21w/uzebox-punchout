#!/usr/bin/env python3
"""Check batched temporal records against the original complete producer."""
import test_native_reused_renderer as base
def main():
    checks=base.CHECKS
    old="            else:assert ncommand==dirty*9 and len(observed)==dirty,(label,'partial rows',ncommand,dirty,len(observed))"
    assert checks.count(old)==1
    checks=checks.replace(old,"""            else:
                runs=sum(bool(mask[i>>3]&(1<<(i&7))) and (not i or not mask[(i-1)>>3]&(1<<((i-1)&7))) for i in range(144))
                assert ncommand==dirty*10-runs and len(observed)==dirty,(label,'partial rows',ncommand,dirty,len(observed))""")
    old="""                addresses=[]
                for i in range(144):
                    if mask[i>>3]&(1<<(i&7)):addresses+=list(range(command+(i-1 if i else 151)*10,command+(i-1 if i else 151)*10+3))+list(range(command+i*10+3,command+i*10+9))"""
    assert checks.count(old)==1
    checks=checks.replace(old,"""                addresses=[];i=0
                while i<144:
                    if not mask[i>>3]&(1<<(i&7)):i+=1;continue
                    start=i
                    while i+1<144 and mask[(i+1)>>3]&(1<<((i+1)&7)):i+=1
                    addresses+=list(range(command+(start-1 if start else 151)*10,command+(start-1 if start else 151)*10+3))
                    addresses+=list(range(command+start*10,command+i*10))
                    addresses+=list(range(command+i*10+3,command+i*10+9));i+=1""")
    needle='        saved=(bytes(mem),bytes(bus.image));restore(*ready)';assert checks.count(needle)==1
    checks=checks.replace(needle,"        bind(ROOT/'tools/test_native_batch_patch_renderer.py')\n"+needle)
    base.CHECKS=checks
    base.main()
if __name__=='__main__':main()
