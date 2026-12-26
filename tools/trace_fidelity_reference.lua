-- Natural first-bout baseline. Only controller inputs; no game RAM writes.
local script = debug.getinfo(1,"S").source:sub(2):gsub("\\","/")
local out = script:match("^(.*)/tools/") .. "/build/fidelity-reference/"
local ram = assert(io.open(out.."joe-ram.bin","wb"))
local log = assert(io.open(out.."joe-events.tsv","w"))
log:write("frame\tphase4\tround_active\topponent_state\tpose\ty\tmac_hp\topp_hp\tclock_min\tclock_sec\n")
local started=false
local intro_start=nil
emu.speedmode("maximum")
for frame=0,3599 do
 local buttons={}
 if not started and frame%300>=180 and frame%300<184 then buttons.start=true end
 joypad.set(1,buttons)
 emu.frameadvance()
 ram:write(memory.readbyterange(0,2048))
 if memory.readbyte(0x300)==128 and not intro_start then intro_start=frame end
 if memory.readbyte(0x300)==1 then started=true end
 log:write(frame,"\t",memory.readbyte(4),"\t",memory.readbyte(0x300),"\t",memory.readbyte(0x90),"\t",memory.readbyte(0xa1),"\t",memory.readbyte(0xb1),"\t",memory.readbyte(0x391),"\t",memory.readbyte(0x398),"\t",memory.readbyte(0x302),"\t",memory.readbyte(0x304)*10+memory.readbyte(0x305),"\n")
 if frame%120==119 or (intro_start and not started and frame-intro_start>=4 and (frame-intro_start)%4==0) then gui.savescreenshotas(out.."joe-"..frame..".png") end
 if frame%300==299 then log:flush();ram:flush() end
end
ram:close();log:close()
local done=assert(io.open(out.."done.txt","w"));done:write("3600 frames; natural boot, Start only, no RAM edits");done:close()
emu.exit()
