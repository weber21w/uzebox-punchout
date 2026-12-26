#!/usr/bin/env python3
"""Trace the v12 narrow $C291/$C4E7 frame-path VM.

This tool mirrors PunchOutFramePathVM.c. It does not try to render or play the
fight; it only shows how a completed $B457 contact arms $90/$92/$04FF and how
the modeled frame-path gates consume those bytes.
"""

RAM_SIZE = 0x800


def rb(ram, addr):
	return ram[addr] if 0 <= addr < RAM_SIZE else 0


def wb(ram, addr, value):
	if 0 <= addr < RAM_SIZE:
		ram[addr] = value & 0xFF


def arm_contact(ram):
	wb(ram, 0x0090, 0x01)
	wb(ram, 0x0092, 0x01)
	wb(ram, 0x04FD, 0x00)
	wb(ram, 0x04FE, 0x00)
	wb(ram, 0x04FF, rb(ram, 0x04FF) | 0x80)
	return "arm_contact"


def frame_c291(ram):
	a = rb(ram, 0x0090)
	if a == 0:
		return "c291_idle"
	if a == 0x81:
		if (rb(ram, 0x00AC) & 0x80) == 0:
			wb(ram, 0x04FE, 0)
			wb(ram, 0x00AC, 0)
			wb(ram, 0x04FF, rb(ram, 0x04FF) | 0x80)
		return "c291_81_arm"
	if a != 0x01:
		return "c291_idle"
	x = rb(ram, 0x04FD)
	if x != 0:
		x = (x - 1) & 0xFF
		if x == 0x80:
			x = 0
		wb(ram, 0x04FD, x)
		return "c291_04fd_trigger" if x == 0 else "c291_04fd_wait"
	if rb(ram, 0x00AC) == 0 or (rb(ram, 0x00AC) & 0x80):
		return "c291_idle"
	x = rb(ram, 0x04FE)
	if x != 0:
		wb(ram, 0x04FE, x - 1)
		return "c291_04fe_wait"
	cmpv = rb(ram, 0x00D2) >> 3
	if cmpv < (rb(ram, 0x04FF) & 0x7F):
		wb(ram, 0x04FD, rb(ram, 0x05B8))
		return "c291_compare_trigger"
	return "c291_compare_wait"


def frame_c4e7(ram):
	a = rb(ram, 0x0090)
	if a == 0:
		return "c4e7_idle"
	if a & 0x80:
		wb(ram, 0x0090, a & 0x7F)
		return "c4e7_clear_90_high"
	x = rb(ram, 0x004A)
	if x:
		x = (x - 1) & 0xFF
		if x == 0:
			wb(ram, 0x004B, 0)
			wb(ram, 0x004C, 0)
		wb(ram, 0x004A, x)
	x = (rb(ram, 0x0092) - 1) & 0xFF
	wb(ram, 0x0092, x)
	if x != 0:
		return "c4e7_92_wait"
	if a == 1:
		ff = rb(ram, 0x04FF)
		if ff & 0x80:
			ff &= 0x7F
			wb(ram, 0x04FF, ff)
			wb(ram, 0x00A1, (0x82 - ff - ff) & 0xFF)
			wb(ram, 0x00A0, 0x81)
	wb(ram, 0x0092, rb(ram, 0x0092) + 1)
	return "c4e7_trigger"


def main():
	ram = [0] * RAM_SIZE
	print("frame,event_c291,event_c4e7,90,92,04fd,04fe,04ff,a0,a1")
	print(f"0,{arm_contact(ram)},none,{rb(ram,0x90):02X},{rb(ram,0x92):02X},"
		f"{rb(ram,0x04FD):02X},{rb(ram,0x04FE):02X},{rb(ram,0x04FF):02X},"
		f"{rb(ram,0x00A0):02X},{rb(ram,0x00A1):02X}")
	for frame in range(1, 8):
		e1 = frame_c291(ram)
		e2 = frame_c4e7(ram)
		print(f"{frame},{e1},{e2},{rb(ram,0x90):02X},{rb(ram,0x92):02X},"
			f"{rb(ram,0x04FD):02X},{rb(ram,0x04FE):02X},{rb(ram,0x04FF):02X},"
			f"{rb(ram,0x00A0):02X},{rb(ram,0x00A1):02X}")


if __name__ == "__main__":
	main()
