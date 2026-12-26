# Table-word reader and fade-loop refinement

`PO_TableWord` in `src/PlayableStorage.c` uses a complete AVR assembly body,
with the existing C implementation retained for host builds. It reads the
low byte first, restores the source address from the stack, increments that
address with 16-bit wrap, and reads the high byte through the unchanged
`PO_TableByte` function. SPI directory lookup, cache invalidation and epoch
retries remain in that byte reader.

The wrapper saves only r28 across calls. The source address occupies two
temporary stack bytes during the first call; the second call needs only the
saved r28 byte. Its maximum temporary stack use is still three bytes,
excluding return addresses. Interrupts remain enabled as before.

The linked wrapper shrinks from 34 to 30 bytes and saves two cycles per word
read, excluding byte-reader work. It adds no static SRAM.
`tools/test_table_word_assembly.py` executes every linked wrapper instruction
with an adversarial byte-reader substitute that overwrites call-used
registers. Its 131,072 cases cover every 16-bit source address and every
possible returned word, including address 65535 wrapping to zero. Assertions
check read order, little-endian values, stack balance, ABI preservation and
absence of memory writes. This test is part of the playable build.

The palette loop in `src/playable_scenes.inc` now uses postincrement when
reading its destination. Unchanged colors skip the explicit pointer step.
Changed colors step back for the write, then restore the pointer. Code size
and changed-color cycle cost stay the same; each unchanged byte saves two
cycles. Across 401 comparison samples, complete fade-span execution drops
from 608,231 to 574,241 cycles. All 131,216 color, threshold and span cases
pass, including empty spans and memory guards.

The resulting build uses 60,576 flash bytes, leaving 864 bytes free. Static
SRAM remains 3,778 bytes, leaving 318 bytes before stack. The small wrapper
saving does not establish a large new flash budget for features.

Reproduce the linked checks with:

```
python tools/test_table_word_assembly.py [prior-Playable.elf]
python tools/test_fade_assembly.py [prior-Playable.elf]
```

The optional `--elf PATH` argument selects an isolated trial. Release evidence
is recorded in `default/playable/table-word-assembly-release-validation.json`.

The live AVR post-bout fixture passes the original palette sequence, music
continuity, silent profile, scrolling without SD reads and next-scene handoff.
Completion-point measurements retain exactly eight VSYNCs and eight scene
clock ticks between fade levels. Sampled scanlines remain 1,820 clocks without
overruns. Packaged SD resources are byte-for-byte unchanged. These fixtures
do not establish full-fight TAS parity or hardware validation.
