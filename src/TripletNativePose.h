#pragma once
#include <stdint.h>

/* Native pose directory: low nine count bits are program length; higher bits
 * are parent pose+1, or zero for the existing full three-plane LZ format.
 * Parent IDs may precede or follow children; depth is at most three. Dead compositor
 * scratch holds the path; no persistent RAM or recursive calls are needed.
 * On epoch change, return0 and restart the complete operation before publish.
 * Patch offset words reserve bits9/10 for add/stride3; FFFF,0 terminates.
 */
uint8_t PO_TripletNativePose(uint32_t base,uint8_t pose,uint8_t height,uint8_t epoch);
