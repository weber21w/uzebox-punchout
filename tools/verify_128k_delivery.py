"""Boot the exact single-file download from an otherwise empty SD folder."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import socket
import time
from capture_sandman_input_cases import running_emulator


def main():
    root=Path(__file__).resolve().parents[1];base=root/'build/128k-current'
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--image',type=Path,default=base/'defensive-delivery/PORASTER.UZE')
    p.add_argument('--build',type=Path,default=base/'defensive-mac')
    p.add_argument('--out',type=Path,default=base/'defensive-delivery-validation.json')
    p.add_argument('--port',type=int,default=19263)
    args=p.parse_args();args.image=args.image.resolve();args.build=args.build.resolve()
    assert args.image.name=='PORASTER.UZE' and list(args.image.parent.iterdir())==[args.image]
    command=[str(root.parents[1]/'tools/CUzeboxEX/cuzebox'),'--headless','--paused','--unthrottled',
        '--api-port',str(args.port),'--config',str(args.build/'cuzebox.cfg'),str(args.image)]
    with socket.socket() as reservation:reservation.bind(('127.0.0.1',args.port))
    with running_emulator(command,cwd=args.image.parent):
        for _ in range(100):
            try:
                with socket.create_connection(('127.0.0.1',args.port),timeout=.2):break
            except OSError:time.sleep(.1)
        else:raise TimeoutError('Delivery CUEX')
        os.environ.update(PUNCHOUT_PROBE_DIR=str(args.build),PUNCHOUT_API_PORT=str(args.port))
        import playable_probe as probe
        probe.cmd(f'LOAD_ROM WAIT {args.image}');probe.cmd('SD_PRESET SLOW')
        probe.cmd(f'RUN_TO {probe.symbols["handoff_fight_scan"]//2}')
        end=time.monotonic()+45
        while not probe.cmd('GET_STATE')['paused']:
            assert time.monotonic()<end,'Delivery failed to reach the fight';time.sleep(.01)
        assert probe.cmd('READ_REGS')['pc']&65535==probe.symbols['handoff_fight_scan']//2
        field=(probe.var('vsync_counter',2)-probe.var('crop_start',2))&65535
        assert field==probe.var('opening_update_field',2)==469
        assert probe.var('crop_banks')==2 and probe.var('crop_commits',2)==116
        assert probe.var('po_error')==probe.var('crop_error')==probe.var('stream_error')==0
        assert probe.read_region('SPIRAM',28672,1280)==(base/'sandman-aligned-bout-reference/ring.bin').read_bytes()[:1280]
    # CUEX writes a code-ROM dump on reload/exit. It is emulator output,
    # not a cartridge dependency; retain it with the other test artifacts.
    dump=args.image.parent/'coderom.bin'
    if dump.exists():
        data=dump.read_bytes()
        assert len(data)==65536 and data[:61440]==args.image.read_bytes()[512:61952]
        dump.replace(args.build/'delivery-coderom.bin')
    cheats=args.image.parent/'cheats'
    if cheats.is_dir():cheats.rmdir()  # CUEX creates this empty output folder.
    assert list(args.image.parent.iterdir())==[args.image]
    report=dict(passed=True,sd_preset='SLOW',single_file_folder=True,sd_filename=args.image.name,
        handoff_field=field,entrance_commits=116,opening_hud_matches=True,spi_capacity=131072,
        emulator_code_dump_removed=True,
        cartridge_sha256=hashlib.sha256(args.image.read_bytes()).hexdigest())
    args.out.write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))


if __name__=='__main__':main()
