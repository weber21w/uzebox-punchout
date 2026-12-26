/* Preserve v80 semantics, replace the final actor conversion adapter by ASM. */
#define PO_NativeFightRows_AssemblyBuild PO_NativeFightRows_PlacedBuild
#define PO_NativeReferee_Decode PO_NativeActor_Decode
#define PO_NativeReferee_Row PO_NativeActor_Row
#define PO_NativeMapperBatch_LineHigh PO_NativeFieldBatch_LineHigh
#include "NativeFightRowsFieldBase.inc"
