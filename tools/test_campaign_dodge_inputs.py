"""Compare actual cartridge defense inputs with executed original-ROM updates."""
import argparse,hashlib,json,subprocess,sys
from pathlib import Path
from nes_fight_reference import NesFight
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--base',type=Path,required=True);a=p.parse_args();base=a.base.resolve()
 cases=[];package=json.loads((base/'package.json').read_text())
 plans=[(0,'all'),(0,'roll-near'),(0,'roll')]+[(1,'combat-'+v) for v in ('none','left','down-left','right','down-right','duck','roll-left','roll-right')]
 fields={'mac_script':0x50,'script_lock':0x51,'guard_release':0x6a,'left_defense':0x76,'right_defense':0x77,'contact':0x98,'dpad':0xd2,'dpad_history':0xd3}
 for match,plan in plans:
  folder=base/f'dodge-inputs-m{match:02}-{plan}';folder.mkdir(exist_ok=True)
  with (folder/'probe.log').open('w') as log:
   subprocess.run([sys.executable,'-B',str(ROOT/'tools/probe_campaign_dodges.py'),'--base',str(base),'--match',str(match),'--plan',plan],cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,check=True)
  path=folder/'observation.json';r=json.loads(path.read_text());assert r['capacity']==131072 and not r['ram_injection']
  assert r['cartridge_sha256']==package['cartridge_sha256'] and r['elf_sha256']==package['elf_sha256']
  assert r['source_sha256']==sha(ROOT/'tools/probe_campaign_dodges.py')
  assert r['publication_pacing'] and all(v==1 for v in r['publication_pacing']),(plan,'Publication gap')
  rows=[json.loads(v) for v in (folder/'trace.jsonl').read_text().splitlines()][1:]
  native=NesFight(match);oracle=bytearray();buttons=bytearray()
  for row in rows:
   actual=bytes.fromhex(row['hex']);button=actual[0xd2];buttons.append(button)
   expected=native.frame(button);oracle+=expected
   differences={name:(actual[at],expected[at]) for name,at in fields.items() if actual[at]!=expected[at]}
   if actual[260]!=expected[0x391]:differences['health']=(actual[260],expected[0x391])
   assert not differences,(plan,row['update'],differences)
  oracle_path=folder/'original-rom-updates.bin';oracle_path.write_bytes(oracle)
  input_path=folder/'original-rom-inputs.bin';input_path.write_bytes(buttons)
  cases.append(dict(match=match,plan=plan,passed=True,original_rom_updates=len(rows),report=str(path.relative_to(ROOT)),report_sha256=sha(path),
   oracle=str(oracle_path.relative_to(ROOT)),oracle_sha256=sha(oracle_path),inputs=str(input_path.relative_to(ROOT)),inputs_sha256=sha(input_path)))
  print('Passed original ROM:',plan,len(rows),'updates',flush=True)
 native_path=ROOT/'build/defense-timing/validation.json';native=json.loads(native_path.read_text());assert native['passed']
 from fuzz_fight_reactions import source_digest
 assert native['source_sha256']==source_digest()
 report=dict(passed=True,capacity=131072,ram_injection=False,controller_only=True,cases=cases,
  original_rom_oracle=True,fields_compared={**fields,'health':0x391},original_rom_sha256=sha(ROOT/'assets/punchout.nes'),
  publication_pacing_exact=True,grace_updates=0,animation_pixel_comparison=False,
  native_defense_report=dict(path=str(native_path.relative_to(ROOT)),sha256=sha(native_path),cases=native['cases']),
  source_sha256={str(p.relative_to(ROOT)):sha(p) for p in (Path(__file__),ROOT/'tools/probe_campaign_dodges.py',ROOT/'tools/nes_fight_reference.py')},
  cartridge_sha256=package['cartridge_sha256'],elf_sha256=package['elf_sha256'])
 (base/'dodge-input-validation.json').write_text(json.dumps(report,indent=2)+'\n');print('Passed cartridge/original-ROM defense comparison',flush=True)
if __name__=='__main__':main()
