#pragma once

#include <uzebox.h>

/*
 * RAM aliases gathered from the supplied Mike Tyson's Punch-Out!! RAM map.
 *
 * These constants are intentionally raw-address oriented.  The C port keeps a
 * 2 KiB NES-style RAM image so translated fixed-bank/opponent routines can
 * keep using original addresses while the Uzebox renderer reads a higher-level
 * render state.
 */

#define PO_RAMMAP_CURRENT_MATCH                         0x0001
#define PO_RAMMAP_OPPONENT_ROM_BANK                     0x0002
#define PO_RAMMAP_OPPONENT_MATCHUP_PART                 0x0003
#define PO_RAMMAP_INITIALIZE_FIGHT                      0x0004
#define PO_RAMMAP_OPPONENT_KNOCKED_DOWN                 0x0005
#define PO_RAMMAP_ROUND                                 0x0006
#define PO_RAMMAP_MAC_LOSSES                            0x000A
#define PO_RAMMAP_PASSWORD_USED                         0x000B

#define PO_RAMMAP_MAC_SPRITE_X_1                        0x0011
#define PO_RAMMAP_SCREEN_REDRAW_OFFSET                  0x0013
#define PO_RAMMAP_MAC_SPRITE_X_2                        0x0015
#define PO_RAMMAP_DRAW_MAC_SPRITES                      0x0016
#define PO_RAMMAP_DRAW_OPPONENT_SPRITES                 0x0017
#define PO_RAMMAP_BUTTON_ID                             0x0019
#define PO_RAMMAP_INITIALIZE_FIGHT_SCREEN               0x001B
#define PO_RAMMAP_FIGHT_START_SEQUENCE                  0x001C

#define PO_RAMMAP_OPPONENT_FIGHT_INIT                   0x0030
#define PO_RAMMAP_ACTIONSET_FLAGS                       0x0036
#define PO_RAMMAP_ACTIONSET_REQUEST                     0x0037
#define PO_RAMMAP_OPPONENT_PATTERN_INIT                 0x0038
#define PO_RAMMAP_OPPONENT_ACTION_TIMER                 0x0039
#define PO_RAMMAP_OPPONENT_NEXT_ACTION                  0x003A
#define PO_RAMMAP_OPPONENT_ACTION_SET                   0x003B
#define PO_RAMMAP_PATTERN_FRAME_CODE                    0x0090
#define PO_RAMMAP_FRAMECMD_STATE_91                     0x0091
#define PO_RAMMAP_FRAMECMD_DELAY_92                     0x0092
#define PO_RAMMAP_FRAMECMD_PC_93                        0x0093
#define PO_RAMMAP_FRAMECMD_PTR_LO_94                    0x0094
#define PO_RAMMAP_FRAMECMD_PTR_HI_95                    0x0095
#define PO_RAMMAP_FRAMECMD_LOOP_96                      0x0096
#define PO_RAMMAP_FRAMECMD_STATE_97                     0x0097
#define PO_RAMMAP_FRAMECMD_BRANCH_SELECT_98             0x0098
#define PO_RAMMAP_FRAMECMD_REPEAT_A_9A                  0x009A
#define PO_RAMMAP_FRAMECMD_REPEAT_B_9B                  0x009B
#define PO_RAMMAP_FRAMECMD_RETURN_PC_9D                 0x009D
#define PO_RAMMAP_FRAMECMD_RETURN_PTR_LO_9E             0x009E
#define PO_RAMMAP_FRAMECMD_RETURN_PTR_HI_9F             0x009F
#define PO_RAMMAP_FRAMECMD_A0                           0x00A0
#define PO_RAMMAP_FRAMECMD_A1                           0x00A1
#define PO_RAMMAP_FRAMECMD_A2                           0x00A2
#define PO_RAMMAP_FRAMECMD_AC                           0x00AC
#define PO_RAMMAP_MAC_CAN_PUNCH                         0x00BC
#define PO_RAMMAP_FRAMECMD_D2                           0x00D2

#define PO_RAMMAP_MUSIC_VICTORY_HINT                    0x00F2

#define PO_RAMMAP_SAVED_PASSWORD_START                  0x0110
#define PO_RAMMAP_SAVED_PASSWORD_END                    0x0119
#define PO_RAMMAP_CURRENT_PASSWORD_START                0x0120
#define PO_RAMMAP_CURRENT_PASSWORD_END                  0x0129
#define PO_RAMMAP_ANOTHER_WORLD_CIRCUIT_FLAG            0x013E
#define PO_RAMMAP_CURRENT_PASSWORD_FONT_START           0x0140
#define PO_RAMMAP_CURRENT_PASSWORD_FONT_END             0x0149
#define PO_RAMMAP_CURRENT_PASSWORD_SPACED_START         0x0150
#define PO_RAMMAP_CURRENT_PASSWORD_SPACED_END           0x015B

#define PO_RAMMAP_CLOCK_ACTIVE                          0x0300
#define PO_RAMMAP_CLOCK_TEMP_STOP                       0x0301
#define PO_RAMMAP_CLOCK_MINUTE                          0x0302
#define PO_RAMMAP_CLOCK_TENTHS                          0x0304
#define PO_RAMMAP_CLOCK_SECONDS                         0x0305
#define PO_RAMMAP_CLOCK_SUB_1                           0x0306
#define PO_RAMMAP_CLOCK_SUB_2                           0x0307
#define PO_RAMMAP_ROUND_ONE_FLAG                        0x0308
#define PO_RAMMAP_NEXT_CLOCK_MINUTE                     0x030C
#define PO_RAMMAP_NEXT_CLOCK_TENTHS                     0x030D
#define PO_RAMMAP_NEXT_CLOCK_SECOND                     0x030E

#define PO_RAMMAP_NEXT_HEARTS_TENS                      0x0321
#define PO_RAMMAP_NEXT_HEARTS_ONES                      0x0322
#define PO_RAMMAP_HEARTS_TENS                           0x0323
#define PO_RAMMAP_HEARTS_ONES                           0x0324
#define PO_RAMMAP_HEART_LOSS_INIT                       0x0325
#define PO_RAMMAP_HEARTS_TENS_SPRITE                    0x0326
#define PO_RAMMAP_HEARTS_ONES_SPRITE                    0x0327
#define PO_RAMMAP_PINK_REMAINING                        0x0328

#define PO_RAMMAP_STAR_CAPABLE                          0x0340
#define PO_RAMMAP_MAC_UPPERCUT_INIT                     0x0341
#define PO_RAMMAP_MAC_STARS                             0x0342
#define PO_RAMMAP_GET_STAR_TIMER                        0x0343
#define PO_RAMMAP_GET_STAR_INIT                         0x0344
#define PO_RAMMAP_STAR_PUNCH_THRESHOLD                  0x0347
#define PO_RAMMAP_UPPERCUT_DODGE_THRESHOLD              0x0348
#define PO_RAMMAP_STOP_GET_STAR_ANIMATION               0x0349
#define PO_RAMMAP_MAC_STARS_PLUS_40                     0x034A

#define PO_RAMMAP_MAC_HEALTH_INIT                       0x0390
#define PO_RAMMAP_MAC_NEXT_ENERGY                       0x0391
#define PO_RAMMAP_MAC_CURRENT_ENERGY                    0x0392
#define PO_RAMMAP_MAC_ENERGY_BAR                        0x0393
#define PO_RAMMAP_MAC_ENERGY_LOSS_INIT                  0x0394
#define PO_RAMMAP_MAC_GETUP_ENERGY                      0x0397
#define PO_RAMMAP_OPPONENT_NEXT_HEALTH                  0x0398
#define PO_RAMMAP_OPPONENT_CURRENT_HEALTH               0x0399
#define PO_RAMMAP_OPPONENT_HEALTH_BAR                   0x039A
#define PO_RAMMAP_OPPONENT_HEALTH_LOSS_INIT             0x039B
#define PO_RAMMAP_OPPONENT_DAMAGE_COUNTER               0x039C
#define PO_RAMMAP_OPPONENT_GETUP_HEALTH                 0x039E

#define PO_RAMMAP_MAC_LANDED_PUNCHES                    0x03B1
#define PO_RAMMAP_MAC_KNOCKDOWNS_FIGHT                  0x03D0
#define PO_RAMMAP_OPPONENT_KNOCKDOWNS_FIGHT             0x03D1
#define PO_RAMMAP_WHO_HIT_LAST                          0x03D2
#define PO_RAMMAP_MAC_KNOCKDOWNS_ROUND1                 0x03DD
#define PO_RAMMAP_MAC_KNOCKDOWNS_ROUND2                 0x03DE
#define PO_RAMMAP_MAC_KNOCKDOWNS_ROUND3                 0x03DF

#define PO_RAMMAP_SCORE_CHANGE_ALLOWED                  0x03E0
#define PO_RAMMAP_SCORE_INC_HUNDRED_THOUSANDS           0x03E1
#define PO_RAMMAP_SCORE_INC_TEN_THOUSANDS               0x03E2
#define PO_RAMMAP_SCORE_INC_THOUSANDS                   0x03E3
#define PO_RAMMAP_SCORE_INC_HUNDREDS                    0x03E4
#define PO_RAMMAP_SCORE_INC_TENS                        0x03E5
#define PO_RAMMAP_SCORE_INC_ONES                        0x03E6
#define PO_RAMMAP_SCORE_INIT                            0x03E7
#define PO_RAMMAP_SCORE_HUNDRED_THOUSANDS               0x03E8
#define PO_RAMMAP_SCORE_TEN_THOUSANDS                   0x03E9
#define PO_RAMMAP_SCORE_THOUSANDS                       0x03EA
#define PO_RAMMAP_SCORE_HUNDREDS                        0x03EB
#define PO_RAMMAP_SCORE_TENS                            0x03EC
#define PO_RAMMAP_SCORE_ONES                            0x03ED
#define PO_RAMMAP_SCORE_SPRITE_CHANGE_INIT              0x03F0
#define PO_RAMMAP_SCORE_SPRITE_HUNDRED_THOUSANDS        0x03F1
#define PO_RAMMAP_SCORE_SPRITE_TEN_THOUSANDS            0x03F2
#define PO_RAMMAP_SCORE_SPRITE_THOUSANDS                0x03F3
#define PO_RAMMAP_SCORE_SPRITE_HUNDREDS                 0x03F4
#define PO_RAMMAP_SCORE_SPRITE_TENS                     0x03F5
#define PO_RAMMAP_SCORE_SPRITE_ONES                     0x03F6

#define PO_RAMMAP_FRAMECMD_TARGET_X                     0x04D0
#define PO_RAMMAP_FRAMECMD_TARGET_Y                     0x04D1
#define PO_RAMMAP_FRAMECMD_STEP_X                       0x04D2
#define PO_RAMMAP_FRAMECMD_STEP_Y                       0x04D3
#define PO_RAMMAP_FRAMEPATH_04FD                        0x04FD
#define PO_RAMMAP_FRAMEPATH_04FE                        0x04FE
#define PO_RAMMAP_FRAMEPATH_04FF                        0x04FF

#define PO_RAMMAP_ACTIONSET_ROW_0580                    0x0580
#define PO_RAMMAP_ACTIONSET_ROW_0581                    0x0581
#define PO_RAMMAP_ACTIONSET_ROW_0582                    0x0582
#define PO_RAMMAP_ACTIONSET_ROW_0583                    0x0583
#define PO_RAMMAP_ACTIONSET_ROW_0584                    0x0584
#define PO_RAMMAP_ACTIONSET_ROW_0585                    0x0585
#define PO_RAMMAP_ACTIONSET_ROW_0586                    0x0586
#define PO_RAMMAP_ACTIONSET_ROW_0587                    0x0587
#define PO_RAMMAP_FRAMECMD_05B8                         0x05B8
#define PO_RAMMAP_FRAMECMD_05B9                         0x05B9
#define PO_RAMMAP_FRAMECMD_05BA                         0x05BA
#define PO_RAMMAP_FRAMECMD_05BB                         0x05BB
#define PO_RAMMAP_FRAMECMD_05BC                         0x05BC

#define PO_RAMMAP_CONTROLLER1_A                         0x06A0
#define PO_RAMMAP_CONTROLLER2_A                         0x06A1
#define PO_RAMMAP_CONTROLLER1_B                         0x06A2
#define PO_RAMMAP_CONTROLLER2_B                         0x06A3
#define PO_RAMMAP_CONTROLLER1_C                         0x06A4
#define PO_RAMMAP_CONTROLLER2_C                         0x06A5
#define PO_RAMMAP_CONTROLLER1_D                         0x06A6
#define PO_RAMMAP_CONTROLLER2_D                         0x06A7

#define PO_RAMMAP_MUSIC_CH1_DURATION                    0x0700
#define PO_RAMMAP_MUSIC_CH2_DURATION                    0x0701
#define PO_RAMMAP_MUSIC_CH3_DURATION                    0x0702
#define PO_RAMMAP_SOUND_FX                              0x0715

#define PO_MATCH_RAM_GLASS_JOE                          0x00
#define PO_MATCH_RAM_VON_KAISER                         0x01
#define PO_MATCH_RAM_PISTON_HONDA_MINOR                 0x02
#define PO_MATCH_RAM_DON_FLAMENCO_MAJOR                 0x03
#define PO_MATCH_RAM_KING_HIPPO                         0x04
#define PO_MATCH_RAM_GREAT_TIGER                        0x05
#define PO_MATCH_RAM_BALD_BULL_MAJOR                    0x06
#define PO_MATCH_RAM_PISTON_HONDA_WORLD                 0x07
#define PO_MATCH_RAM_SODA_POPINSKI                      0x08
#define PO_MATCH_RAM_BALD_BULL_WORLD                    0x09
#define PO_MATCH_RAM_DON_FLAMENCO_WORLD                 0x0A
#define PO_MATCH_RAM_MR_SANDMAN                         0x0B
#define PO_MATCH_RAM_SUPER_MACHO_MAN                    0x0C
#define PO_MATCH_RAM_MIKE_TYSON                         0x0D
#define PO_MATCH_RAM_ATTRACT_BALD_BULL                  0x13
#define PO_MATCH_RAM_ANOTHER_KING_HIPPO                 0x14
#define PO_MATCH_RAM_ANOTHER_GREAT_TIGER                0x15
#define PO_MATCH_RAM_ANOTHER_PISTON_HONDA               0x16
#define PO_MATCH_RAM_ANOTHER_SODA_POPINSKI              0x17
#define PO_MATCH_RAM_ANOTHER_BALD_BULL                  0x18
#define PO_MATCH_RAM_ANOTHER_DON_FLAMENCO               0x19
#define PO_MATCH_RAM_ANOTHER_MR_SANDMAN                 0x1A
#define PO_MATCH_RAM_ANOTHER_SUPER_MACHO_MAN            0x1B
#define PO_MATCH_RAM_ANOTHER_MIKE_TYSON                 0x1C

#define PO_HIT_LAST_NONE                                0x00
#define PO_HIT_LAST_OPPONENT                            0x81
#define PO_HIT_LAST_MAC                                 0x82
