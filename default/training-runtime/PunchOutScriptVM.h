#pragma once

#include <uzebox.h>

#define PO_SCRIPT_VM_RESULT_IDLE              0
#define PO_SCRIPT_VM_RESULT_WAIT_MARKER       1
#define PO_SCRIPT_VM_RESULT_ADVANCED          2
#define PO_SCRIPT_VM_RESULT_COPY_0500         3
#define PO_SCRIPT_VM_RESULT_WRITE_0500        4
#define PO_SCRIPT_VM_RESULT_WRITE_ABS         5
#define PO_SCRIPT_VM_RESULT_LIMIT             6

#define PO_SCRIPT_VM_RAM_0311                 0x0311
#define PO_SCRIPT_VM_RAM_0500                 0x0500

#define PO_SCRIPT_VM_MAX_INNER_COMMANDS       8

typedef u8 (*PO_ScriptVmReadByte)(void *ctx, u16 addr);

typedef struct
{
	u8 enabled_30;
	u8 script_lo_31;
	u8 script_hi_32;
	u8 table_lo_33;
	u8 table_hi_34;
	u8 gate_37;

	u8 last_result;
	u8 last_marker;
	u8 last_opcode;
	u8 last_dest;
	u8 last_count;
	u16 last_src;
	u16 last_dst;
} PO_ScriptVM;

void PO_ScriptVM_Clear(PO_ScriptVM *vm);
void PO_ScriptVM_SetPointers(PO_ScriptVM *vm, u16 script_addr, u16 table_addr);
u8 PO_ScriptVM_RunProfileStep(PO_ScriptVM *vm, u8 *ram, u16 ram_size, void *ctx, PO_ScriptVmReadByte read_byte);
