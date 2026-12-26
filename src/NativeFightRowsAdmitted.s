/* Exact actor admission, decode and conversion are now assembly adapters. */
#define PO_NativeFightRows_AssemblyBuild PO_NativeFightRows_AdmittedBuild
#define PO_NativeReferee_Find PO_NativeActor_Find
#define PO_NativeReferee_Decode PO_NativeActor_Decode
#define PO_NativeReferee_Row PO_NativeActor_Row
#define PO_NativeMapperBatch_LineHigh PO_NativeFieldBatch_LineHigh
#include "NativeFightRowsFieldBase.inc"
