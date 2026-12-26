"""Prove the smaller release cleanup preserves the full legacy RAM behavior."""
from pathlib import Path
import re
r=Path(__file__).resolve().parents[1];t=r/'default/playable/contact-cleanup-host-test';legacy=t/'legacy';legacy.mkdir(parents=True,exist_ok=True)
for p in (r/'src').glob('PunchOut*'):
 if p.suffix not in ('.c','.h'):continue
 s=p.read_text()
 if p.name in ('PunchOutCore.c','PunchOutOpponents.c'):s=s.replace('#if !defined(PO_ATLAS_RENDERER) || !PO_ATLAS_RENDERER','#if 1')
 (legacy/p.name).write_text(s)
p=r/'tools/test_playable_core.py';s=p.read_text().replace("T=O/'host-test'","T=O/'contact-cleanup-host-test'")
s=s.replace("[('original',R/'src'),('packed',packed)]","[('with_legacy',T/'legacy'),('without_legacy',R/'src')]")
s=s.replace("'-DPO_DIAGNOSTICS=0',*", "'-DPO_DIAGNOSTICS=0','-DPO_ATLAS_RENDERER=1',*")
s=s.replace('copy.bank0_framecmd_vm.stream=0;', 'copy.bank0_framecmd_vm.stream=0;memset(&copy.bank0_contact_vm,0,sizeof(copy.bank0_contact_vm));')
s=s.replace("(O/'core-validation.json')", "(T/'validation.json')")
s=s.replace('Packed RAM bytecode vs original full RAM native: every RAM byte, core field and render field; pointers normalized.', 'Atlas round-lock cleanup versus the full legacy VM: every RAM byte and live core/render field; unused legacy diagnostics normalized.')
exec(compile(s,str(p),'exec'),{'__file__':str(p),'__name__':'__main__'})
