/* Select INSTEAD OF NativeFightRows.c. Preserve its joined producer, with
 * the guarded immutable solo-font resolver on previously unknown inputs.
 */
#include "NativeFightRows.h"
#include "NativeSoloMac.h"
#define PO_NativeRowExtended_Find PO_NativeSoloMac_Find
#define PO_NativeRowPredict_DecodeStorage PO_NativeSoloMac_Decode
#define PO_NativeRow_Foreground PO_NativeSoloMac_Foreground
#define PO_NativeDirectCommands_Row PO_NativeSoloMac_Row
#include "NativeFightRows.c"
