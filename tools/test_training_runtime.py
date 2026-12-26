"""Execute linked training rows and compare original-ROM layer pixels."""
from pathlib import Path
import argparse,json,struct
from artifact_hashes import sha256_file
import numpy as np
from pose_avr_test_cpu import load,run
from capture_training_layers import capture,scroll_pixels
from build_training_runtime_assets import TOP,HEIGHT,SPLIT,encoded_job

R=Path(__file__).resolve().parents[1];O=R/'default/training-runtime'
parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--base',type=Path,default=O)
parser.add_argument('--campaign',action='store_true');args=parser.parse_args();O=args.base.resolve()
program,symbols=load(O/'Playable.elf')
state_at=(symbols['core']&65535)+512;sector=symbols['po_storage']&65535
scratch=symbols['po_lines']&65535;clock=symbols['po_epoch']&65535


def states(raw):
    at=struct.unpack_from('<H',raw,256)[0];result=[]
    while True:
        tick=struct.unpack_from('<H',raw,at)[0];at+=2;state=None;composes=0;shifts=bytearray(HEIGHT)
        while True:
            dst=struct.unpack_from('<H',raw,at)[0];at+=2
            if dst==65533:return result
            if dst==65535:
                assert state and composes==1 and bitmap
                result.append((tick,state+bitmap+shifts));break
            if dst==65531:composes+=1;continue
            n,src=struct.unpack_from('<BH',raw,at);at+=3
            assert n and src+n<=len(raw)
            if dst==0x8000+state_at-(symbols['po_palette']&65535):
                assert n==32;state=raw[src:src+n]
            if dst==0x8000+state_at-(symbols['po_palette']&65535)+32:
                assert n==HEIGHT//8+1;bitmap=raw[src:src+n]
            offset=dst-(0x8000+struct.unpack_from('<H',state,0)[0]-(symbols['po_palette']&65535)) if state else -1
            if 0<=offset<HEIGHT:
                assert offset+n<=HEIGHT;shifts[offset:offset+n]=raw[src:src+n]


def check(raw,background,characters,tick,state,row,inject=None,skip=False):
    mem=bytearray([165])*65536
    mem[state_at:state_at+53]=state[:53]
    shifts_at=struct.unpack_from('<H',state,0)[0]
    assert (shifts_at%256==0 or 'training_shift_full_pointer' in symbols)
    assert state_at+53<=shifts_at and shifts_at+HEIGHT<=state_at-512+816
    mem[shifts_at:shifts_at+HEIGHT]=state[53:]
    bg,sprite,lookup=struct.unpack_from('<HHH',state,6)
    out=struct.unpack_from('<H',state,16)[0]+row*80
    struct.pack_into('<H',mem,state_at+6,bg+row*2)
    struct.pack_into('<H',mem,state_at+8,sprite+max(0,row-SPLIT)*4)
    struct.pack_into('<HH',mem,state_at+14,1360+max(0,row-SPLIT)*120,out)
    bitmap=state[32:53] if skip else bytes(HEIGHT//8+1)
    mem[state_at+32:state_at+32+len(bitmap)]=bitmap
    struct.pack_into('<H',mem,state_at+27,state_at+33+row//8)
    mem[state_at+29]=bitmap[row//8]>>(row&7)
    skipped=bool(bitmap[row//8]&(1<<(row&7)))
    mem[state_at+18]=row;mem[state_at+19]=17;mem[clock]=17
    mem[scratch:scratch+320]=raw[lookup:lookup+320]
    spi_reads=[];spi_writes=[]
    def read(regs,memory):
        address=regs[22]+256*regs[23]+65536*regs[24]
        count=regs[18]+256*regs[19];dst=regs[20]+256*regs[21]
        assert count and address+count<=len(raw),(address,count)
        assert (sector<=dst and dst+count<=sector+512) or (dst==scratch and count==320)
        memory[dst:dst+count]=raw[address:address+count];spi_reads.append((address,count))
        regs[0]=231;regs[18]=regs[19]=0;regs[24]=34;regs[25]=67;regs[30]=11;regs[31]=22
    def write(regs,memory):
        address=regs[22]+256*regs[23]+65536*regs[24]
        count=regs[18];src=regs[20]+256*regs[21]
        assert address==65536+out and count==80 and src==sector+256
        spi_writes.append(bytes(memory[src:src+count]))
        regs[0]=231;regs[18]=0;regs[24]=34;regs[25]=67
    ret,cycles,steps,writes,reads=run(program,symbols['TrainingRow'],mem,0,17,scratch,clock,
        registers={24:state_at&255,25:state_at>>8},inject=inject,
        call_hooks={symbols['CrowdRead']:read,symbols['CrowdWrite']:write})
    assert len(spi_writes)==int(not skipped) and ret==row+1
    assert mem[state_at+18]==row+1
    assert all(state_at<=a<state_at+32 or sector<=a<sector+512 for a in writes)
    if skipped:
        assert not spi_reads
        return steps,cycles
    palette=raw[lookup+320:lookup+1088]
    actual=bytes(palette[c*256+v] for v in spi_writes[0] for c in range(3))
    native_tick=(tick if tick<484 else 0)//4*4
    rgb,mask=characters[native_tick]
    y=row+TOP;phase=(tick//6%80) if tick<484 else 0
    shift=scroll_pixels(y,phase)
    original=background[y*240:(y+1)*240]
    expected=bytearray(original[-shift:]+original[:-shift] if shift else original)
    for x in range(240):
        if mask[y*240+x]:expected[x]=rgb[y*240+x]
    assert actual==expected,(tick,row,inject,next((i for i,(a,b) in enumerate(zip(actual,expected)) if a!=b),None))
    return steps,cycles


cases=interruptions=full_frames=0;reports=[]
for match,n in ((2,8),(6,9)):
    if args.campaign:
        from probe_128k_round_buffers import resource
        raw=resource((O/'PUNCHOUT.UZE').read_bytes(),n+14)
    else:raw=(O/f'SC{n}.DAT').read_bytes()
    assert len(raw)<=65536 and raw[284:288]==b'TRL2'
    background,captured=capture(match);characters={t:(rgb,mask) for t,rgb,mask in captured}
    jobs=states(raw);assert len(jobs)==80 and len(jobs)%2==0
    for left,right in ((90,150),(150,195)):
        def appearance(item):
            rgb,mask=item
            return b''.join(rgb[y*240+left:y*240+right]+mask[y*240+left:y*240+right] for y in range(145,208))
        assert {appearance((rgb,mask)) for _,rgb,mask in captured}=={
            appearance(characters[tick//4*4]) for tick,_ in jobs}
    assert all(not any(mask[:TOP*240]) and not any(mask[(TOP+HEIGHT)*240:]) for _,_,mask in captured)
    history=[None,None];original_bg=np.frombuffer(background,dtype=np.uint8).reshape(224,240)[TOP:TOP+HEIGHT]
    reuse=0
    for i,(tick,state) in enumerate(jobs):
        bg,sprite,lookup=struct.unpack_from('<HHH',state,6)
        desired=encoded_job(raw,bg,sprite,lookup,state[12],state[13],state[53:])
        skip=np.unpackbits(np.frombuffer(state[32:52],dtype=np.uint8),bitorder='little').astype(bool)
        if i<2:assert not np.any(skip)
        actual=desired.copy()
        if history[i&1] is not None:actual[skip]=history[i&1][skip]
        history[i&1]=actual;reuse+=int(skip.sum())
        colors=np.frombuffer(raw,dtype=np.uint8,count=768,offset=lookup+320).reshape(3,256)
        rgb=colors[:,actual].transpose(1,2,0).reshape(HEIGHT,240)
        native_tick=(tick if tick<484 else 0)//4*4
        actor,mask=characters[native_tick]
        actor=np.frombuffer(actor,dtype=np.uint8).reshape(224,240)[TOP:TOP+HEIGHT]
        mask=np.frombuffer(mask,dtype=np.uint8).reshape(224,240)[TOP:TOP+HEIGHT]
        phase=(tick//6%80) if tick<484 else 0
        scrolled=np.array([np.roll(row,scroll_pixels(y+TOP,phase)) for y,row in enumerate(original_bg)])
        assert np.array_equal(rgb,np.where(mask,actor,scrolled)),('full-frame reuse',match,tick)
        full_frames+=1
    for i,(tick,state) in enumerate(jobs):
        assert struct.unpack_from('<H',state,16)[0]==(i&1)*HEIGHT*80
        if tick not in (0,6,12,18,60,120,240,474):continue
        for row in sorted({0,5,21,SPLIT-1,*range(78,92),100,110,120,130,150,HEIGHT-1}):
            check(raw,background,characters,tick,state,row);cases+=1
            check(raw,background,characters,tick,state,row,skip=True);cases+=1
    tick,state=jobs[2]
    steps,_=check(raw,background,characters,tick,state,140)
    for point in range(0,steps,3):
        check(raw,background,characters,tick,state,140,point);interruptions+=1
    reports.append(dict(match=match,asset_bytes=len(raw),jobs=len(jobs),reused_rows=reuse))
report=dict(passed=True,cases=cases,irq_injections=interruptions,scenes=reports,
    complete_reference_frames=full_frames,row_reuse_exact=True,
    original_pixel_colors_and_opacity=True,front_buffer_never_written=True,
    state_and_transfer_guards=True,avr_abi_preserved=True,
    elf_sha256=sha256_file(O/'Playable.elf'),
    cartridge_sha256=sha256_file(O/'PUNCHOUT.UZE'),
    every_individual_character_pose_retained=True,no_character_pixels_cropped=True)
(O/'training-row-validation.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
