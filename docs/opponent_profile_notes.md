# Opponent profile framework (v36)

v25 added an explicit C-side opponent profile layer for all six opponent body banks.
v26 upgraded bank 2 from named scaffold scripts to a ROM-derived scheduler VM path.
v30-v32 did the same for King Hippo's bank-1 scheduler/frame-command path.
v33 upgrades bank 3 from named scaffold scripts to a ROM-derived scheduler/frame-command path. v35 adds bank 4 Soda/Macho scheduler/frame/window/contact plumbing. v36 adds bank 5 Honda/Tyson scheduler/frame/window/contact plumbing.

Current profile statuses:

- `bank0_vm`: uses the decoded bank-0 selector/pattern/frame-command path.
- `bank1_vm`: uses King Hippo ROM-derived scheduler/pattern/frame-command data plus a provisional Hippo window/contact VM.
- `bank2_vm`: uses bank-2 ROM-derived scheduler/pattern/frame-command data plus provisional Von Kaiser / Great Tiger window/contact VMs.
- `bank3_vm`: uses bank-3 ROM-derived scheduler/pattern/frame-command data plus provisional Bald Bull / Mr. Sandman window/contact VMs.
- `bank4_vm`: uses bank-4 ROM-derived scheduler/pattern/frame-command data plus provisional Soda Popinski / Super Macho Man window/contact VMs.
- `bank5_vm`: uses bank-5 ROM-derived scheduler/pattern/frame-command data plus provisional Piston Honda / Mike Tyson window/contact VMs.
- `scaffold`: currently unused for the main known opponent banks; kept as a fallback for invalid/junk match state.

## Runtime fields

The debug renderer shows:

```text
PROF I S F L D
```

- `I` = profile ID
- `S` = script ID
- `F` = profile flags
- `L` = decoded/scaffold level
- `D` = rough difficulty bucket

## Profile status

```text
bank 0: Glass Joe / Don Flamenco      decoded through bank-0 VM path
bank 1: King Hippo                    ROM scheduler/frame-command + provisional Hippo rules
bank 2: Von Kaiser / Great Tiger      ROM scheduler/frame-command + provisional contact/window rules
bank 3: Bald Bull / Mr. Sandman       ROM scheduler/frame-command + provisional contact/window rules
bank 4: Soda / Super Macho Man        ROM scheduler/frame-command + provisional contact/window rules
bank 5: Piston Honda / Tyson          ROM scheduler/frame-command + provisional contact/window rules
```

Important: bank 3 is not final gameplay parity yet. v33 proves the scheduler and frame-command plumbing for Bald Bull / Mr. Sandman, but Bull Charge, counter-star windows, Sandman timing, and exact contact/damage/avoid rules still need a bank-3 window/contact VM.
