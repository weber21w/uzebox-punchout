# Fight-entry script handoff

The original starts the clock before the walk-in scripts finish. Capturing only
until RAM $300 becomes 1 truncated 14–37 updates, depending on the opponent.
`capture_bout_intros.py` now continues until the $B575–$B57D handshake releases
both scripts: Mac $50/$51 = $81/$80, opponent $90/$91 = $81/$00. The final motion
uses per-update captures except Sandman, whose 128 KB package keeps the existing
15 fps sampling cadence. All retain the original duration and script-completion
handshake. The preceding intro retains its existing 15 fps sampling.
Versioned caches refresh old captures while retaining their verified image prefix.

The resident scene's bytes 272–276 contain remaining minutes, remaining seconds,
and the two-byte fractional clock phase, followed by format tag 2. `scene_start`
reads this before the intro storage is reused and restores it after loading the
fight. This works on both 128 KB and larger SPI RAM configurations. The captured
entry remains noninteractive; Start can still skip it. No new per-frame SD reads
are introduced. Soda Popinski uses the stronger lossless packer already used by
Sandman so the longer motion can remain resident.

The core starts Mac at neutral-script request $81. The first update initializes
neutral and retains a held punch; the next update dispatches it with the current
Up/down input. Previously the TAS's first held B became a body punch one update
too early, instead of the original head punch.

Validation commands:

- `python tools/compare_tas_first_bout.py --entry-ready`
- `python tools/test_entry_scripts.py`
- `python tools/test_resident_intros.py`
- `python tools/test_bout_intros_emulator.py 0 8 11 12`

The default TAS comparison retains its earlier clock-start boundary. The explicit
`--entry-ready` report aligns at the original completion handshake, excludes the
noninteractive captured tail, and preserves elapsed clock phase. It does not
realign subsequent outcomes. Its RNG-aligned mode seeds only the original initial
counter/accumulator/previous buttons and remains a diagnostic, not proof of full
AVR TAS synchronization. Joe's opening hit now matches native tick 12, damage 5,
and health/hearts through the first 54 playable updates. Later recovery, combos,
and RNG-consumption differences remain to be fixed.

The decoder reuses the consumed 512-byte header and 768-byte palette as the last
five pages of its logical history ring. Clock metadata is copied into existing
scene scratch before those pages are reused. Physical mapping applies to output,
back-references, and playback reads; tests decode every byte through this mapping
and check that framebuffer, audio, command source, and packed fight remain intact.

The 128 KB emulator run verifies Joe, Soda Popinski, Sandman, and Macho Man with
zero SD reads through playback and handoff, 1820-cycle scanlines, intact fight
data, and 85 bytes of untouched stack. It also measures patch lateness: 6, 95,
107, and 31 fields respectively. Correct script completion does not establish
cycle-exact presentation timing; busy intro playback still needs optimization.
