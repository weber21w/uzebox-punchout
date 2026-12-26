"""Check the assembly 24-bit read adapter across the 64 KiB SPI boundary."""
import hashlib
import json
import test_packing_benchmark as b

p=b.p;O=b.O
try:
    p.cmd('PAUSE');p.cmd('BREAK CLEAR ALL');p.cmd('WATCH CLEAR ALL');p.cmd('RASTER_BREAK CLEAR')
    p.cmd('EMU_SET frame_limiter 0');p.cmd(f'LOAD_ROM WAIT {O/"PUNCHOUT.UZE"}');p.run(180)
    raw=bytes((i*73+29)&255 for i in range(256))
    b.write('SPIRAM',65408,raw)
    cases=[]
    for address,count in [(65504,32),(65520,32),(65535,32),(65536,32),(65551,16),(65535,1),(65535,0)]:
        for quiet in (0,1):
            b.write('SRAM',p.symbols['pb_row'],bytes([165])*32)
            b.put('pb_raw',address,4);b.put('pb_height',count)
            result=b.measure(0,8,quiet,False)
            assert p.read(p.symbols['pb_row'],32)==raw[address-65408:address-65408+count]+bytes([165])*(32-count)
            cases.append(dict(address=address,count=count,interrupts=not quiet,cycles=result['cycles']))
    report=dict(passed=True,cases=cases,bank_boundary_crossing_exact=True,zero_count_noop=True,
                elf_sha256=hashlib.sha256((O/'Playable.elf').read_bytes()).hexdigest())
    (O/'transfer-validation.json').write_text(json.dumps(report,indent=2)+'\n')
    print('PASS:',len(cases),'SPI reads, including cross-bank and zero length')
finally:
    p.cmd('PAUSE');p.cmd('EMU_SET frame_limiter 1')
