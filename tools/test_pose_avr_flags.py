#!/usr/bin/env python3
"""Branch checks for INC/DEC/ADIW/SBIW and MOVW flag preservation.

These flags control GCC's variable-shift loops in the native glyph selector.
Expected branches follow the AVR instruction equations, independently of run().
"""
from pose_avr_test_cpu import run


def main():
    checks=0
    for operation in ('inc','dec'):
        for value in range(256):
            result=(value+(1 if operation=='inc' else -1))&255
            n=bool(result&128);v=result==(128 if operation=='inc' else 127)
            for carry in (False,True):
                conditions=dict(breq=result==0,brne=result!=0,brmi=n,brpl=not n,
                                brlt=n^v,brge=not(n^v),brcs=carry,brcc=not carry)
                for move in (False,True):
                    for branch,taken in conditions.items():
                        # CP seeds carry, which INC/DEC and MOVW must preserve.
                        instructions=[('cp',['r22','r23'],2,None),
                                      (operation,['r18'],2,None)]
                        if move:instructions.append(('movw',['r30','r26'],2,None))
                        at=len(instructions)*2
                        instructions += [(branch,[],2,at+6),('ldi',['r24','0'],2,None),
                                         ('ret',[],2,None),('ldi',['r24','1'],2,None),
                                         ('ret',[],2,None)]
                        program={i*2:instruction for i,instruction in enumerate(instructions)}
                        actual,*_=run(program,0,bytearray(65536),0,0,0,0,
                                      registers={18:value,22:0 if carry else 1,23:1})
                        assert actual==taken,(operation,value,carry,move,branch,actual,taken)
                        checks+=1
    print('PASS AVR INC/DEC branches and MOVW flag preservation:',checks,'checks')
    # DS40002198C sections6.3/6.98: signed word comparisons must use the
    # mathematical signed result, independently of the emulator's N/V logic.
    # Exercise every immediate, sign/wrap boundaries, all word register pairs,
    # and both possible stale carry/sign flag seeds.
    word_checks=0;memory=bytearray(65536)
    values=sorted(set(range(65))|set(range(32704,32833))|set(range(65471,65536)))
    for operation in ('adiw','sbiw'):
        for immediate in range(64):
            for value in values:
                total=value+(immediate if operation=='adiw' else -immediate);result=total&65535
                signed=(value if value<32768 else value-65536)+(immediate if operation=='adiw' else -immediate)
                n=bool(result&32768);carry=total>65535 if operation=='adiw' else total<0
                conditions=dict(breq=result==0,brne=result!=0,brmi=n,brpl=not n,
                                brlt=signed<0,brge=signed>=0,brcs=carry,brcc=not carry)
                pair=24+2*((value+immediate)%4)
                for seed in (0,1):
                    for branch,taken in conditions.items():
                        instructions=[('cp',['r22','r23'],2,None),(operation,[f'r{pair}',str(immediate)],2,None),
                            ('movw',['r18','r20'],2,None),(branch,[],2,12),('ldi',['r24','0'],2,None),
                            ('ret',[],2,None),('ldi',['r24','1'],2,None),('ret',[],2,None)]
                        program={i*2:instruction for i,instruction in enumerate(instructions)}
                        actual,*_=run(program,0,memory,0,0,0,0,preserved_registers=(),
                            registers={22:seed,23:1-seed,pair:value&255,pair+1:value>>8})
                        assert actual==taken,(operation,value,immediate,seed,branch,actual,taken)
                        word_checks+=1
    print('PASS AVR ADIW/SBIW word branches and MOVW flag preservation:',word_checks,'checks')
    # Two Y-relative frames, GCC RCALL .+0 allocations, and an ordinary nested
    # RCALL. Locals deliberately overwrite the allocation's saved PC bytes.
    # An abstract push/pop stack cannot execute this sequence correctly.
    instructions=[('push',['r28']),('push',['r29']),('rcall',[],6),('push',['r1']),
        ('in',['r28','0x3d']),('in',['r29','0x3e']),('ldi',['r18','165']),
        ('std',['Y+1','r18']),('ldi',['r19','90']),('std',['Y+3','r19']),
        ('rcall',[],40),('ldd',['r24','Y+1']),('ldd',['r25','Y+3']),
        ('pop',['r0']),('pop',['r0']),('pop',['r0']),('pop',['r29']),('pop',['r28']),('ret',[]),
        ('nop',[]),('push',['r28']),('push',['r29']),('rcall',[],46),
        ('in',['r28','0x3d']),('in',['r29','0x3e']),('ldi',['r18','60']),
        ('std',['Y+1','r18']),('ldi',['r18','195']),('std',['Y+2','r18']),
        ('pop',['r0']),('pop',['r0']),('pop',['r29']),('pop',['r28']),('ret',[])]
    program={i*2:(op,args,2,target[0] if target else None) for i,(op,args,*target) in enumerate(instructions)}
    mem=bytearray(65536);mem[0x5d]=255;mem[0x5e]=16;final={}
    actual,*_=run(program,0,mem,0,0,0,0,hardware_stack=True,registers_out=final)
    assert actual==165 and final[25]==90 and mem[0x5d:0x5f]==bytes((255,16))
    assert mem[0x10f5:0x10f7]==bytes((60,195)) and mem[0x10f9:0x10fb]==bytes((0,11))
    print('PASS AVR physical stack, nested local frames, word return addresses')


if __name__=='__main__':main()
