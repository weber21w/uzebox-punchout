#include "PlayableStorage.h"
#include "PunchOutCombatData.h"
#include <avr/pgmspace.h>
/* ROM combo thresholds and Select refill rows; only this opponent is resident. */
#define combat_data (*(const u8 (*)[14][34])0x5023)
u8 PO_CombatDataByte(u8 match,u8 index){return PO_TableByte(&combat_data[match][index]);}
