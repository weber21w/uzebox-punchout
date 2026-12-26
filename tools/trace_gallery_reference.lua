-- FCEUX diagnostic: actual game state at the original sprite dispatcher.
local out = 'C:/uzebox-master/demos/PunchOut/build/nes-reference/'
local log = assert(io.open(out .. 'fceux-trace.tsv','w'))
local frame = 0
local targetfile=io.open(out..'target.txt','r')
local target=targetfile and tonumber(targetfile:read('*a')) or 0
if targetfile then targetfile:close() end
local forcefile=io.open(out..'force-code.txt','r')
local forcecode=forcefile and tonumber(forcefile:read('*a')) or nil
if forcefile then forcefile:close() end
local profiles={{0,0},{2,0},{5,48},{0,16},{1,0},{2,16},{3,0},{5,32},{4,16},{3,16},{0,32},{3,32},{4,48},{5,64}}
local seen = {}
local geom=assert(io.open(out..'geometry-trace.tsv','w'))
memory.registerwrite(0x80,function(addr,size,value)
  geom:write(frame,'\t',string.format('%04x',memory.getregister('pc')),'\t',value,'\n');geom:flush()
end)
local pending
local function save(name, data)
  local f=assert(io.open(out .. name,'wb')); f:write(data); f:close()
end
memory.registerexec(0xC890,function()
  if memory.readbyte(0xA0)==0 then return end
  local key=string.format('%02x-%02x-%02x-%02x-%02x-%02x',memory.readbyte(2),memory.readbyte(3),memory.readbyte(0x80),memory.readbyte(0xA0),memory.readbyte(0xA1),memory.readbyte(0xA9))
  if not seen[key] then
    seen[key]=true;pending=key
    save('pre-'..key..'.bin',memory.readbyterange(0,2048))
    log:write(frame,'\t',key,'\n');log:flush()
  end
end)
memory.registerexec(0xC88B,function()
  if pending then save('post-'..pending..'.bin',memory.readbyterange(0,2048));pending=nil end
end)
emu.speedmode('maximum')
for n=0,3599 do
  frame=n
  if n>=300 and target~=0 then
    memory.writebyte(1,target)
    memory.writebyte(2,profiles[target+1][1])
    memory.writebyte(3,profiles[target+1][2])
  end
  if n==2200 and forcecode then memory.writebyte(0x90,forcecode) end
  local buttons={}
  if n%300>=180 and n%300<184 then buttons.start=true end
  if n>1800 then buttons.A=n%20<3;buttons.B=n%20>=10 and n%20<13 end
  joypad.set(1,buttons)
  emu.frameadvance()
  if n%300==299 then
    save('fceux-ram-'..n..'.bin',memory.readbyterange(0,2048))
    gui.savescreenshotas(out..'fceux-'..n..'.png')
  end
end
log:close()
geom:close()
emu.exit()
