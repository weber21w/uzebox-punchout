"""Isolated single-punch controller traces in FCEUX and the portable core."""
from pathlib import Path
import ast,subprocess,sys,csv,io,json
R=Path(__file__).resolve().parents[1];O=R/'build/fidelity-reference/punches';O.mkdir(exist_ok=True)
from test_live_fight_graphics_bridge import write_stubs
if not (O/'avr').exists():write_stubs(O)
node=ast.parse((R/'tools/trace_playable_gameplay.py').read_text())
src=next(ast.literal_eval(n.value) for n in node.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='src' for t in n.targets))
src=src.replace('argc>1?atoi(argv[1]):1','0').replace('(argc>2?6000:1200)','180')
src=src.replace('PO_StartMatch(&c,0);','PO_StartMatch(&c,0);c.fight_frame=atoi(argv[2]);c.ram[0x19]=atoi(argv[3]);')
a=src.index('PO_SetInput(&c,');b=src.index(';PO_Frame',a)
src=src[:a]+'PO_SetInput(&c,i>=60 && i<64?atoi(argv[1]):0)'+src[b:]
src=src.replace('clock_pause");','clock_pause,opp_health,hearts,mac_timer");').replace('%u,%u,%u\\n",i,c.ram[0x90]','%u,%u,%u,%u,%u,%u\\n",i,c.ram[0x90]')
# Append format fields immediately before printf's escaped newline.
src=src.replace('%u\n",i,c.ram[0x90]','%u,%u,%u,%u\n",i,c.ram[0x90]').replace('c.ram[0x301]);','c.ram[0x301],c.opponent_stamina,c.mac_hearts,c.mac_action_timer);')
(O/'probe.c').write_text(src)
files=[p for p in (R/'src').glob('PunchOut*.c') if not any(x in p.name for x in ('Native','MacSequence','Input','RenderStub','Progress'))]
exe=O/'probe.exe';subprocess.run(['C:/mingw32/bin/gcc.exe','-std=c99','-O2','-DPO_DIAGNOSTICS=0','-I'+str(O),'-I'+str(R/'src'),*map(str,files),str(O/'probe.c'),'-o',str(exe)],check=True)
startup=subprocess.STARTUPINFO();startup.dwFlags|=subprocess.STARTF_USESHOWWINDOW;startup.wShowWindow=0
report=[]
for label,mask,buttons in [('left-body',64,'buttons.B=true'),('right-body',128,'buttons.A=true'),('left-head',72,'buttons.B=true;buttons.up=true'),('right-head',136,'buttons.A=true;buttons.up=true')]:
 lua=(R/'tools/trace_fidelity_reference.lua').read_text()
 lua=lua.replace('local out = script:match("^(.*)/tools/") .. "/build/fidelity-reference/"','local out = "'+O.as_posix()+'/"')
 lua=lua.replace('joe-',label+'-').replace('3599','2399').replace('local started=false','local started=false;local fight_start=nil')
 lua=lua.replace('joypad.set(1,buttons)','if fight_start and frame-fight_start>=60 and frame-fight_start<64 then '+buttons+' end\n joypad.set(1,buttons)')
 lua=lua.replace('then started=true end','then started=true;if not fight_start then fight_start=frame end end')
 lua=lua.replace('if frame%120==119 or (intro_start and not started and frame-intro_start>=4 and (frame-intro_start)%4==0) then','if fight_start and frame-fight_start>=60 and frame-fight_start<=100 and frame%4==0 then')
 script=O/(label+'.lua');script.write_text(lua)
 if '--reuse-nes' not in sys.argv:subprocess.run([str(R/'build/fidelity-reference/runtime/fceux64.exe'),'-sound','0','-pal','0','-lua',str(script),str(R/'assets/punchout.nes')],cwd=R/'build/fidelity-reference/runtime',startupinfo=startup,check=True,timeout=90)
 b=(O/(label+'-ram.bin')).read_bytes();nes=[b[i:i+2048] for i in range(0,len(b),2048)];start=next(i for i,r in enumerate(nes) if r[0x300]==1)
 port=subprocess.check_output([str(exe),str(mask),str(nes[start][0x1e]),str(nes[start][0x19])],text=True);(O/(label+'-port.csv')).write_text(port);core=list(csv.DictReader(io.StringIO(port)))
 changes=lambda address:[(i-start,nes[i][address]) for i in range(start+55,min(start+140,len(nes))) if nes[i][address]!=nes[i-1][address]]
 item={'input':label,'rng_initial_frame':nes[start][0x1e],'rng_initial_state':nes[start][0x19],'nes_status':changes(0x50),'nes_contact':changes(0x74),'nes_pose':changes(0x61),'nes_health':changes(0x398),'port_health':[(int(x['frame']),int(x['opp_health'])) for x,y in zip(core[1:],core) if x['opp_health']!=y['opp_health']],'port_action':[(int(x['frame']),int(x['mac'])) for x,y in zip(core[1:],core) if x['mac']!=y['mac']]};report.append(item);print(item,flush=True)
(O/'comparison.json').write_text(json.dumps(report,indent=2))
