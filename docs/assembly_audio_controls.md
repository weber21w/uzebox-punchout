# Audio-control publication assembly

`publish` in `src/PlayableAudio.c` now copies the selected channel controls
with inline AVR assembly. Channel selection remains in C, including primary
effect priority, secondary effect ownership of pulse two and triangle, and
the crowd PCM override of the noise-mode byte. The existing timer-window wait
still precedes publication.

The assembly saves SREG, disables interrupts, copies the two four-byte pulse
groups and three-byte triangle group, then writes the noise controls and
selected mode. It restores the saved SREG before returning to C. All fourteen
control bytes are written once. Pointer inputs use early-clobber constraints;
the temporary and memory barrier are declared explicitly. The host C fallback
retains the preceding copy algorithm.

The interrupt-disabled section shrinks from 113 to 61 clocks. Sampled complete
publisher calls total 14,664 clocks versus 22,047 for the preceding version,
with TCNT1 already in the permitted window. Actual time spent waiting for that
window is excluded. The complete new publisher takes 112 to 132 clocks in
these cases; this is not a whole-game speedup claim.

`tools/test_audio_controls_assembly.py` runs the actual linked publisher for
6,400 cases. These cover all 256 meaningful channel-mask pairs, high mask bits,
all source byte values, four crowd-active values, both interrupt-enable states
and all SREG byte patterns. Independent references check channel priority and
every control byte. The test also checks source preservation, read/write
guards, the ABI and restoration of the saved status value. An optional prior
ELF supplies the cycle comparison. The instruction runner models I/O as data
addresses for this test; it does not simulate asynchronous interrupts.

```
python tools/test_audio_controls_assembly.py [prior-Playable.elf]
python tools/test_playable_publish_cycles.py
python tools/test_audio_assembly_emulator.py
```

The static timing test now uses the complete function's linked address range,
so instrumentation labels within the inline block do not truncate analysis.
Both publisher checks are part of future playable builds. The live test uses
the private emulator API on port 19001 and audits music and crowd PCM while
the native count-out celebration advances to results.

The cartridge uses 60,594 flash bytes, leaving 846 free. This saves 42 bytes.
Static SRAM remains 3,778 bytes, with 318 bytes before stack. The release
evidence and resource comparison are recorded in
`default/playable/audio-controls-assembly-release-validation.json`.

The live count-out fixture passes twelve audio checkpoints: all 912 inspected
PCM ring bytes retain the reference quantization, music states match, and the
crowd override remains active. The referee/victory animation reaches results
without SD reads during the celebration; all checked scanlines remain 1,820
clocks. This forced fixture is not a full-fight or TAS replay. Packaged SD
resources are byte-for-byte unchanged. Hardware remains untested.
