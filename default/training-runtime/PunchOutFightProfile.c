#include "PlayableStorage.h"
#include <avr/pgmspace.h>
#include "PunchOutCore.h"
#define timeline0 (*(const u8 (*)[193/sizeof(u8)])0x67f9)
#define timeline1 (*(const u8 (*)[193/sizeof(u8)])0x6738)
#define timeline2 (*(const u8 (*)[195/sizeof(u8)])0x6675)
#define timeline3 (*(const u8 (*)[184/sizeof(u8)])0x65bd)
#define timeline4 (*(const u8 (*)[184/sizeof(u8)])0x6505)
#define timeline5 (*(const u8 (*)[199/sizeof(u8)])0x643e)
#define timeline6 (*(const u8 (*)[242/sizeof(u8)])0x634c)
#define timeline7 (*(const u8 (*)[190/sizeof(u8)])0x628e)
#define timeline8 (*(const u8 (*)[210/sizeof(u8)])0x61bc)
#define timeline9 (*(const u8 (*)[208/sizeof(u8)])0x60ec)
#define timeline10 (*(const u8 (*)[203/sizeof(u8)])0x6021)
#define timeline11 (*(const u8 (*)[220/sizeof(u8)])0x5f45)
#define timeline12 (*(const u8 (*)[184/sizeof(u8)])0x5e8d)
#define timeline13 (*(const u8 (*)[193/sizeof(u8)])0x5dcc)
static const u8 *Timeline(u8 match){switch(match){case 0:return timeline0;case 1:return timeline1;case 2:return timeline2;case 3:return timeline3;case 4:return timeline4;case 5:return timeline5;case 6:return timeline6;case 7:return timeline7;case 8:return timeline8;case 9:return timeline9;case 10:return timeline10;case 11:return timeline11;case 12:return timeline12;case 13:return timeline13;default:return timeline0;}}

/* Offline records preserve the ROM's timed writes; the clock counts down. */
void PO_FightProfileFrame(PunchOutCore *po) {
 const u8 *data=Timeline(po->current_match);
 data+=PO_TableWord(data+(po->round-1)*2);
 u16 at=PO_RamRead8(po,0x31)|((u16)PO_RamRead8(po,0x32)<<8);
 if(!at || PO_RamRead8(po,0x30)!=po->round) {
  PO_RamWrite8(po,0x30,po->round);at=96;
  for(u8 i=0;i<96;++i)PO_RamWrite8(po,0x5A0+i,PO_TableByte(data+i));
  PO_RamWrite8(po,0x36,0);
 }
 u8 timer=12+po->clock_min*60+po->clock_sec;
 while(PO_TableByte(data+at) && timer<=PO_TableByte(data+at)) {
  ++at;u8 selector=PO_TableByte(data+at++),n=PO_TableByte(data+at++);
  if(selector)PO_RamWrite8(po,0x37,selector);
  while(n--) {u8 dest=PO_TableByte(data+at++);PO_RamWrite8(po,0x500+dest,PO_TableByte(data+at++));}
 }
 PO_RamWrite8(po,0x31,at);PO_RamWrite8(po,0x32,at>>8);
}
