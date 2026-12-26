#pragma once
#include <uzebox.h>

/* Native bank $0B:$8319 state/animation command processor. Uses NES RAM,
 * including $50-$5B, $60/$61, attack/defense bytes and sound requests.
 * Caller supplies at least $4CA bytes. This does not poll input, resolve
 * contacts, spend hearts/stars, render poses, or schedule hit-stop. */
#define PO_MAC_SEQUENCE_OK 0
#define PO_MAC_SEQUENCE_BAD_MEMORY 1
#define PO_MAC_SEQUENCE_BAD_COMMAND 2
#define PO_MAC_SEQUENCE_LIMIT 3
u8 PO_MacSequence_Frame(u8 *ram, u16 ram_size);
