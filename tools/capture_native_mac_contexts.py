#!/usr/bin/env python3
"""Collect Mac tile-writer contexts from a full original-ROM entrance and replay.

RAM-only fight snapshots cannot establish persistent nametable art. This tool
runs the entrance without skipping its writes, verifies its RAM handoff, then
replays saved controller bytes and preserves every distinct Mac-area context.
"""
import argparse,hashlib,json
from pathlib import Path
from nes_fight_reference import NesFight,FightMemory,CPU,capture
ROOT=Path(__file__).resolve().parents[1]

class TrackedMemory(FightMemory):
    def __init__(self):
        self.cpu=None;self.mac_writes=[];self.visible_oam=bytes([248])*256
        self.tile_owners=bytearray(2048)
        super().__init__()
    def __setitem__(self,key,value):
        if key==0x4014:self.visible_oam=bytes(self[value*256:value*256+256])
        if key==0x2007 and self.cpu is not None and 0x8020<=self.cpu.pc<0x8280 and self[0x0D]==11:
            self.mac_writes.append((self.ppu_address&0x3FFF,value))
            address=self.ppu_address&0x3FFF
            if 0x2000<=address<0x2800:self.tile_owners[address-0x2000]=int(self[0x61]>=128)
        super().__setitem__(key,value)


def live_entry(match):
    m=TrackedMemory();c=CPU(m);m[0x10]=16;m[1]=match;c.call(0xAAE5)
    m[6]=1;c.call(0xAB58,maxsteps=500000)
    m[0xA09A:0xA09B]=b'\x60';m[4]=255;m[0x1C]=m[0x1D]=0;m[0x11]=30
    for frame in range(1800):
        m.frame=frame
        if frame==3:m[0x22]=1;m[0x1B]=129
        c.push(0x7F);c.push(0);c.push(c.p);c.pc=0xA008;c.depth=0
        for _ in range(100000):
            c.step()
            if c.pc==0x7F00:break
        else:raise AssertionError('entrance NMI timeout')
        m.apu.finish_field()
        if frame>10 and m[0x300]==1 and m[0x50]==0x81 and m[0x90]==0x81 and m[0x51]==0x80 and m[0x91]==0:
            expected=capture(match)['handoff_ram']
            assert m[:2048]==expected,[(hex(i),a,b) for i,(a,b) in enumerate(zip(m,expected)) if a!=b]
            return m,c
    raise AssertionError('entrance did not hand off')

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--case',type=Path,required=True)
    p.add_argument('--all-fields',action='store_true',help='Retain OAM-only changes and map every completed field to its full visible context')
    p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    case=a.case.resolve();data=json.loads(case.read_text());out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
    buttons=(case.parent/data['input_file']).read_bytes();entry=(case.parent/data['entry_file']).read_bytes()
    assert hashlib.sha256(buttons).hexdigest()==data['input_sha256']
    assert hashlib.sha256(entry).hexdigest()==data['entry_sha256']
    n=NesFight(data['match'],entry,invincible=data['invincible']);n.m,n.cpu=live_entry(data['match'])
    # Controlled starting scenarios use the same single setup as the RAM oracle.
    n.m[:2048]=entry;n.m.cpu=n.cpu
    initial_ppu=bytes(n.m.ppu[0x2000:0x2800]);(out/'initial.ppu').write_bytes(initial_ppu)
    (out/'initial.owners').write_bytes(n.m.tile_owners)
    initial=dict(ppu_file='initial.ppu',ppu_sha256=hashlib.sha256(initial_ppu).hexdigest(),
        bank=n.m[0x69]&31,pose=n.m[0x61],scroll=n.m[0x15],
        getup=n.m[0x70],referee=n.m[0x71],oam=list(n.m.visible_oam),low_fe=n.m[0xA9]&31,
        owners_file='initial.owners',owners_sha256=hashlib.sha256(n.m.tile_owners).hexdigest())
    contexts=[];seen={};fields=[]
    displayed=(n.m[0x61],n.m[0x70],n.m[0x71])
    for update,button in enumerate(buttons,1):
        n.m.mac_writes=[]
        prior=bytes(n.m[:2048]);consumed=prior[0x60] and not prior[0x60]&128
        try:state=n.frame(button)
        except RuntimeError as error:
            if 'No completed fight update' not in str(error):raise
            break
        if consumed:displayed=(prior[0x61],prior[0x70],prior[0x71])
        context_index=None
        if consumed or a.all_fields:
            ppu=bytes(n.m.ppu[0x2000:0x2800]);bank=state[0x69]&31
            key=(displayed,bank,ppu,bytes(n.m.visible_oam),prior[0xA9]&31,bytes(n.m.tile_owners)) if a.all_fields else (prior[0x61],bank,ppu[0x140:0x3C0],bytes(n.m.tile_owners))
            if key not in seen:
                index=len(contexts);seen[key]=index;name=f'context-{index:04}.ppu';(out/name).write_bytes(ppu)
                owner_name=f'context-{index:04}.owners';(out/owner_name).write_bytes(n.m.tile_owners)
                contexts.append(dict(update=update,pose=displayed[0],bank=bank,scroll=prior[0x15],
                    getup=displayed[1],referee=displayed[2],mac_writes=n.m.mac_writes,
                    patch_consumed=bool(consumed),
                    owners_file=owner_name,owners_sha256=hashlib.sha256(n.m.tile_owners).hexdigest(),
                    oam=list(n.m.visible_oam),low_fe=prior[0xA9]&31,
                    ppu_file=name,ppu_sha256=hashlib.sha256(ppu).hexdigest()))
            context_index=seen[key]
        fields.append(dict(update=update,scroll=state[0x15],pose=state[0x61],queued=state[0x60],
            script=state[0x50],knockdown=state[5],engine_state=state[0],
            display_scroll=prior[0x15],patch_consumed=bool(consumed),context_index=context_index,
            mac_rows=sorted({((addr-0x2000)%1024//32)*8+i for addr,value in n.m.mac_writes
                if 0x2000<=addr<0x2800 and (addr-0x2000)%1024<960 for i in range(8)
                if 81<=((addr-0x2000)%1024//32)*8+i<224})))
        if state[0] in (0x40,0xFD,0xFE):break
    report=dict(rom_sha256=hashlib.sha256((ROOT/'assets/punchout.nes').read_bytes()).hexdigest(),
        source_case=str(case),entry_sha256=data['entry_sha256'],input_sha256=data['input_sha256'],
        verified_live_entrance=True,all_fields_captured=a.all_fields,initial=initial,contexts=contexts,fields=fields)
    (out/'contexts.json').write_text(json.dumps(report,indent=2)+'\n')
    print('Captured',len(contexts),'persistent Mac contexts;',len(fields),'fight updates; poses',sorted({c['pose'] for c in contexts}))
if __name__=='__main__':main()
