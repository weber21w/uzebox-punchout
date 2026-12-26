"""Exercise physical serial pads and B/Y punch mapping in the normal AVR build."""
import argparse,hashlib,json,os,time
from pathlib import Path
from pose_avr_test_cpu import load
R=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--output',type=Path,default=R/'default/training-runtime')
O=parser.parse_args().output.resolve()
os.environ['PUNCHOUT_PROBE_DIR']=str(O)
import playable_probe as p
program,symbols=load(O/'Playable.elf')
entry=symbols['ReadControllers'];ret=next(pc for pc in sorted(program) if pc>=entry and program[pc][0]=='ret')
def until(address):
    p.cmd('STEP_INTO');p.cmd(f'RUN_TO {address//2}');deadline=time.monotonic()+45
    while time.monotonic()<deadline:
        if p.cmd('GET_STATE')['paused']:
            # This emulator exposes cached instruction flags above the PC word.
            actual=p.cmd('READ_REGS')['pc']&0xffff
            assert actual==address//2,('RUN_TO',hex(address//2),hex(actual),p.cmd('GET_STATE'));return
        time.sleep(.01)
    raise TimeoutError(hex(address))
def reset():
    for command in ('PAUSE','WATCH CLEAR ALL','BREAK CLEAR ALL','RASTER_BREAK CLEAR','EMU_SET frame_limiter 0'):p.cmd(command)
    p.cmd(f'LOAD_ROM WAIT {O/"PUNCHOUT.UZE"}');p.cmd('SET_INPUT 0 0 2');p.cmd('SET_INPUT 1 0 2');p.run(1200)
    assert p.var('po_scene')==14 and p.var('po_error')==0
cases=[]
try:
    reset()
    # SET_INPUT filters opposite D-pad directions; exhaustive raw combinations
    # are covered by the linked serial-model test instead.
    masks=[0,*[1<<i for i in range(16)],0x55,0xaa,0xff57,0xff00]
    for i,mask in enumerate(masks):
        second=masks[-1-i]
        p.cmd(f'SET_INPUT 0 {mask} 10000');p.cmd(f'SET_INPUT 1 {second} 10000')
        until(entry);until(ret)
        actual=[p.var('joypad1_status_lo',2),p.var('joypad2_status_lo',2)]
        assert actual==[mask&255,second&255],(mask,second,actual)
        cases.append(dict(pads=[mask,second],cache=actual))
    reset();p.cmd('SET_INPUT 0 4 4');p.run(4);p.cmd('SET_INPUT 0 0 2');p.run(250)
    for _ in range(10):
        if p.var('po_enabled') and not p.var('po_scene'):break
        p.run(60)
    assert p.var('po_enabled') and not p.var('po_scene'),p.state()
    # Stop after the real main loop has translated each physical button.
    name=next(n for n in symbols if n.startswith('PO_Frame.'))
    inputs=[]
    for physical,expected in ((1,0x40),(2,0x80),(16|1,0x48),(16|2,0x88),(256,0)):
        p.cmd(f'SET_INPUT 0 {physical} 10000')
        until(entry);until(ret)
        # An IRQ may occur after main cached held. Its catch-up iterations
        # reuse that snapshot until main polls again; allow that existing path.
        for polls in range(1,17):
            until(symbols[name]);actual=p.read(p.symbols['core']+816,1)[0]
            if actual==expected:break
        assert actual==expected,('physical punch mapping',physical,actual,expected)
        inputs.append(dict(physical=physical,nes_input=actual,logical_updates_until_observed=polls))
    report=dict(passed=True,serial_cases=cases,gameplay_inputs=inputs,
        elf_sha256=hashlib.sha256((O/'Playable.elf').read_bytes()).hexdigest(),
        cartridge_sha256=hashlib.sha256((O/'PUNCHOUT.UZE').read_bytes()).hexdigest())
    (O/'controller-emulator-validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
finally:
    for command in ('PAUSE','WATCH CLEAR ALL','BREAK CLEAR ALL','RASTER_BREAK CLEAR','EMU_SET frame_limiter 1','SET_INPUT 0 0 2','SET_INPUT 1 0 2'):p.cmd(command)
