#!/usr/bin/env python3
"""Build conservative sparse native data fixtures from the original ROM.

These per-bout blobs are inputs to the final asset allocator, not deployable
files. Each starts with the reader's 256-byte virtual-page map. Profile reads
are collected by executing $B069 in all three rounds. Pattern/refill/combo
indices retain their complete eight-bit windows, rather than only fuzz hits.
"""
import argparse,hashlib,json,re,struct
from pathlib import Path
from extract_opponent_headers import MATCHES,read_prg,le16
from mini6502 import CPU

ROOT=Path(__file__).resolve().parents[1]

def virtual(bank,address):
    if 0xA000<=address<0xC000:return address+0x4000
    if bank==11 and 0x9800<=address<0xA000:return address+0x2800
    if bank==7 and 0x8000<=address<0xA000:return address+0x2000
    if bank<6 and 0x8000<=address<0xA000:return address
    raise ValueError((bank,hex(address),'Unsupported native data address'))

def rom_offset(bank,address):
    return (13*8192+address-0xA000) if address>=0xA000 else bank*8192+address-0x8000

class ProfileMemory(bytearray):
    def __getitem__(self,key):
        if isinstance(key,int) and 0x8000<=key<0xA000:self.reads.add(key)
        return super().__getitem__(key)

def collect(prg,match):
    name,bank,record=MATCHES[match];pages={};reasons={};roots=set();windows=set();profile_calls=0
    def retain(source_bank,lo,hi,why):
        for address in range(lo,hi):
            v=virtual(source_bank,address);high=v>>8
            source=rom_offset(source_bank,address)&~255
            data=prg[source:source+256];assert len(data)==256
            if high in pages:assert pages[high]==data,(match,hex(high),'Alias collision')
            else:pages[high]=data
            reasons.setdefault(high,set()).add(why)
    ptr=le16(prg,bank*8192+record+14)
    profile=prg[rom_offset(bank,ptr):rom_offset(bank,ptr)+96]
    retain(bank,ptr,ptr+96,'profile header')
    # Keep the existing generated stream superset. This includes entry roots
    # used by bank-specific action sets as well as all timed profile roots.
    code=(ROOT/f'src/PunchOutBank{bank}Streams.c').read_text()
    spans=[(int(lo,16),int(hi,16)) for lo,hi in re.findall(r'if\(a>=0x([0-9A-Fa-f]+) && a<0x([0-9A-Fa-f]+)\)',code)]
    assert spans,bank
    for lo,hi in spans:retain(bank,lo,hi,'generated pattern superset')
    for round_number in (1,2,3):
        m=ProfileMemory(65536);m.reads=set()
        m[0x8000:0xA000]=prg[bank*8192:(bank+1)*8192];m[0xA000:]=prg[13*8192:]
        m[0x5A0:0x600]=profile;m[0x31:0x35]=profile[72:76]
        m[0x30]=round_number;m[6]=round_number;cpu=CPU(m)
        def pointers():
            for row in (0,32,64,96):
                for offset in (0,2):
                    p=le16(m,0x500+row+offset)
                    if 0x8000<=p<0xA000:roots.add(p)
            for at in (0x5C0,0x5C2,0x5D0,0x5D5):
                p=le16(m,at)
                if 0x8000<=p<0xC000:windows.add(p)
        pointers()
        for timer in range(192,-1,-1):
            m[0x311]=timer
            for _ in range(32):
                before=bytes(m[0x31:0x33]);cpu.call(0xB069);profile_calls+=1;pointers()
                if before==m[0x31:0x33]:break
            else:raise AssertionError((name,round_number,timer,'Profile failed to settle'))
        for address in m.reads:retain(bank,address,address+1,'executed three-round profile')
    for p in roots:retain(bank,p,min(0xC000,p+256),'full pattern index window')
    for p in windows:retain(bank,p,min(0xC000,p+256),'full combo/refill index window')
    retain(11,0x9800,0xA000,'complete Mac sequence data')
    # Live crowd initialization uses streams 1/2. States 3/4 retain stream 2;
    # their table positions are code bytes, not additional stream pointers.
    retain(7,0x8A00,0x8E00,'live crowd tables and streams')
    retain(bank,0xB393,0xB3A3,'fixed referee parameter records')
    blob=bytearray([255])*256;unique={};physical={}
    for high,data in sorted(pages.items()):
        if data not in unique:
            unique[data]=len(blob)//256;blob.extend(data)
        page=unique[data];assert page<512
        struct.pack_into('<H',blob,(high-0x80)*2,page);physical[high]=page
    report=dict(match=match,name=name,bank=bank,bytes=len(blob),data_pages=len(unique),
        virtual_pages=len(pages),profile_calls=profile_calls,
        pattern_roots=sorted(roots),indexed_roots=sorted(windows),
        pages={f'{h:02x}':dict(physical_page=physical[h],reasons=sorted(reasons[h])) for h in sorted(pages)},
        sha256=hashlib.sha256(blob).hexdigest())
    return bytes(blob),report

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,default=ROOT/'build/native-fight-data')
    a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True)
    prg=read_prg(ROOT/'assets/punchout.nes');reports=[]
    for match in range(14):
        blob,report=collect(prg,match);(a.output/f'm{match:02}.bin').write_bytes(blob)
        (a.output/f'm{match:02}.json').write_text(json.dumps(report,indent=2)+'\n');reports.append(report)
        print(report['name'],report['bytes'],'bytes;',report['virtual_pages'],'virtual pages',flush=True)
    result=dict(component_only=True,campaign_layout_verified=False,runtime_verified=False,
        original_rom_sha256=hashlib.sha256((ROOT/'assets/punchout.nes').read_bytes()).hexdigest(),
        maximum_bytes=max(r['bytes'] for r in reports),matches=reports)
    (a.output/'manifest.json').write_text(json.dumps(result,indent=2)+'\n')
if __name__=='__main__':main()
