## PunchOut for Uzebox

.DEFAULT_GOAL := all

PROJECT = PunchOutUze
MCU = atmega644
TARGET = $(PROJECT).elf
CC = avr-gcc
OBJCOPY = avr-objcopy
SIZE = avr-size
PYTHON ?= python3

KERNEL_DIR = ../../kernel

VIDEO_MODE ?= 3

KERNEL_OPTIONS = -DVIDEO_MODE=$(VIDEO_MODE) -DINTRO_LOGO=0 -DNO_EEPROM_FORMAT=1
KERNEL_OPTIONS += -DSOUND_MIXER=0 -DENABLE_MIXER=0
KERNEL_OPTIONS += -DCONTROLLERS_VSYNC_READ=1

COMMON = -mmcu=$(MCU)
CFLAGS = $(COMMON)
CFLAGS += -I"$(KERNEL_DIR)"
CFLAGS += -Wall -gdwarf-2 -std=gnu99 -DF_CPU=28636360UL
CFLAGS += -Os -fsigned-char -ffunction-sections -fdata-sections
CFLAGS += -ffreestanding -fomit-frame-pointer -mcall-prologues
CFLAGS += $(KERNEL_OPTIONS)

LDFLAGS = $(COMMON)
LDFLAGS += -Wl,--gc-sections

SRC = \
	src/main.c \
	src/PunchOutCore.c \
	src/PunchOutTables.c \
	src/PunchOutMatchSelect.c \
	src/PunchOutOpponentProfile.c \
	src/PunchOutFightGraphics.c \
	src/PunchOutRomFacts.c \
	src/PunchOutBank0Generated.c \
	src/PunchOutBank0Streams.c \
	src/PunchOutBank0Scheduler.c \
	src/PunchOutBank1Scheduler.c \
	src/PunchOutBank1FrameCommands.c \
	src/PunchOutBank1WindowVM.c \
	src/PunchOutBank1ContactVM.c \
	src/PunchOutBank2Scheduler.c \
	src/PunchOutBank3Scheduler.c \
	src/PunchOutBank4Scheduler.c \
	src/PunchOutBank5Scheduler.c \
	src/PunchOutBank0FrameCommands.c \
	src/PunchOutBank2FrameCommands.c \
	src/PunchOutBank3FrameCommands.c \
	src/PunchOutBank4FrameCommands.c \
	src/PunchOutBank5FrameCommands.c \
	src/PunchOutBank3WindowVM.c \
	src/PunchOutBank4WindowVM.c \
	src/PunchOutBank5WindowVM.c \
	src/PunchOutBank3ContactVM.c \
	src/PunchOutBank4ContactVM.c \
	src/PunchOutBank5ContactVM.c \
	src/PunchOutBank2WindowVM.c \
	src/PunchOutBank2ContactVM.c \
	src/PunchOutBank1Streams.c \
	src/PunchOutBank2Streams.c \
	src/PunchOutBank3Streams.c \
	src/PunchOutBank4Streams.c \
	src/PunchOutBank5Streams.c \
	src/PunchOutActionSetVM.c \
	src/PunchOutControlVM.c \
	src/PunchOutContactVM.c \
	src/PunchOutFramePathVM.c \
	src/PunchOutFrameCommandVM.c \
	src/PunchOutGameplayRam.c \
	src/PunchOutRewardVM.c \
	src/PunchOutMacActionVM.c \
	src/PunchOutInput.c \
	src/PunchOutMacSequence.c \
	src/PunchOutNativeRewards.c \
	src/PunchOutNativeContact.c \
	src/PunchOutNativeFight.c \
	src/PunchOutNativeOpponent.c \
	src/PunchOutFightContactVM.c \
	src/PunchOutRoundFlow.c \
	src/PunchOutRefereeVM.c \
	src/PunchOutPatternVM.c \
	src/PunchOutScriptVM.c \
	src/PunchOutOpponents.c \
	src/PunchOutRenderStub.c

OBJ = $(SRC:.c=.o)

all: playable

.PHONY: playable scaffold
playable:
	$(MAKE) -C default playable PYTHON="$(PYTHON)"

scaffold: graphics-bridge-check $(PROJECT).hex size

.PHONY: all clean size graphics-bridge-check host-test spi-video-assets spi-video-candidates spi-video-spans spi-video-schedule spi-video-reference spi-video-finalize spi-video-resolve spi-raster-test spi-span-test spi-fight-pixels spi-fight-assets-test

graphics-bridge-check:
	PYTHONDONTWRITEBYTECODE=1 $(PYTHON) tools/generate_live_fight_graphics_bridge.py --check

host-test: graphics-bridge-check
	PYTHONDONTWRITEBYTECODE=1 $(PYTHON) tools/test_live_fight_graphics_bridge.py
	PYTHONDONTWRITEBYTECODE=1 $(PYTHON) tools/test_live_fight_stream_oam_sequences.py
	PYTHONDONTWRITEBYTECODE=1 $(PYTHON) tools/test_spi_fight_scanlines.py
	PYTHONDONTWRITEBYTECODE=1 $(PYTHON) tools/test_spi_fight_latch_candidates.py
	PYTHONDONTWRITEBYTECODE=1 $(PYTHON) tools/test_mmc2_latch_schedule.py
	PYTHONDONTWRITEBYTECODE=1 $(PYTHON) tools/test_spi_fight_literal_spans.py
	PYTHONDONTWRITEBYTECODE=1 $(PYTHON) tools/test_spi_literal_raster_schedule.py
	PYTHONDONTWRITEBYTECODE=1 $(PYTHON) tools/test_spi_raster_harness.py
	PYTHONDONTWRITEBYTECODE=1 $(PYTHON) tools/test_spi_span_harness.py
	PYTHONDONTWRITEBYTECODE=1 $(PYTHON) tools/test_spi_fight_assets.py

spi-raster-test:
	PYTHONDONTWRITEBYTECODE=1 $(PYTHON) tools/test_spi_raster_harness.py

spi-span-test:
	PYTHONDONTWRITEBYTECODE=1 $(PYTHON) tools/test_spi_span_harness.py

spi-video-assets: spi-video-candidates spi-video-spans spi-video-schedule
	PYTHONDONTWRITEBYTECODE=1 $(PYTHON) tools/compile_spi_fight_scanlines.py
	PYTHONDONTWRITEBYTECODE=1 $(PYTHON) tools/analyze_spi_video_mode.py

spi-video-candidates:
	PYTHONDONTWRITEBYTECODE=1 $(PYTHON) tools/compile_spi_fight_latch_candidates.py

spi-video-spans:
	PYTHONDONTWRITEBYTECODE=1 $(PYTHON) tools/compile_spi_fight_literal_spans.py

spi-video-schedule: spi-video-spans
	PYTHONDONTWRITEBYTECODE=1 $(PYTHON) tools/analyze_spi_literal_raster_schedule.py

# Optional ROM-backed steps. Override PUNCHOUT_ROM for a different local path.
PUNCHOUT_ROM ?= assets/punchout.nes
FIGHT_BG_FETCH_CSV ?= build/fight_bg_fetches.csv
SPI_FIGHT_OPPONENT ?= King Hippo
SPI_FIGHT_OUTPUT ?= build/fight-assets/king-hippo

spi-fight-pixels:
	PYTHONDONTWRITEBYTECODE=1 $(PYTHON) tools/build_spi_fight_assets.py "$(PUNCHOUT_ROM)" --opponent "$(SPI_FIGHT_OPPONENT)" --out "$(SPI_FIGHT_OUTPUT)"

spi-fight-assets-test:
	PYTHONDONTWRITEBYTECODE=1 $(PYTHON) tools/test_spi_fight_assets.py --rom "$(PUNCHOUT_ROM)"
	PYTHONDONTWRITEBYTECODE=1 $(PYTHON) tools/test_spi_fight_asset_files.py

spi-video-finalize: spi-video-candidates
	PYTHONDONTWRITEBYTECODE=1 $(PYTHON) tools/finalize_spi_fight_pixels.py "$(PUNCHOUT_ROM)"

spi-video-resolve: spi-video-candidates
	PYTHONDONTWRITEBYTECODE=1 $(PYTHON) tools/resolve_spi_fight_with_bg_latches.py "$(PUNCHOUT_ROM)" "$(FIGHT_BG_FETCH_CSV)" --prove-initial-independent

spi-video-reference: spi-video-assets
	PYTHONDONTWRITEBYTECODE=1 $(PYTHON) tools/render_spi_fight_reference.py --state 10

%.o: %.c
	$(CC) $(CFLAGS) -MD -MP -c $< -o $@

$(TARGET): $(OBJ)
	$(CC) $(LDFLAGS) $(OBJ) -o $@

$(PROJECT).hex: $(TARGET)
	$(OBJCOPY) -O ihex -R .eeprom $< $@

size: $(TARGET)
	$(SIZE) --format=avr --mcu=$(MCU) $(TARGET)

clean:
	rm -f $(OBJ) $(SRC:.c=.d) $(TARGET) $(PROJECT).hex

-include $(SRC:.c=.d)

# ROM differential test for native controller history and fight selection.
# Separate from graphics tests: no renderer or emulator process required.
.PHONY: gameplay-input-test referee-decision-test
HOST_CC ?= gcc
gameplay-input-test:
	$(PYTHON) tools/test_mac_input_rom.py --cc "$(HOST_CC)"

referee-decision-test:
	HOST_CC="$(HOST_CC)" $(PYTHON) -B tools/test_referee_decision.py