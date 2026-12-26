/* Exact edge/referee producer with the immutable admitted per-field mapper. */
#include "NativeReferee.h"
#define PO_NativeFightRows_EdgeBuild PO_NativeFightRows_MapperBuild
#define PO_NativeSoloMac_Find PO_NativeReferee_Find
#define PO_NativeSoloMac_Decode PO_NativeReferee_Decode
#define PO_NativeSoloMac_Row PO_NativeReferee_Row
#include "NativeFightRowsMapperBase.inc"
