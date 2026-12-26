/* Preserve actor/priority semantics, select versioned field prep and keys. */
#define PO_NativeFightRows_AssemblyBuild PO_NativeFightRows_FieldBuild
#define PO_NativeReferee_Decode PO_NativeActor_Decode
#define PO_NativeMapperBatch_LineHigh PO_NativeFieldBatch_LineHigh
#include "NativeFightRowsFieldBase.inc"
