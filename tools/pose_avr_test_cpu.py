"""Small instruction interpreter for linked pose-decoder regression tests.

Not an emulator for the game: unsupported instructions fail immediately.
Instruction addresses, branch targets and operands come from avr-objdump.
"""
import re,subprocess
from avr_tools import tool

def load(path):
    dis=subprocess.check_output([tool('avr-objdump'),'-d','-z',str(path)],text=True)
    program={};symbols={}
    nm=subprocess.check_output([tool('avr-nm'),'-n',str(path)],text=True)
    for line in nm.splitlines():
        p=line.split()
        if len(p)==3:symbols[p[2]]=int(p[0],16)
    for line in dis.splitlines():
        m=re.match(r'\s*([0-9a-f]+):\s+((?:[0-9a-f]{2}\s+)+)\s*([a-z]+)\s*(.*)',line)
        if not m:continue
        args=m[4].split(';')[0].strip().split(',')
        args=[v.strip() for v in args]
        target=re.search(r';\s*0x([0-9a-f]+)',m[4])
        program[int(m[1],16)]=(m[3],args,len(m[2].split()),int(target[1],16) if target else None)
    return program,symbols

def run(program,entry,mem,height,epoch,scratch,epoch_at,inject=None,registers=None,stop_pc=None,preserved_registers=None,registers_out=None,flash=None,call_hooks=None,io_read=None,io_write=None,max_steps=100000,instruction_hook=None,hardware_stack=False):
    r=[(i*19+7)&255 for i in range(32)];r[1]=0;r[24]=height;r[22]=epoch
    if registers:
        for regno,value in registers.items():r[regno]=value
    initial=r[:];pc=entry;cycles=0;c=z=t=s=negative=0;stack=[];calls=[];writes=[];reads=[];last_pc=0
    # Legacy fixtures use an abstract stack and sometimes have no valid SP.
    # Native C tests opt into physical AVR SRAM/word-addressed return frames,
    # including GCC's RCALL .+0 local allocation and Y-relative stack spills.
    initial_sp=mem[0x5d]|(mem[0x5e]<<8)
    def stack_pointer():return mem[0x5d]|(mem[0x5e]<<8)
    def set_sp(value):mem[0x5d]=value&255;mem[0x5e]=value>>8
    def push_byte(value):
        at=stack_pointer();assert 0x100<=at<len(mem),('Invalid stack write',hex(at))
        mem[at]=value;writes.append(at);set_sp(at-1)
    def pop_byte():
        at=stack_pointer()+1;assert 0x100<=at<len(mem),('Invalid stack read',hex(at))
        set_sp(at);reads.append(at);return mem[at]
    def push_return(address):
        word=address//2;push_byte(word&255);push_byte(word>>8)
    def pop_return():return ((pop_byte()<<8)|pop_byte())*2
    def reg(v):return int(v[1:])
    for step in range(max_steps):
        if pc==stop_pc:break
        if step==inject:
            mem[epoch_at]=(epoch+1)&255;mem[scratch:scratch+448]=bytes([40])*448
        if call_hooks and pc in call_hooks:
            call_hooks[pc](r,mem)
            if hardware_stack:
                assert stack_pointer()<initial_sp,'Hardware hook requires a normal CALL'
                pc=pop_return()
            else:
                assert calls,'Hardware hook requires a normal CALL'
                pc=calls.pop()
            cycles+=4
            continue
        if instruction_hook:instruction_hook(pc,cycles,r,mem)
        last_pc=pc;op,a,n,target=program[pc];pc+=n;cycles+=1
        if op=='ldi':r[reg(a[0])]=int(a[1],0)
        elif op=='mov':r[reg(a[0])]=r[reg(a[1])]
        elif op=='movw':d=reg(a[0]);source=reg(a[1]);r[d:d+2]=r[source:source+2]
        elif op in ('cp','cpc','cpi','sub','sbc','subi','sbci','add','adc'):
            d=reg(a[0]);v=r[d];q=int(a[1],0) if op in ('cpi','subi','sbci') else r[reg(a[1])]
            signed=(v if v<128 else v-256)+(1 if op in ('add','adc') else -1)*(q if q<128 else q-256)
            signed+=(c if op=='adc' else -c if op in ('cpc','sbc','sbci') else 0)
            q+=c if op in ('cpc','sbc','sbci','adc') else 0
            value=v+q if op in ('add','adc') else v-q
            c=int(value>255) if op in ('add','adc') else int(value<0)
            z=int((value&255)==0) and (z if op in ('cpc','sbc','sbci') else 1)
            negative=int(bool(value&128));s=negative^int(signed < -128 or signed>127)
            if op not in ('cp','cpc','cpi'):r[d]=value&255
        elif op in ('andi','ori','and','or','eor'):
            d=reg(a[0]);q=int(a[1],0) if op in ('andi','ori') else r[reg(a[1])]
            r[d]=(r[d]&q) if op in ('andi','and') else (r[d]|q) if op in ('ori','or') else r[d]^q;z=int(r[d]==0)
            negative=s=int(bool(r[d]&128))
        elif op in ('clr','tst'):
            if op=='clr':r[reg(a[0])]=0
            z=int(r[reg(a[0])]==0)
            negative=s=int(bool(r[reg(a[0])]&128))
        elif op=='swap':
            d=reg(a[0]);r[d]=((r[d]<<4)|(r[d]>>4))&255
        elif op=='com':
            d=reg(a[0]);r[d]^=255;c=1;z=int(r[d]==0);negative=s=int(bool(r[d]&128))
        elif op=='neg':
            d=reg(a[0]);v=r[d];r[d]=(-v)&255;c=int(v!=0);z=int(r[d]==0)
            negative=int(bool(r[d]&128));s=negative^int(v==128)
        elif op in ('lsr','ror','asr'):
            d=reg(a[0]);v=r[d];r[d]=(v>>1)|((v&128) if op=='asr' else (c<<7) if op=='ror' else 0);c=v&1;z=int(r[d]==0);negative=int(bool(r[d]&128));s=c
        elif op in ('inc','dec'):
            d=reg(a[0]);r[d]=(r[d]+(1 if op=='inc' else -1))&255;z=int(r[d]==0)
            negative=int(bool(r[d]&128));s=negative^int(r[d]==(128 if op=='inc' else 127))
        elif op in ('adiw','sbiw'):
            d=reg(a[0]);old=r[d]+256*r[d+1];q=int(a[1],0);v=old+q if op=='adiw' else old-q
            c=int(v>65535) if op=='adiw' else int(v<0);r[d]=v&255;r[d+1]=(v>>8)&255;z=int((v&65535)==0);cycles+=1
            negative=int(bool(v&32768))
            overflow=(not bool(old&32768) and bool(v&32768)) if op=='adiw' else (bool(old&32768) and not bool(v&32768))
            s=negative^int(overflow)
        elif op in ('mul','muls','mulsu'):
            left=r[reg(a[0])];right=r[reg(a[1])]
            if op in ('muls','mulsu') and left>=128:left-=256
            if op=='muls' and right>=128:right-=256
            v=(left*right)&65535;r[0]=v&255;r[1]=v>>8;z=int(v==0);c=(v>>15)&1;cycles+=1
        elif op in ('clt','set'):t=int(op=='set')
        elif op=='bst':t=(r[reg(a[0])]>>int(a[1]))&1
        elif op=='bld':d=reg(a[0]);bit=int(a[1]);r[d]=(r[d]&~(1<<bit))|(t<<bit)
        elif op in ('sbrs','sbrc','cpse'):
            skip=(r[reg(a[0])]==r[reg(a[1])]) if op=='cpse' else (((r[reg(a[0])]>>int(a[1]))&1)==(op=='sbrs'))
            if skip:width=program[pc][2];pc+=width;cycles+=width//2
        elif op in ('brne','breq','brcs','brcc','brge','brlt','brmi','brpl','brtc','brts'):
            take={'brne':not z,'breq':z,'brcs':c,'brcc':not c,'brge':not s,'brlt':s,'brmi':negative,'brpl':not negative,'brtc':not t,'brts':t}[op]
            if take:pc=target;cycles+=1
        elif op in ('rjmp','jmp'):pc=target;cycles+=1 if op=='rjmp' else 2
        elif op in ('call','rcall'):
            if hardware_stack:push_return(pc)
            else:calls.append(pc)
            pc=target;cycles+=3 if op=='call' else 2
        elif op in ('icall','ijmp'):
            if op=='icall':
                if hardware_stack:push_return(pc)
                else:calls.append(pc)
            pc=2*(r[30]+256*r[31]);cycles+=2 if op=='icall' else 1
        elif op=='ret':
            cycles+=3
            if hardware_stack:
                if stack_pointer()==initial_sp:break
                pc=pop_return()
            else:
                if not calls:break
                pc=calls.pop()
        elif op=='push':
            if hardware_stack:push_byte(r[reg(a[0])])
            else:stack.append(r[reg(a[0])])
            cycles+=1
        elif op=='pop':
            r[reg(a[0])]=pop_byte() if hardware_stack else stack.pop();cycles+=1
        elif op in ('lds','sts'):
            if op=='lds':at=int(a[1],0)&65535;r[reg(a[0])]=mem[at];reads.append(at)
            else:at=int(a[0],0)&65535;mem[at]=r[reg(a[1])];writes.append(at)
            cycles+=1
        elif op in ('ld','ldd','st','std'):
            pointer=a[1] if op in ('ld','ldd') else a[0];pair={'X':26,'Y':28,'Z':30}[pointer.lstrip('-')[0]]
            v=r[pair]+256*r[pair+1]
            if pointer.startswith('-'):v=(v-1)&65535
            at=(v+(int(pointer[2:]) if len(pointer)>2 and pointer[1]=='+' else 0))&65535
            if op in ('ld','ldd'):r[reg(a[0])]=mem[at];reads.append(at)
            else:mem[at]=r[reg(a[1])];writes.append(at)
            if pointer.endswith('+'):v=(v+1)&65535
            # An ordinary LD may replace a pointer register, e.g. LD r31,Z.
            # Write the pointer back only for predecrement/postincrement;
            # otherwise it would undo that load's destination register.
            if pointer.startswith('-') or pointer.endswith('+'):
                r[pair]=v&255;r[pair+1]=v>>8
            cycles+=1
        elif op=='lpm':
            assert flash is not None,'LPM requires a flash image'
            at=r[30]+256*r[31];r[reg(a[0]) if a[0] else 0]=flash[at];cycles+=2
            if len(a)>1 and a[1]=='Z+':
                at=(at+1)&65535;r[30]=at&255;r[31]=at>>8
        # I/O is data-backed; arithmetic branch flags are tracked separately.
        # This supports saved-SREG copy tests, not SREG arithmetic inspection.
        elif op=='in':
            at=int(a[1],0)+0x20;r[reg(a[0])]=io_read(at,cycles) if io_read else mem[at];reads.append(at)
        elif op=='out':
            at=int(a[0],0)+0x20;mem[at]=r[reg(a[1])];writes.append(at)
            if io_write:io_write(at,mem[at],cycles)
        elif op in ('sbi','cbi'):
            at=int(a[0],0)+0x20;bit=1<<int(a[1]);cycles+=1
            mem[at]=(mem[at]|bit) if op=='sbi' else (mem[at]&~bit);writes.append(at)
            if io_write:io_write(at,mem[at],cycles)
        elif op in ('sbis','sbic'):
            at=int(a[0],0)+0x20;v=io_read(at,cycles) if io_read else mem[at];reads.append(at)
            if bool(v&(1<<int(a[1])))==(op=='sbis'):
                width=program[pc][2];pc+=width;cycles+=width//2
        elif op=='cli':mem[0x5f]&=127;writes.append(0x5f)
        elif op=='nop':pass
        else:raise AssertionError((hex(last_pc),op,a))
    else:raise AssertionError(('decoder did not return',hex(last_pc)))
    assert not stack
    preserved=(*range(2,18),28,29) if preserved_registers is None else preserved_registers
    assert r[1]==0 and all(r[i]==initial[i] for i in preserved),('ABI',hex(last_pc))
    if registers_out is not None:registers_out.update(enumerate(r))
    return r[24],cycles,step+1,writes,reads
