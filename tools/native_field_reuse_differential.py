# Inserted inside the real-SPI runner's main; uses its ABI/bounds/IO assertions.
candidate=(program,symbols,flash)
cc='gcc16' if int(subprocess.check_output([tool('avr-gcc'),'-dumpversion'],text=True).split('.')[0])>=16 else 'avr'
folder=ROOT/f'build/native-field-reuse-spi-{cc}-v106'
reference_report=json.loads(bind(folder/'validation.json'));assert reference_report['passed']
for path,h in reference_report['source_bindings'].items():bind(path,h)
rp,rs=load(folder/'field.elf');bind(folder/'field.elf');rf=bind(folder/'field.bin').ljust(65536,b'\0');ref=(rp,rs,rf)
base=int.from_bytes(memory[STATE:STATE+4],'little')+cfg[9]*832
baseline_state=bytes(memory[STATE:STATE+12]);baseline_cfg=bytes(cfg);baseline_oam=bytes(memory[OAM:OAM+256])
planned=[];direct_counts={};direct_digest=hashlib.sha256();direct_recoveries=0
random_cases=random.Random(0x46910701)
def case(op,label,**changes):planned.append((op,label,changes))
def changed_cfg(i,v,n=1):
    c=bytearray(baseline_cfg);c[i:i+n]=v.to_bytes(n,'little');return bytes(c)
for op in ('Init','Probe','Prepare','Commit'):case(op,'valid')
# All scalar byte boundaries; command/row/zero/blank word limits separately.
for op in ('Probe','Prepare','Commit'):
    for i,values in {0:(0,11,13,14,255),1:(0,7,8,16,17,255),2:(0,31,32,255),3:(0,3,4,255),4:(0,255),5:(0,255),6:(0,1,2,255),7:(0,7,255),8:(0,1,255),9:(0,1,2,255),10:(0,48,49,64,65,255),11:(0,1,2,255)}.items():
        for v in values:case(op,'config-scalar',cfg=changed_cfg(i,v))
    for i,values in {12:(0,64016,64017,65535),23:(0,1,32767,32768,65535),25:(0,1,65535),27:(0,1,16383,16384,65535)}.items():
        for v in values:case(op,'config-word',cfg=changed_cfg(i,v,2))
    addresses=[65536+int.from_bytes(cfg[12:14],'little')]+[int.from_bytes(cfg[i:i+3],'little') for i in (14,17,20,29)]
    sizes=(1520,3168,288,1,22)
    for j,(offset,size) in enumerate(zip((12,14,17,20,29),sizes)):
        candidates=[0,65536-size,65537-size,65535,65536,131072-size,131073-size,131071,131072,0xffffff]
        for k,at in enumerate(addresses):
            if j!=k:candidates.extend((at,at+sizes[k]-1,at-size+1,at+sizes[k]))
        candidates.extend((int.from_bytes(baseline_state[:4],'little'),130464,130487,130488))
        for at in sorted(set(candidates)):
            if j==0:
                if not 65536<=at<131072:continue
                case(op,'source-range-overlap',cfg=changed_cfg(offset,at-65536,2))
            else:case(op,'source-range-overlap',cfg=changed_cfg(offset,at,3))
    for i,values in {7:(0,90,91,255),8:(0,1,2,3,4,255),9:(0,1,2,3,255),10:(0,1,2,255),11:(0,1,2,255)}.items():
        for v in values:case(op,'prior-state',state_change=(i,bytes((v,))))
    for at in (0,65536-1664,65536-1663,131072-1664,131072-1663,131072,0xffffffff):case(op,'state-base',state_change=(0,at.to_bytes(4,'little')))
    for null in range(1,6 if op=='Probe' else 5):case(op,'NULL-argument',null=null)
    for opened,owner in ((0,0),(0,1),(1,0),(1,1),(1,2),(1,255)):case(op,'admission',opened=opened,owner=owner)
# Every meaningful persisted slot byte; exact tag / OAM / shadow comparisons.
for i in range(802):case('Probe','persisted-byte',raw_change=(base+i,bytes((image[base+i]^128,))))
for i in range(256):case('Probe','OAM-byte',oam_change=(i,128))
for i in range(211):case('Probe','shadow-byte',raw_change=(7962+i,bytes((image[7962+i]^128,))))
for i in range(0,288,2):case('Commit','invalid-source-tag',raw_change=(int.from_bytes(cfg[17:20],'little')+i,b'\xfe\xff'))
for i in range(4):
    for v in (0,1,128,255):case('Commit','field-byte',field_change=(i,v))
for i in range(24):
    for bit in (1,128):case('Init','directory-byte',raw_change=(130464+i,bytes((image[130464+i]^bit,))))
for match in (0,11,13,14,255):case('Init','match-boundary',match=match)
for null in (1,):case('Init','NULL-argument',null=null)
# Valid-CRC directory range boundaries exercise Init's atomic output separately.
for at in (0,65536-1664,65536-1663,65536,128800,128801,130464,131072-1664,131072,0xffffff):
    from allocate_native_field_reuse import directory
    case('Init','directory-base',raw_change=(130464,directory(11,at)))
# Interrupt first/middle/last physical payload byte of EVERY successful transfer.
transfers={
    'Init': [('read',24),('write',5),('write',5)],
    'Probe':[('read',n) for n in (37,128,128,211,211,8,1,128,128,32,128,128,32,2)],
    'Prepare':[('write',5),('write',32),('write',128),('write',128),('read',211),('write',211),('write',2)],
    'Commit':[('read',32),('read',1),('read',128),('read',128),('read',32),('write',128),('write',128),('write',32),('write',2),('write',4),('write',2),('write',1)]}
for op,entries in transfers.items():
    totals={'read':0,'write':0}
    for i,(kind,length) in enumerate(entries):
        case(op,'provider-error',io_fail=i+1)
        for offset in sorted(set((1,(length+1)//2,length))):
            for event in ('epoch','close','owner'):case(op,'physical-interruption',interrupt=(kind,totals[kind]+offset,event))
        totals[kind]+=length
for n in range(128):
    op=random_cases.choice(('Probe','Prepare','Commit'));c=bytearray(baseline_cfg)
    for _ in range(1+n%4):c[random_cases.randrange(32)]=random_cases.randrange(256)
    case(op,'seeded-config',cfg=bytes(c))
for number,(op,label,changes) in enumerate(planned):
    test_image=bytearray(image);c=changes.get('cfg',baseline_cfg);oam=bytearray(baseline_oam);st=bytearray(baseline_state)
    st[7]=91;st[9]=2 if op=='Commit' else 1
    if 'state_change' in changes:i,v=changes['state_change'];st[i:i+len(v)]=v
    if 'raw_change' in changes:i,v=changes['raw_change'];test_image[i:i+len(v)]=v
    if 'oam_change' in changes:i,v=changes['oam_change'];oam[i]^=v
    input_field=bytearray(field if op=='Commit' else b'\xa5'*4)
    if 'field_change' in changes:i,v=changes['field_change'];input_field[i]=v
    null=changes.get('null',0);io_fail=changes.get('io_fail',0);interrupt=changes.get('interrupt');results=[]
    for target in (ref,candidate):
        program,symbols,flash=target;initial=bytearray(65536);initial[0x5d:0x5f]=(4351).to_bytes(2,'little');initial[0x22]=0xb5
        ds,de=(symbols[n]&65535 for n in ('__data_start','__data_end'));initial[ds:de]=flash[symbols['__data_load_start']:symbols['__data_load_start']+de-ds]
        restore(initial,test_image);put('po_epoch',91);put('po_native_prepare_open',changes.get('opened',1));put('po_native_source_front',changes.get('owner',baseline_cfg[9]^1));put('field_test_fail_at',io_fail,2)
        mem[STATE:STATE+12]=st;mem[CFG:CFG+32]=c;mem[OAM:OAM+256]=oam;mem[WORK-1:WORK+449]=b'\xa5'*450;mem[FIELD-1:FIELD+5]=b'\xa5'*6;mem[FIELD:FIELD+4]=input_field
        args={24:STATE&255,25:STATE>>8,22:CFG&255,23:CFG>>8,20:(FIELD if op=='Commit' else OAM)&255,21:(FIELD if op=='Commit' else OAM)>>8,18:WORK&255,19:WORK>>8}
        if op=='Probe':args.update({16:FIELD&255,17:FIELD>>8})
        if op=='Init':args={24:STATE&255,25:STATE>>8,22:changes.get('match',11),20:7,21:0}
        if null:lo=(24,22,20,18,16)[null-1];args[lo]=args[lo+1]=0
        fault=interrupt;seen=False
        status,_=call(op,args)
        result=(status,bytes(mem[STATE:STATE+12]),bytes(mem[WORK:WORK+448]),bytes(mem[FIELD:FIELD+4]),tuple(bus.reads),tuple(bus.stores),hashlib.sha256(bus.image).digest(),value('field_test_io_count',2),seen)
        if interrupt:assert seen and not status,(number,op,label,'event not observed')
        if io_fail:assert not status,(number,op,label,'provider failure accepted')
        fault=None
        results.append(result)
    assert results[0]==results[1],(number,op,label,changes,[(r[0],r[1].hex(),r[7:]) for r in results],next((i for i,(a,b) in enumerate(zip(results[0],results[1])) if a!=b),None))
    direct_counts[op+':'+label]=direct_counts.get(op+':'+label,0)+1
    direct_digest.update(op.encode()+label.encode()+repr(changes).encode()+repr(results[0]).encode())
    if number%128==0:print('PASS exact field C/ASM',number,'/',len(planned),flush=True)
program,symbols,flash=candidate;fault=None
for path in (ROOT/'tools/native_field_reuse_differential.py',ROOT/'tools/test_native_field_reuse_fuzz.py'):bind(path)
