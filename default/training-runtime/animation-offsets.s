	.file	"animation-offsets.c"
__SP_H__ = 0x3e
__SP_L__ = 0x3d
__SREG__ = 0x3f
__tmp_reg__ = 0
__zero_reg__ = 1
	.text
.global	offsets
	.section	.rodata
	.type	offsets, @object
	.size	offsets, 2
offsets:
	.word	1022
	.ident	"GCC: (GNU) 7.3.0"
.global __do_copy_data
