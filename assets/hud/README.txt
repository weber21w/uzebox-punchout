fight-hud.png is the editable 240x16 source for the short fight HUD.
Build with: python -B tools/build_crowd_playable.py --stage-training --hud-16
The normal build never overwrites this PNG.

Edit at native size, using a nearest-neighbor pencil with no antialiasing.
Use the exact colors already in the image. They are RGB332 display colors.
The current fast renderer accepts the existing 108 three-pixel patterns;
the build reports unsupported patterns rather than changing your art.

The game overlays stars, hearts, life bars and time on rows 4..11. Their
positions stay fixed. Score and round state still run internally. Captured
entrances preserve their animated digits/bars, applying edits to the static
HUD and following the original palette fades.

This PNG affects fight/entrance HUD graphics only, not other scene art.
