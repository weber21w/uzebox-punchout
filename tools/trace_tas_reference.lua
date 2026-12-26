-- Observe FCEUX movie playback; never override its controller input.
local script=debug.getinfo(1,"S").source:sub(2):gsub("\\","/")
local out=script:match("^(.*)/tools/").."/build/fidelity-reference/tas/"
local ram=assert(io.open(out.."ram.bin","wb"))
local log=assert(io.open(out.."events.tsv","w"))
log:write("frame\temu_frame\tmatch\tround\tphase\tclock_active\tmac_hp\topp_hp\topponent_down\tmac_status\n")
local previous=-1
emu.speedmode("maximum")
for frame=0,66160 do
 emu.frameadvance()
 -- Full RAM through the first bout; compact state afterward for route checks.
 if frame<8000 then ram:write(memory.readbyterange(0,2048)) end
 log:write(frame,"\t",emu.framecount(),"\t",memory.readbyte(1),"\t",memory.readbyte(6),"\t",memory.readbyte(4),"\t",memory.readbyte(0x300),"\t",memory.readbyte(0x391),"\t",memory.readbyte(0x398),"\t",memory.readbyte(5),"\t",memory.readbyte(0x50),"\n")
 if memory.readbyte(1)~=previous then previous=memory.readbyte(1);gui.savescreenshotas(out.."match-"..frame.."-"..previous..".png") end
 if frame%1000==999 then log:flush();ram:flush();local f=assert(io.open(out.."progress.txt","w"));f:write(frame);f:close() end
end
ram:close();log:close();gui.savescreenshotas(out.."final.png")
local f=assert(io.open(out.."done.txt","w"));f:write("66161 frames observed; movie owns controller input");f:close()
emu.exit()
