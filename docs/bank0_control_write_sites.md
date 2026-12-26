# Bank-0/control write-site scan

Static scan for direct writes/modifies to `$35/$36/$37/$39/$3A/$3B/$3C/$3D/$90/$92` and `$0500-$058D`.

| PRG off | bank | CPU | op | target | note |
|---:|---:|---:|---|---|---|
| `$1A7E0` | `0D` | `$A7E0` | `STA zp` | `$90` |  |
| `$1ABCA` | `0D` | `$ABCA` | `STX zp` | `$36` | fight init clears $36 |
| `$1ABCC` | `0D` | `$ABCC` | `STX zp` | `$35` |  |
| `$1ABCF` | `0D` | `$ABCF` | `STX zp` | `$39` |  |
| `$1ABD6` | `0D` | `$ABD6` | `STX zp` | `$37` | fight init requests initial selector through $37=$80 |
| `$1B084` | `0D` | `$B084` | `STA zp` | `$37` | $B069 profile command writes $37 from script byte |
| `$1B0E4` | `0D` | `$B0E4` | `STA absx` | `$0500` |  |
| `$1B100` | `0D` | `$B100` | `STA absx` | `$0500` |  |
| `$1B13B` | `0D` | `$B13B` | `STA zp` | `$35` | $B139 stores selected action-set id in $35 |
| `$1B151` | `0D` | `$B151` | `STA zp` | `$3B` |  |
| `$1B156` | `0D` | `$B156` | `STA zp` | `$3C` |  |
| `$1B15A` | `0D` | `$B15A` | `STY zp` | `$3A` |  |
| `$1B15C` | `0D` | `$B15C` | `STY zp` | `$37` | $B139 clears $37 after selection |
| `$1B15F` | `0D` | `$B15F` | `STY zp` | `$39` | $B139 clears/sets $39 for selected stream |
| `$1B164` | `0D` | `$B164` | `STA abs` | `$0584` | $B139 copies scheduler row next-selector into $0584 |
| `$1B16A` | `0D` | `$B16A` | `STA abs` | `$0580` | $B139 copies scheduler row control byte into $0580/$0581 |
| `$1B16D` | `0D` | `$B16D` | `STA abs` | `$0581` |  |
| `$1B175` | `0D` | `$B175` | `STA abs` | `$0582` | $B139 copies scheduler row packed flags into $0582/$0583 |
| `$1B180` | `0D` | `$B180` | `STA abs` | `$0583` |  |
| `$1B188` | `0D` | `$B188` | `STA absy` | `$0585` | $B139 copies rest of scheduler row into $0585+Y |
| `$1B193` | `0D` | `$B193` | `STA zp` | `$36` | $B139 locks $36 with bit 7 after selection |
| `$1B19F` | `0D` | `$B19F` | `DEC zp` | `$39` |  |
| `$1B1A3` | `0D` | `$B1A3` | `INC zp` | `$39` | $B196 pre-dispatch increments wrapped timer |
| `$1B1AE` | `0D` | `$B1AE` | `INC zp` | `$3A` |  |
| `$1B1C1` | `0D` | `$B1C1` | `STX zp` | `$39` |  |
| `$1B1C3` | `0D` | `$B1C3` | `INC zp` | `$3A` |  |
| `$1B1C7` | `0D` | `$B1C7` | `STA zp` | `$90` | $B196 0N/2N frame-code handler writes $90 |
| `$1B1CB` | `0D` | `$B1CB` | `STA zp` | `$92` | $B196 0N/2N frame-code handler writes $92=1 |
| `$1B1D7` | `0D` | `$B1D7` | `STY zp` | `$3A` |  |
| `$1B1DF` | `0D` | `$B1DF` | `STX zp` | `$39` |  |
| `$1B1F0` | `0D` | `$B1F0` | `STA zp` | `$3A` |  |
| `$1B206` | `0D` | `$B206` | `STY zp` | `$3A` |  |
| `$1B208` | `0D` | `$B208` | `STA zp` | `$39` |  |
| `$1B237` | `0D` | `$B237` | `STY zp` | `$3A` |  |
| `$1B254` | `0D` | `$B254` | `STA zp` | `$36` | $B196 F1 unlock writes unlocked $36 |
| `$1B26C` | `0D` | `$B26C` | `INC zp` | `$3A` |  |
| `$1B26E` | `0D` | `$B26E` | `STA zp` | `$3D` | $B196 F3 loop-set writes $3D |
| `$1B273` | `0D` | `$B273` | `DEC zp` | `$3D` | $B196 F4 loop decrements $3D |
| `$1B34A` | `0D` | `$B34A` | `ASL zp` | `$90` |  |
| `$1B39F` | `0D` | `$B39F` | `STA absy` | `$0580` |  |
| `$1B3DE` | `0D` | `$B3DE` | `ASL zp` | `$90` |  |
| `$1B436` | `0D` | `$B436` | `STA zp` | `$90` |  |
| `$1B4D1` | `0D` | `$B4D1` | `STA zp` | `$36` | contact/control routine forces $36=$02, selecting action-set $07 |
| `$1B5A1` | `0D` | `$B5A1` | `STA zp` | `$90` |  |
| `$1B631` | `0D` | `$B631` | `STA zp` | `$90` |  |
| `$1B657` | `0D` | `$B657` | `STA zp` | `$90` |  |
| `$1BDC1` | `0D` | `$BDC1` | `ASL zp` | `$90` |  |
| `$1BDFB` | `0D` | `$BDFB` | `ASL zp` | `$90` |  |
| `$1C33F` | `0E` | `$C33F` | `STA zp` | `$90` |  |
| `$1C46D` | `0E` | `$C46D` | `STA zp` | `$90` |  |
| `$1C488` | `0E` | `$C488` | `INC zp` | `$92` |  |
| `$1C4FA` | `0E` | `$C4FA` | `DEC zp` | `$92` |  |
| `$1C535` | `0E` | `$C535` | `INC zp` | `$92` |  |
| `$1C546` | `0E` | `$C546` | `STA zp` | `$92` |  |
| `$1C58D` | `0E` | `$C58D` | `STX zp` | `$92` |  |
| `$1C59B` | `0E` | `$C59B` | `STX zp` | `$92` |  |
| `$1C5B3` | `0E` | `$C5B3` | `STX zp` | `$92` |  |
| `$1C5D4` | `0E` | `$C5D4` | `STX zp` | `$92` |  |
| `$1C5EC` | `0E` | `$C5EC` | `STA zp` | `$92` |  |
| `$1C5FD` | `0E` | `$C5FD` | `STA zp` | `$92` |  |
| `$1C61E` | `0E` | `$C61E` | `STX zp` | `$92` |  |
| `$1C6C0` | `0E` | `$C6C0` | `STA zp` | `$92` |  |
| `$1C7B8` | `0E` | `$C7B8` | `STA zp` | `$90` |  |
| `$1CA39` | `0E` | `$CA39` | `ASL zp` | `$90` |  |
| `$1CB00` | `0E` | `$CB00` | `ASL zp` | `$90` |  |
| `$1CDAA` | `0E` | `$CDAA` | `ASL zp` | `$90` |  |
| `$1CE15` | `0E` | `$CE15` | `ASL zp` | `$90` |  |
| `$1CF78` | `0E` | `$CF78` | `ASL zp` | `$90` |  |
| `$1CFE6` | `0E` | `$CFE6` | `ASL zp` | `$90` |  |
| `$1D1E0` | `0E` | `$D1E0` | `ASL zp` | `$90` |  |
| `$1D24C` | `0E` | `$D24C` | `ASL zp` | `$90` |  |
