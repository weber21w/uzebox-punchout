/* CRC-checked sector reads with the CRC calculation overlapped with SPI.
 * Initialization, FAT traversal, commands and release stay in bootloader
 * 5.0.06+. No bootloader flash or card contents are changed. */
#include <avr/io.h>
#include <util/crc16.h>
#include <bootlib.h>
extern uint32_t TMI_FS_GetSector(sdc_struct_t *);
extern uint8_t TMI_SD_Command(uint8_t,uint32_t);
extern uint8_t TMI_SD_WaitFF(void);
extern void TMI_SD_Release(void);

uint8_t FS_Read_Sector_Fast(sdc_struct_t *fs){
    if(!(fs->flags&SDC_FLAGS_INIT))return 1;
    uint32_t address=TMI_FS_GetSector(fs);if(!(fs->flags&SDC_FLAGS_SDHC))address<<=9;
    SPCR=_BV(MSTR)|_BV(SPE);SPSR=_BV(SPI2X);
    uint8_t error=0;
    for(uint8_t attempt=0;attempt<2;++attempt){
        error=2;
        if(!TMI_SD_Command(17,address)){
            error=3;
            if(TMI_SD_WaitFF()==254){
                uint16_t crc=0;uint8_t *out=fs->bufp;SPDR=255;
                for(uint16_t n=512;n;--n){
                    while(!(SPSR&_BV(SPIF)));
                    uint8_t value=SPDR;SPDR=255;*out++=value;
                    crc=_crc_xmodem_update(crc,value);
                }
                while(!(SPSR&_BV(SPIF)));
                uint16_t received=(uint16_t)SPDR<<8;SPDR=255;
                while(!(SPSR&_BV(SPIF)));
                received|=SPDR;
                error=crc==received || (fs->flags&SDC_FLAGS_CRCOFF)?0:4;
            }
        }
        TMI_SD_Release();if(!error)break;
    }
    return error;
}
