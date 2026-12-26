"""Compare native Mac sequencing against actual $0B:$8319 ROM execution."""
import argparse
import json
from pathlib import Path
import random
import re
import subprocess
import sys
import tempfile


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--project-root', type=Path, default=Path(__file__).resolve().parents[1])
    p.add_argument('--cc', default='gcc')
    p.add_argument('--no-dispatch-trace',action='store_true')
    p.add_argument('--spi-sequence',action='store_true')
    args = p.parse_args()
    root = args.project_root.resolve()
    sys.path.insert(0, str(root / 'tools'))
    from mini6502 import CPU
    from test_live_fight_graphics_bridge import write_stubs
    rom = (root / 'assets/punchout.nes').read_bytes()
    prg = rom[16:131088]
    base = bytearray(65536)
    base[0x8000:0xA000] = prg[11*8192:12*8192]
    base[0xA000:] = prg[13*8192:]
    data = (root / 'src/PunchOutMacSequenceData.h').read_text().split('{',1)[1]
    assert bytes(int(v,16) for v in re.findall(r'0x([0-9A-F]{2})',data)) == base[0x9800:0xA000]
    rng = random.Random(0x8319)
    inputs, expected, labels = bytearray(), bytearray(), []
    visited = set()
    def call(memory, address):
        cpu = CPU(memory)
        # A sentinel return handles the ROM's computed JSR, which consumes
        # and replaces stacked return addresses. CPU.call's depth counter
        # cannot represent that pattern.
        cpu.pc = address; cpu.depth = 1
        cpu.push(0x6F); cpu.push(0xFF)
        for _ in range(20000):
            if cpu.pc == 0x7000: return
            visited.add(cpu.pc)
            assert cpu.step(), 'Unexpected top-level return'
        raise AssertionError(f'ROM loop at ${cpu.pc:04X}')
    def add(state, label, buttons=None):
        mode = int(buttons is not None)
        inputs.extend(bytes((mode, buttons or 0)) + state)
        memory = bytearray(base); memory[:2048] = state
        if mode:
            memory[0xD0] = buttons
            call(memory, 0xAFC4); call(memory, 0x8121)
        call(memory, 0x8319)
        expected.extend(memory[:2048]); labels.append(label)
        return bytearray(memory[:2048])
    def state():
        r = bytearray(2048)
        for address in (*range(0x10,0x100), *range(0x300,0x400), *range(0x480,0x4CA)):
            r[address] = rng.randrange(256)
        r[0x50] = r[0x52] = 1; r[0x53] = 0
        r[0x54:0x56] = b'\x00\x06'
        r[0x7D:0x80] = b'\x00\x80\x06'
        r[0x600:0x800] = bytes((0x80, 1))*256
        return r
    def command(code, operands, label, edits=None):
        for trial in range(8):
            r = state(); stream = bytes((code, *operands))
            r[0x600:0x600+len(stream)] = stream
            # Place a safe wait exactly after the complete command.
            r[0x600+len(stream):0x602+len(stream)] = b'\x80\x01'
            if edits:
                for a,v in edits.items(): r[a] = v
            add(r, f'{label}/{trial}')
    for high in range(9):
        for low in range(16):
            args0 = {0:[0x23],1:[0x23,0x35],2:[3],3:[0x20],4:[0x23,3]}.get(high,[2])
            command(high*16+low,args0,f'primary/{high:X}{low:X}')
    for high in range(9,15):
        for low in range(14):
            operands = {0:[0x20],1:[0x20],2:[0x20],3:[0x10,0x55,0x20],
                        4:[0x20],5:[0x21],6:[1],7:[0x21],8:[0x21],9:[0x80,6],
                        10:[],11:[],12:[0x94],13:[0x10,0,0x55,0x20]}[low]
            command(high*16+low,operands,f'extended/{high:X}{low:X}')
    for low, operands in {0:[0x20,0x22],1:[0x80,6,0],2:[],3:[0x20],4:[],5:[4],
                          6:[0x35,0],7:[0x22,0x44,0],8:[0x10],10:[0x10,0x42,0],
                          11:[],12:[],13:[0x42],15:[]}.items():
        command(0xF0+low,operands,f'special/F{low:X}')
    for value in (0,1,2,3,0x80,0x81,0xFF):
        command(0xF0,[0x20,0x22],f'contact/{value}',{0x58:value})
    for value in (0,1,0x80):
        for history in (0,1,0x80,0x81):
            command(0x94,[0x20],f'block/{value}/{history}',
                    {0x6A:value,0xD3:history,0xD2:4})
    # Every possible sound-request byte and random threshold/RNG combination.
    for value in range(256):
        command(0xEC,[value],f'sound/{value}')
    for threshold in range(16):
        for value in range(256):
            r=state(); r[0x18]=value; r[0x600:0x602]=bytes((0x30|threshold,0x20))
            add(r,f'random/{threshold}/{value}')
    # Index wrap and zero-result fallthroughs in the actual 6502 code.
    for code, offset, operands, edits in (
        (0x30,254,[0x20],{}),
        (0x90,254,[0x20],{0xD3:0}),
        (0x93,252,[0x10,2,0x20],{0x10:1,0x6A:0,0xD3:0}),
        (0xF3,254,[0x20],{0x56:1}),
        (0xF0,253,[0x20,0x22],{0x58:3}),
        (0x11,0,[0x23,0,0,0x20],{0x15:0}),
        (0x11,253,[0x23,0],{0x15:0}),
        (0x21,0,[0,0x20],{0x15:0}),
    ):
        r=state(); r[0x53]=offset
        r[0x600+offset:0x601+offset+len(operands)]=bytes((code,*operands))
        for address,value in edits.items(): r[address]=value
        add(r,f'boundary/{code:02X}/{offset}')
    # Inactive status and every countdown value, including zero underflow.
    for timer in range(256):
        r=state();r[0x52]=timer;add(r,f'countdown/{timer}')
        r[0x50]=0;add(r,f'inactive/{timer}')
    # Actual Rev A streams: all defined regular/round statuses and repeated
    # poll/select/sequence calls. No contact/heart/renderer subsystem simulated.
    statuses = [*range(1,15),*range(16,22),0x40,0x41,0x42]
    for status in statuses:
        for scenario in range(4):
            r=bytearray(2048);r[0x50]=status|0x80;r[0xBC]=1;r[0x342]=3;r[0x18]=0x5D
            for tick in range(128):
                buttons = None if scenario == 0 else (0,0x80,0,0x40,0,2,0,1,0,4,0,0x88,0,0x10)[(tick//4)%14]
                r=add(r,f'trajectory/{status:02X}/{scenario}/{tick}',buttons)
                if scenario == 2 and r[0x58]&0x80: r[0x58]=1
                if scenario == 3 and r[0x58]&0x80: r[0x58]=2
    required_handlers = set()
    for address, count in ((0x8338,16),(0x83B2,14),(0x84F0,16)):
        required_handlers.update(int.from_bytes(base[address+2*i:address+2*i+2], 'little') for i in range(count))
    required_handlers.discard(0)
    assert required_handlers <= visited, sorted(required_handlers - visited)
    harness = '''#include <stdio.h>
#include "PunchOutMacSequence.h"
#include "PunchOutInput.h"
#if PO_MAC_SEQUENCE_SPI
static unsigned char script[2048];
u8 PO_MacMotionRead(void *context,u8 bank,u16 address){
 (void)context;
 if(bank!=11 || address<0x9800 || address>=0xA000){fprintf(stderr,"Bad native script read\\n");return 0;}
 return script[address-0x9800];
}
#endif
int main(int argc,char **argv) {
 unsigned char row[2050]; unsigned long index=0;
 if(argc!=3) return 2;
 FILE *in=fopen(argv[1],"rb"),*out=fopen(argv[2],"wb");
 if(!in || !out) return 3;
#if PO_MAC_SEQUENCE_SPI
 FILE *data=fopen("sequence.bin","rb");
 if(!data || fread(script,1,2048,data)!=2048)return 6;
 fclose(data);
#endif
 while(fread(row,1,sizeof(row),in)==sizeof(row)) {
  if(row[0]) {PO_Input_Poll(row+2,2048,row[1]);PO_Input_SelectFight(row+2,2048);}
  unsigned char error=PO_MacSequence_Frame(row+2,2048);
  if(error) {fprintf(stderr,"case %lu error %u\\n",index,error);return 4;}
  if(fwrite(row+2,1,2048,out)!=2048) return 5;
  ++index;
 }
 return fclose(out)!=0;
}
'''
    with tempfile.TemporaryDirectory(prefix='po-sequence-') as name:
        tmp=Path(name);write_stubs(tmp/'include');(tmp/'test.c').write_text(harness)
        (tmp/'input.bin').write_bytes(inputs)
        (tmp/'sequence.bin').write_bytes(base[0x9800:0xA000])
        exe=tmp/'test.exe'
        subprocess.run([args.cc,'-std=c99','-O2','-Wall','-Wextra','-Werror',
                        *(['-DPO_MAC_SEQUENCE_TRACE=0'] if args.no_dispatch_trace else []),
                        *(['-DPO_MAC_SEQUENCE_SPI=1'] if args.spi_sequence else []),
                        '-I'+str(tmp/'include'),'-I'+str(root/'src'),
                        str(root/'src/PunchOutMacSequence.c'),str(root/'src/PunchOutInput.c'),
                        str(tmp/'test.c'),'-o',str(exe)],check=True)
        subprocess.run([str(exe),str(tmp/'input.bin'),str(tmp/'output.bin')],check=True,cwd=tmp)
        actual=(tmp/'output.bin').read_bytes()
    assert len(actual)==len(expected)
    for i,label in enumerate(labels):
        start=i*2048
        for a in (*range(256),*range(512,2048)):
            if args.no_dispatch_trace and a in (0xEE,0xEF,0x4C9):continue
            if actual[start+a]!=expected[start+a]:
                raise AssertionError(f'{label}: RAM ${a:04X}: C={actual[start+a]:02X} ROM={expected[start+a]:02X}')
    report=dict(passed=True,cases=len(labels),rom_statuses=len(statuses),
                sequence_read_callback=args.spi_sequence,
                dispatch_trace=not args.no_dispatch_trace,
                excluded_dispatch_bytes=[0xEE,0xEF,0x4C9] if args.no_dispatch_trace else [],
                trajectory_frames=len(statuses)*4*128,visited_rom_instructions=len(visited),command_handlers_checked=len(required_handlers),
                scope='Functional $8319 sequencer parity and poll/select sequences; excludes hardware stack, full contact/rewards/scheduler and video timing')
    out=root/('build/mac-sequence-spi-no-dispatch' if args.spi_sequence and args.no_dispatch_trace else
              'build/mac-sequence-spi' if args.spi_sequence else
              'build/mac-sequence-no-dispatch' if args.no_dispatch_trace else 'default/mac-sequence');out.mkdir(parents=True,exist_ok=True)
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))


if __name__=='__main__': main()
