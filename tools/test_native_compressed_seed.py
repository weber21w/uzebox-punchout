#!/usr/bin/env python3
"""Execute NZ75 handoff with original-ROM seed oracles and adversarial inputs.

Uses the final dual-reader host library/AVR ELF from the full legacy suite.
Compressed outputs compare to the old byte-exact NV51 seed, never to the
candidate decoder. Synthetic streams cover noncanonical tokenizations up to
584 bytes, one-to-four segments, boundaries, malformed streams and faults.
"""
import argparse,ctypes as C,hashlib,json,random,struct
from pathlib import Path
from allocate_native_video_seed import REGISTERS
from pose_avr_test_cpu import load,run
from test_native_packet_raster import TimedSPI
ROOT=Path(__file__).resolve().parents[1]
DIRECTORY=31232+480


def old_seed(image):
    assert image[DIRECTORY:DIRECTORY+4]==b'NV51'
    size,count,match=struct.unpack_from('<HBB',image,DIRECTORY+4);raw=bytearray()
    for i in range(count):
        at=DIRECTORY+8+i*5;address=int.from_bytes(image[at:at+3],'little');n=struct.unpack_from('<H',image,at+3)[0]
        raw+=image[address:address+n]
    assert size==len(raw)==292 and raw[:4]==b'VH50'
    return match,bytes(raw)


def columnar(seed):return seed[:36]+b''.join(seed[36+c::4] for c in range(4))


def literals(raw,width):
    return b''.join(bytes((len(raw[i:i+width])-1,))+raw[i:i+width] for i in range(0,len(raw),width))


def coded(image,match,payload,pieces=None,bases=None):
    pieces=pieces or [len(payload)];assert sum(pieces)==len(payload) and 1<=len(pieces)<=4
    bases=bases or [0x11000+i*0x1000 for i in range(len(pieces))]
    result=bytearray(image);directory=b'NZ75'+struct.pack('<HBB',len(payload),len(pieces),match);start=0
    for address,n in zip(bases,pieces):
        result[address:address+n]=payload[start:start+n];start+=n
        directory+=address.to_bytes(3,'little')+struct.pack('<H',n)
    result[DIRECTORY:DIRECTORY+32]=directory.ljust(32,b'\0');return bytes(result)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('prepared','layouts','output'):p.add_argument('--'+n,type=Path,required=True)
    p.add_argument('--old',type=Path,default=ROOT/'build/native-stable-foreground-allocated-v72')
    a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True);bindings={}
    (out/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n')
    def bind(path,h=None):
        raw=path.read_bytes();actual=hashlib.sha256(raw).hexdigest();assert h is None or h==actual,path
        bindings[str(path.resolve())]=actual;return raw
    def report(path):
        value=json.loads(bind(path));assert value['passed'],path
        for path,h in value['source_bindings'].items():bind(Path(path),h)
        return value
    prepared=report(a.prepared/'validation.json');assert prepared['compressed_reader_legacy_compatibility']
    allocation=report(a.layouts/'validation.json');assert allocation['extension']=='NZ75'
    images=[];seeds=[]
    for match in range(14):
        raw=bind(a.old/f'fight-{match:02}.bin');stored,seed=old_seed(raw);assert stored==match;seeds.append(seed)
        layout=json.loads(bind(a.layouts/f'fight-{match:02}.json'));images.append(bind(a.layouts/f'fight-{match:02}.bin',layout['sha256']))
    libpath=a.prepared/'seed.so';bind(libpath);lib=C.CDLL(str(libpath.resolve()));api=lib.handoff
    api.argtypes=[C.c_ubyte,C.c_void_p,C.c_uint16,C.c_void_p];api.restype=C.c_ubyte
    host_image=(C.c_ubyte*131072).in_dll(lib,'image')
    controls={n:C.c_uint.in_dll(lib,n) for n in ('io_calls','epoch_calls','fault_at','epoch_fault_at','faults')}
    small={n:C.c_ubyte.in_dll(lib,n) for n in ('test_epoch','po_error','mode')}
    rng=random.Random(0x4697501);host_calls=host_faults=0
    def host_call(image,match,seed,expected=0,physical=816,mode=0,fault_at=0,epoch_fault_at=0,start_epoch=77):
        nonlocal host_calls,host_faults
        host_image[:]=image
        for value in controls.values():value.value=0
        controls['fault_at'].value=fault_at;controls['epoch_fault_at'].value=epoch_fault_at
        small['mode'].value=mode;small['test_epoch'].value=start_epoch;small['po_error'].value=0
        before=rng.randbytes(physical);prior=rng.randbytes(256)
        ram=(C.c_ubyte*(physical+2)).from_buffer_copy(b'\xa5'+before+b'\xa5')
        oam=(C.c_ubyte*258).from_buffer_copy(b'\xa5'+prior+b'\xa5')
        result=api(match,C.byref(ram,1),2048,C.byref(oam,1));assert result==expected,('host',match,result,expected,mode,fault_at,epoch_fault_at)
        want=bytearray(before)
        if not expected:
            for at,value in zip(REGISTERS,seed[4:36]):want[at]=value
            assert bytes(oam[1:257])==seed[36:]
        elif expected in (1,2,4):assert bytes(oam[1:257])==prior
        assert bytes(ram[1:physical+1])==want and ram[0]==ram[physical+1]==oam[0]==oam[257]==165
        assert small['po_error'].value==(33 if expected else 0) and bytes(host_image)==image
        host_calls+=1;host_faults+=controls['faults'].value
        return controls['io_calls'].value,controls['epoch_calls'].value
    for match,image in enumerate(images):
        for physical in (816,2048):host_call(image,match,seeds[match],physical=physical)
        for wrong in range(14):
            if wrong!=match:host_call(image,wrong,None,expected=2)
    valid=images[11];seed=seeds[11];transposed=columnar(seed)
    synthetics=[]
    for width in (1,2,3,4,7,16,31,64,128):
        payload=literals(transposed,width);synthetics.append((coded(valid,11,payload),seed))
        cuts=sorted(rng.sample(range(1,len(payload)),3));pieces=[b-a for a,b in zip([0,*cuts],[*cuts,len(payload)])]
        synthetics.append((coded(valid,11,payload,pieces),seed))
    payload=literals(transposed,128);synthetics.append((coded(valid,11,payload,[1,1,1,len(payload)-3]),seed))
    synthetics.append((coded(valid,11,payload,[4,len(payload)-4],[65532,65536]),seed))
    # Deterministic arbitrary OAM bytes, uniform columns and long128-byte
    # repeats. Header/geometry remains the original executed-ROM seed.
    fuzz_streams=[]
    for trial in range(256):
        sample=seed[:36]+(rng.randbytes(256) if trial%3 else bytes((rng.randrange(256),))*256)
        raw=columnar(sample);payload=bytearray();i=0
        while i<len(raw):
            maximum=min(128,len(raw)-i);repeat_count=1
            while repeat_count<maximum and raw[i+repeat_count]==raw[i]:repeat_count+=1
            if repeat_count>1 and rng.randrange(2):
                n=rng.randrange(2,repeat_count+1);payload+=bytes((128+n-1,raw[i]));i+=n
            else:
                n=rng.randrange(1,maximum+1);payload+=bytes((n-1,))+raw[i:i+n];i+=n
        count=1+trial%4;cuts=sorted(rng.sample(range(1,len(payload)),count-1));pieces=[b-a for a,b in zip([0,*cuts],[*cuts,len(payload)])]
        fuzz_streams.append((coded(valid,11,bytes(payload),pieces),sample))
    synthetics+=fuzz_streams
    for image,oracle in synthetics:host_call(image,11,oracle)
    malformed=[]
    def bad(label,at,value,base=valid):
        image=bytearray(base);image[at:at+len(value)]=value;malformed.append((label,bytes(image)))
    for label,at,value in (
        ('image_magic',32768,b'BAD!'),('directory_magic',DIRECTORY,b'NZ74'),
        ('size0',DIRECTORY+4,b'\0\0'),('size1',DIRECTORY+4,b'\1\0'),('size585',DIRECTORY+4,struct.pack('<H',585)),
        ('parts0',DIRECTORY+6,b'\0'),('parts5',DIRECTORY+6,b'\5'),('wrong_match',DIRECTORY+7,b'\0'),
        ('zero_part',DIRECTORY+11,b'\0\0'),('large_part',DIRECTORY+11,struct.pack('<H',585)),
        ('short_part',DIRECTORY+11,struct.pack('<H',1)),('outside',DIRECTORY+8,(131072).to_bytes(3,'little')),
        ('u24_overflow',DIRECTORY+8,(0xffffff).to_bytes(3,'little')),
        ('bank_crossing',DIRECTORY+8,(65530).to_bytes(3,'little')),
        ('image_end',DIRECTORY+8,(131070).to_bytes(3,'little')),
        ('extra_alias',DIRECTORY+8,(31232).to_bytes(3,'little')),
        ('header_alias',DIRECTORY+8,(32768).to_bytes(3,'little')),
        ('crowd_alias',DIRECTORY+8,(33280).to_bytes(3,'little'))):bad(label,at,value)
    split=coded(valid,11,payload,[1,len(payload)-1]);first=int.from_bytes(split[DIRECTORY+8:DIRECTORY+11],'little')
    bad('physical_overlap',DIRECTORY+13,first.to_bytes(3,'little'),split)
    for label,raw in (('incomplete_output',transposed[:-1]),('too_much_output',transposed+b'\0'),
        ('bad_payload_magic',b'BAD!'+transposed[4:])):
        malformed.append((label,coded(valid,11,literals(raw,128))))
    for label,at,value in (('height',17,9),('stride',18,0),('negative_stride',19,0),('control_height',4,seed[4]^32)):
        raw=bytearray(transposed);raw[at]=value;malformed.append((label,coded(valid,11,literals(raw,128))))
    full=literals(transposed,128)
    for label,payload in (('truncated_literal',full[:-1]),('trailing_byte',full+b'\0'),('missing_run_value',b'\xff'),
        ('overlong_run',literals(transposed[:291],128)+b'\x81\0')):
        malformed.append((label,coded(valid,11,payload)))
    for label,image in malformed:host_call(image,11,None,expected=2)
    for match,image in enumerate(images):
        io,epochs=host_call(image,match,seeds[match])
        for at in range(1,io+1):
            host_call(image,match,seeds[match],mode=1,fault_at=at)
            host_call(image,match,None,expected=3,mode=2,fault_at=at)
        for at in range(1,epochs+1):host_call(image,match,seeds[match],epoch_fault_at=at)
    host_call(valid,11,seed,mode=1,fault_at=1,start_epoch=255)
    assert host_call(valid,11,None,expected=4,mode=3)[0]==3
    print('PASS NZ75 host',host_calls,'calls;',host_faults,'actual faults',flush=True)
    elf=a.prepared/'seed.elf';program,symbols=load(elf);bind(elf);flash=bind(a.prepared/'seed.bin').ljust(65536,b'\0')
    epoch=symbols['po_epoch']&65535;error=symbols['po_error']&65535;ram_at,oam_at=0x600,0x400
    max_stack=max_clocks=avr_calls=receive_faults=instruction_faults=0;minimum_gap=999999
    def avr_call(image,match,seed,expected=0,physical=816,receive_fault=0,step_fault=None,persistent=False,start_epoch=77):
        nonlocal max_stack,max_clocks,avr_calls,receive_faults,instruction_faults,minimum_gap
        mem=bytearray(65536);before=bytearray(rng.randbytes(physical));prior=rng.randbytes(256)
        if seed is not None:before[0x10]=seed[4]^128
        mem[ram_at-1:ram_at+physical+1]=b'\xa5'+before+b'\xa5';mem[oam_at-1:oam_at+257]=b'\xa5'+prior+b'\xa5'
        mem[0x5d:0x5f]=(4351).to_bytes(2,'little');mem[0x22]=0xb5;mem[epoch]=start_epoch
        bus=TimedSPI(bytearray(image),mem);receives=steps=faults=0;last_receive=commit=None
        def read(at,clock):
            nonlocal receives,faults,last_receive
            value=bus.read(at,clock)
            if at==0x4e:
                receives+=1;last_receive=steps
                if persistent or receives==receive_fault:
                    mem[epoch]=(mem[epoch]+1)&255;faults+=1;value^=128
            return value
        def hook(pc,clock,registers,memory):
            nonlocal steps,faults,commit
            if steps==step_fault:mem[epoch]=(mem[epoch]+1)&255;faults+=1
            if commit is None and mem[ram_at+0x10]!=before[0x10]:commit=steps
            steps+=1
        regs={i:rng.randrange(256) for i in (*range(2,18),28,29)};saved=dict(regs)
        regs.update({24:match,22:ram_at&255,23:ram_at>>8,20:0,21:8});final={}
        result,clocks,_,writes,_=run(program,symbols['PO_NativeVideo_Handoff'],mem,0,0,0,0,
            registers=regs,registers_out=final,flash=flash,hardware_stack=True,
            io_read=read,io_write=bus.write,instruction_hook=hook,max_steps=1000000)
        assert result==expected,('AVR',match,result,expected,receive_fault,step_fault)
        assert final[1]==0 and all(final[i]==v for i,v in saved.items()) and mem[0x5d]|mem[0x5e]<<8==4351
        assert mem[error]==(33 if expected else 0)
        want=bytearray(before)
        if not expected:
            for at,value in zip(REGISTERS,seed[4:36]):want[at]=value
            assert mem[oam_at:oam_at+256]==seed[36:]
        elif expected in (1,2,4):assert mem[oam_at:oam_at+256]==prior
        assert mem[ram_at:ram_at+physical]==want and mem[ram_at-1]==mem[ram_at+physical]==mem[oam_at-1]==mem[oam_at+256]==165
        allowed_ram={ram_at+x for x in REGISTERS} if not expected else set()
        assert all(at in allowed_ram or at==error or 0x20<=at<0x60 or oam_at<=at<oam_at+256 or 0xe00<=at<=4351 for at in writes)
        stack=[at for at in writes if at>=0xe00];max_stack=max(max_stack,4352-min(stack) if stack else 0)
        max_clocks=max(max_clocks,clocks);minimum_gap=min(minimum_gap,bus.minimum_read_gap)
        assert bus.port&16 and bus.pending is None and bytes(bus.image)==image
        avr_calls+=1;receive_faults+=faults if step_fault is None else 0;instruction_faults+=faults if step_fault is not None else 0
        return receives,steps,last_receive,commit,clocks,faults
    timings=[]
    for match,image in enumerate(images):
        for physical in (816,2048):
            call=avr_call(image,match,seeds[match],physical=physical);timings.append(dict(match=match,physical_RAM_bytes=physical,clocks=call[4]))
        for wrong in range(14):
            if wrong!=match:avr_call(image,wrong,None,expected=2)
    for i,(image,oracle) in enumerate(synthetics):
        avr_call(image,11,oracle)
        if (i+1)%64==0:print('PASS NZ75 AVR synthetic',i+1,flush=True)
    for label,image in malformed:avr_call(image,11,None,expected=2)
    receives,steps,last_receive,commit,_,_=avr_call(valid,11,seed)
    for at in range(1,receives+1):assert avr_call(valid,11,seed,receive_fault=at)[5]==1
    late=sorted(set(range(max(0,last_receive-4),min(steps,last_receive+32)))|set(range(max(0,commit-4),steps)))
    for at in late:assert avr_call(valid,11,seed,step_fault=at)[5]==1
    avr_call(valid,11,seed,receive_fault=1,start_epoch=255);avr_call(valid,11,None,expected=4,persistent=True)
    for path in (Path(__file__),ROOT/'tools/allocate_native_video_seed.py',ROOT/'tools/test_native_packet_raster.py',ROOT/'tools/pose_avr_test_cpu.py'):bind(path)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    v=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,compiler=prepared['compiler'],profiles=14,
        format='NZ75/columnar-RLE',original_NV51_executed_ROM_seed_oracle=True,all32_registers_and256_OAM_bytes_compared=True,
        host_calls=host_calls,host_actual_faults=host_faults,AVR_calls=avr_calls,AVR_receive_faults=receive_faults,AVR_late_instruction_faults=instruction_faults,
        valid_synthetic_streams=len(synthetics),fuzzy_OAM_streams=256,maximum_encoded_bytes_tested=584,malformed_images=len(malformed),
        physical_RAM_bytes_tested=[816,2048],all_failures_preserve_all_RAM=True,format_failure_preserves_OAM=True,
        OAM_may_be_partial_on_IO_or_interruption=True,real_kernel_SPI=True,ABI_and_write_guards_verified=True,
        new_static_SRAM_bytes=0,maximum_component_stack_bytes=max_stack,maximum_call_clocks=max_clocks,minimum_SPI_read_gap=minimum_gap,
        per_profile_timings=timings,field469_and_full_target_timing_verified=False,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(v,indent=2)+'\n');print('PASS NZ75 AVR',avr_calls,'calls; max stack',max_stack,'max clocks',max_clocks,flush=True)


if __name__=='__main__':main()
