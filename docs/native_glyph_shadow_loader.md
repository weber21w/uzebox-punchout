# Physical glyph loading in assembly (v101)

NativeGlyphLoad.s replaces PunchOutNativeGlyphBand.c in the component build.
It reads the same live 211-byte nametable shadow, including the three-part
Mac victory-foot strip, the fixed palette prefix and mutable referee
attributes. Invalid pointers, actors and bands return0 before the frame.
Valid calls save eight registers and reserve three attribute bytes. No
new static/caller/SPI allocation or interrupt exclusion is introduced.

The actor is deliberately reloaded after scratch writes. The original C
permits its glyph structure to overlap caller scratch, so an initial actor
snapshot would change behavior for those inputs. The attribute loop writes
pairs in their original order, with the same quadrant extraction. Bank/high
are ignored by Load as in C. Tiles/palettes/count/first are committed in the
same final structure, and all provider reads retain their byte order.
Original sources remain unchanged as independent references.

Both fresh C references versus integrated assembly pass12,050 raw calls:
7,168 (all256 bands, two actors, all14 images),4,096 seeded live-shadow cases,
512 invalid actors,20 NULL glyphs,20 NULL scratch pointers,234 owned glyph/
scratch aliases. Seed0x4699901;17 received-byte corruption/epoch retries.
Exact complete scratch/glyph/status/error, entire SPI image and payload read
trace, ABI/SP/r1 and guards match. Digest:
a6368e7abb3c10cd1cfd7823dfaea750c1f84dfbacc6a4b965b7ec73d4614337.
C/ASM direct stack28/26 bytes on both compilers. Corpus clocks
2,643,253/1,816,329 (GCC7.3),2,611,289/1,820,222 (GCC16.1). This is a
non-LTO C reference comparison, not a whole-game speed measurement.

Final Sandman cap90 cold/warm clocks1,085,153/436,620 or1,048,030/435,556:
940/952 clocks below v100. SPI remains13,994/4,266. Text27,990/28,320;
loaded component63,298/63,158; extent65,298/64,898; data2+BSS35. This adds
4/56 flash bytes to v100 while moving another critical operation into ASM.
Native calibrated font/map/bridge bytes and addresses remain exact. Private
gap differences are14/12 CALL/JMP operands with identical named targets.

The parser/line corpus also repeats16,532 exact C/ASM comparisons, digest
313fb213a16d8d95c34f7bcd207813bae0f2c9037e180a7da9dc9e8a68941179.
Its C/ASM peak is85/69 or83/72, down8/7 candidate bytes fromv100. Full
preparation stack remains238/234 for roster and273/288 for referee. Public
row peaks220/235; Visit old/new194/194 or207/207, unchanged. The full-field
diff repeats120cases/117complete/17,106rows/14,839reuses and the same three
rejections. All56 roster cases save940..1,051 or952 clocks; all8 referee
cases save937 or952. Worst referee totals1,695,239/1,758,871.

Final verification is recorded by tools/verify_native_v101.py after all
final matrix jobs finish. It requires original-C raw load proof,16,532
parser/line cases,128 real preparations/18,432 rows/587 faults per compiler,
all14 matches/two colors,referee,all25 capacities,packed SRAM and actual
transfer/CPU/callback faults,whole-field/public-row differential coverage.

This is not a playable full-speed release. Production PO_NATIVE_VIDEO=0;
dist/128k/PUNCHOUT.UZE remains SHA256
d3584c9497e66482d4c140782105e3934d1fcbde7243d0d9edf92bd9210de4ea.
Final target fit, physical field469/live HUD/crowd/original pixels, complete
movement/game states, normal/SLOW whole bouts and full ISR/SPI admission
remain unproved here. The component excludes full game/core/original font,
frontend/audio/fullISR/boot/concurrent stack. C LineState/wrappers/readers
still remain. Goal ACTIVE / INCOMPLETE. Deliver only one padded PUNCHOUT.UZE
with packrom dependency= embedded assets and no EEPROM/runtime sidecars.
