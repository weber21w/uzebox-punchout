/* v126 prototype wrapper. The common RowReady point exposes only the
 * consumer's actual result to instruction observers, not an input oracle.
 * r24=bool,r14=Y,r16:17=caller row. Caller ABI still fully preserved.
 */
.section .text.PO_NativeStreamingForeground_Row,"ax",@progbits
.global PO_NativeStreamingForeground_Row
.hidden PO_NativeStreamingForeground_Row
.type PO_NativeStreamingForeground_Row,@function
PO_NativeStreamingForeground_Row:
 .irp reg,14,15,16,17
 push r\reg
 .endr
 mov r14,r22
 movw r16,r20
 call PO_NativeStreamingForeground_RowSlow
.global PO_NativeStreamingForeground_RowReady
.hidden PO_NativeStreamingForeground_RowReady
PO_NativeStreamingForeground_RowReady:
 .irp reg,17,16,15,14
 pop r\reg
 .endr
 ret
.size PO_NativeStreamingForeground_Row,.-PO_NativeStreamingForeground_Row
