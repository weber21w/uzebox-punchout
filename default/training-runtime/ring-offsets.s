	.file	"ring-offsets.c"
__SP_H__ = 0x3e
__SP_L__ = 0x3d
__SREG__ = 0x3f
__tmp_reg__ = 0
__zero_reg__ = 1
	.text
.global	offsets
	.section	.rodata
	.type	offsets, @object
	.size	offsets, 16
offsets:
	.word	835
	.word	850
	.word	836
	.word	837
	.word	830
	.word	831
	.word	829
	.word	838
	.ident	"GCC: (GNU) 7.3.0"
.global __do_copy_data
