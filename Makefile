# The clean-room distribution: the allowlisted tools, and the VBIOS, PCI option ROM, built from
# src/rom/ with NASM and run in the emulator.
#   make tools NASM=/path/to/nasm-3.02
#   make vbios-86c764   (build/video/rein/86c764.vbi with the Trio64's PCI IDs, 5333:8811: the
#                        32 KB image twice in the 64 KB file, so a board may map either half, ROM-4)
#   make vbios-86c764 VENDOR=0x10B7 DEVICE=0x9055   (the same for another card's IDs)
#   make vbios-86c764 MCLK=60   (the memory clock in MHz, 50 to 70, default 50; nearest PLL setting)
#   make vbios   (the same as make vbios-86c764)
#   make vbios-86c764-test   (build the ROM, then run the emulator tests in src/emu/rom_test.py)
#   make vbios-86c765   (build/video/rein/86c765.vbi for the Trio64V+: a copy of 86c764.vbi, as
#                        one image serves both chips, which share the PCI IDs 5333:8811, POST-43)
#   make vbios-86c765-test   (the emulator tests of rom_test.py on it, with the Trio64V+ model)
#   make typecheck   (mypy on our Python code, then src/funclen.py: no function over 120 lines;
#                     python.md; needs pip install .[typecheck])
#   make check   (build the tools and the ROM, then run the emulator suite, src/emu/tests.py -t clean,
#                 on it; ROM=<image> runs it on another image, CHIP=764x another chip model)
#   make vbios-86c764-diag   (build/diag/video/rein/vbios-86c764-diag.vbi: the ROM with the
#                             register check of s3trio64.asm diag, for a real card; in a ROM set
#                             of its own, build/diag/, as 86Box with -R build may find only the
#                             clean ROM under build/video/)
#   make clean   (empty build/, so the next make rebuilds the tools and the ROM)
#   make return-export DIR=../out ROM=build/video/rein/86c764.vbi [CARDLOGS=folder] [QUESTIONS=file]
#                (the return export to the dirty side, return/return_export.py; the questions file
#                 is return/dirty-side-questions.md unless QUESTIONS names another; ALLOW_MODIFIED=1
#                 makes a trial export of a modified tree, not to be handed over)
#   make fonts   (fetch Gil's FNTCOL16 fonts into build/fonts/ and build the 9x14 and 9x16
#                 alternate tables; FONTZIP=path uses a local copy of the archive)
# NASM 3.02 is needed (nasm 3.01 assembles "jmp near" as a short jump and shifts the ROM header).
# the bundled NASM 3.02 (nasm/, or unpacked from the tarball if that is here) if present, else nasm
# from PATH; the tarball is not in git (the ci_files release asset)
NASM_TGZ ?= nasm-3.02-linux-x86_64.tgz
NASM_SHA256 ?= 000d9032d2cdd225cd92b884e3e3352fae2f2d3af0157c1de8c4a0a33d7a6952
NASM_LOCAL = nasm/nasm-3.02/nasm
NASM ?= $(if $(wildcard $(NASM_LOCAL) $(NASM_TGZ)),$(NASM_LOCAL),nasm)
# a NASM path with a slash is made absolute: the VALIDATE rule runs in its own folder
NASMBIN := $(if $(findstring /,$(NASM)),$(abspath $(NASM)),$(NASM))
COMMON = src/tools/common
INCS = $(wildcard $(COMMON)/*.inc)
# the tools this distribution can build: each needs all of its source and includes, and a file held
# by a leak review is not in the distribution (MANIFEST.txt), so neither is a tool that needs it
TOOLS = build/VALIDATE.COM build/VBESHOW.COM build/VGASHOW.COM build/EGASHOW.COM build/CGASHOW.COM build/DACDUMP.COM build/VGALOG.COM build/VGAREGS.COM build/VGAREGSW.EXE build/NEXTNAME.COM build/RUNTESTS.BAT build/ZIP.EXE
VBIOS = build/video/rein/86c764.vbi
VBIOS765 = build/video/rein/86c765.vbi
DIAGBIOS = build/diag/video/rein/vbios-86c764-diag.vbi
# the ROM source: s3trio64.asm and the .inc files it includes, in src/rom and its topic folders
ROM_INCS = $(wildcard src/rom/*.inc src/rom/*/*.inc)
# PAD (the file size in KB, the image in every 32 KB block) is not a prerequisite of $(VBIOS):
# after changing it, make clean first
PAD ?= 64
# the memory clock POST loads, in MHz, 50 to 70 (build.py --mclk; the nearest PLL setting is taken,
# POST-23: MCLK=60 gives 59.96 MHz); build/mclk.txt builds the ROM again when it changes
MCLK ?= 50
# make check: the tests at a time, and the chip the emulator models (tests.py --chip)
JOBS ?= $(shell nproc 2>/dev/null || echo 1)
CHIP ?= 764p
FONTS = build/fonts/VGA-ROM.F08 build/fonts/VGA-ROM.F14 build/fonts/VGA-ROM.F16 \
        build/fonts/ROM8X16.BIN build/fonts/ALT9X14.BIN build/fonts/ALT9X16.BIN
NOTICE = build/COPYLEFT.TXT build/FONTS.TXT
# the commit the sign-on names (build.py): the last commit that changed src/rom, not HEAD, so a
# commit elsewhere leaves the image as it was (issue #34); build/sha.txt changes when it does, so a
# new src/rom commit or a change in src/rom builds the ROM again
SHA := $(shell git log -1 --format=%H -- src/rom 2>/dev/null | cut -c1-8)$(shell git diff --quiet HEAD -- src/rom 2>/dev/null || echo +)
# the same for the tools (version.inc: VERSION-GITSHA on their first line), "+" when src/tools has
# changes not committed; build/toolsha.txt builds them again when it changes. VERSION=x overrides
# the base version of version.inc
TOOLSHA := $(shell git rev-parse --short=8 HEAD 2>/dev/null)$(shell git diff --quiet HEAD -- src/tools 2>/dev/null || echo +)
TOOLDEFS = $(if $(TOOLSHA),-DGITSHA="'$(TOOLSHA)'") $(if $(VERSION),-DVERSION="'$(VERSION)'")

all: tools build/TOOLS.ZIP vbios-86c764 vbios-86c765 $(NOTICE)

# the bundled NASM 3.02: unpacked from the tarball once its SHA-256 matches
$(NASM_LOCAL): $(NASM_TGZ)
	echo "$(NASM_SHA256)  $(NASM_TGZ)" | sha256sum -c
	tar xzf $(NASM_TGZ) $@
	touch $@

# the tools and the ROM need NASM 3.02 (tools.md); the assembler is checked before the first one is built
nasm-check: $(if $(filter $(NASM_LOCAL),$(NASM)),$(NASM_LOCAL))
	@"$(NASMBIN)" -v | grep -q 'version 3\.02' || \
	  { echo "NASM 3.02 needed, $(NASM) is: $$("$(NASMBIN)" -v)" >&2; exit 1; }

$(TOOLS) $(VBIOS) $(DIAGBIOS): | nasm-check

build:
	mkdir -p build

build/VALIDATE.COM: src/tools/validate/validate.asm src/tools/validate/vgaref.inc $(INCS) build/toolsha.txt | build
	cd src/tools/validate && "$(NASMBIN)" -f bin $(TOOLDEFS) -i../common/ -o ../../../$@ validate.asm

build/VBESHOW.COM: src/tools/vbeshow/vbeshow.asm $(INCS) build/toolsha.txt | build
	"$(NASMBIN)" -f bin $(TOOLDEFS) -i$(COMMON)/ -o $@ $<

# the standard mode viewers: one body (common/stdshow.inc), each tool its modes and scan lines
build/VGASHOW.COM: src/tools/vgashow/vgashow.asm $(INCS) build/toolsha.txt | build
	"$(NASMBIN)" -f bin $(TOOLDEFS) -i$(COMMON)/ -o $@ $<

build/EGASHOW.COM: src/tools/egashow/egashow.asm $(INCS) build/toolsha.txt | build
	"$(NASMBIN)" -f bin $(TOOLDEFS) -i$(COMMON)/ -o $@ $<

build/CGASHOW.COM: src/tools/cgashow/cgashow.asm $(INCS) build/toolsha.txt | build
	"$(NASMBIN)" -f bin $(TOOLDEFS) -i$(COMMON)/ -o $@ $<

build/DACDUMP.COM: src/tools/dacdump/dacdump.asm $(INCS) build/toolsha.txt | build
	"$(NASMBIN)" -f bin $(TOOLDEFS) -i$(COMMON)/ -o $@ $<

# VGALOG, the INT 10h logger
build/VGALOG.COM: src/tools/vgalog/vgalog.asm $(INCS) build/toolsha.txt | build
	"$(NASMBIN)" -f bin $(TOOLDEFS) -i$(COMMON)/ -o $@ $<

# VGAREGS (DOS) and VGAREGSW (Windows 9x console), the register snapshot
build/VGAREGS.COM: src/tools/vgaregs/vgaregs.asm $(INCS) build/toolsha.txt | build
	"$(NASMBIN)" -f bin $(TOOLDEFS) -i$(COMMON)/ -o $@ $<

build/VGAREGSW.EXE: src/tools/vgaregs/vgaregsw.asm $(INCS) build/toolsha.txt | build
	"$(NASMBIN)" -f bin $(TOOLDEFS) -i$(COMMON)/ -o $@ $<

# NEXTNAME, the name of RUNTESTS.BAT's next results archive (RESULTS\<chip>_<nnn>.ZIP)
build/NEXTNAME.COM: src/tools/nextname/nextname.asm $(INCS) build/toolsha.txt | build
	"$(NASMBIN)" -f bin $(TOOLDEFS) -i$(COMMON)/ -o $@ $<

# RUNTESTS.BAT, the test run (VALIDATE, VBESHOW /R, VGASHOW /R, EGASHOW /R and CGASHOW /R under
# VGALOG, VGAREGS snapshots): copied next to the tools
build/RUNTESTS.BAT: src/tools/runtests.bat | build
	cp $< $@

# ZIP.EXE (Info-ZIP for DOS): RUNTESTS.BAT packs its results into RESULTS\<chip>_<nnn>.ZIP with it
build/ZIP.EXE: src/tools/ZIP.EXE | build
	cp $< $@

tools: $(TOOLS)

# the tools in one flat archive, to copy to the DOS machine
build/TOOLS.ZIP: $(TOOLS)
	rm -f $@
	zip -j -q $@ $^

build/sha.txt: FORCE | build
	@echo '$(SHA)' | cmp -s - $@ || echo '$(SHA)' > $@

build/mclk.txt: FORCE | build
	@echo '$(MCLK)' | cmp -s - $@ || echo '$(MCLK)' > $@

build/toolsha.txt: FORCE | build
	@echo '$(TOOLSHA)' | cmp -s - $@ || echo '$(TOOLSHA)' > $@

# the ROM goes where 86Box finds it with -R build: build/video/rein/ is its place in a ROM set
build/video/rein:
	mkdir -p $@

# the VBIOS, PCI option ROM: the 32 KB image in every 32 KB block of PAD KB (ROM-4); VENDOR/DEVICE = another card's IDs
# (the image has the Trio64's, 5333:8811)
# the ROM fonts: Gil's FNTCOL16 from its public origin, checked against the allowlist hashes,
# and the 9-dot alternate tables built from them
# (one rule for all three files, grouped target)
$(FONTS) build/fonts/COPYLEFT.TXT &: src/rom/gilfonts.py | build
	python3 src/rom/gilfonts.py -o build/fonts $(if $(FONTZIP),--zip "$(FONTZIP)")

fonts: $(FONTS)

# Gil's notice ships next to the ROM, with FONTS.TXT: which glyphs are his, unmodified, and that
# the narrowed 8x16 glyphs and the 9x14 alternates are our modification
build/COPYLEFT.TXT: build/fonts/COPYLEFT.TXT
	cp $< $@

build/FONTS.TXT: src/rom/FONTS.TXT | build
	cp $< $@

# the rm: 86c764p-hi.vbi (the image in the upper half alone) is no longer built, as both halves now
# hold the image (ROM-4), and 86c764p.vbi is now 86c764.vbi (the image serves the 86C764-P and the
# 86C764X alike); a stale copy from an older build would fail the 86Box ROM check
$(VBIOS): src/rom/s3trio64.asm $(ROM_INCS) src/rom/build.py $(FONTS) build/sha.txt build/mclk.txt | build/video/rein
	python3 src/rom/build.py --nasm "$(NASMBIN)" --fonts build/fonts -o $@ --pad $(PAD) --mclk $(MCLK) $(if $(VENDOR),--vendor $(VENDOR)) $(if $(DEVICE),--device $(DEVICE))
	rm -f build/video/rein/86c764p-hi.vbi build/video/rein/86c764p.vbi

vbios-86c764: $(VBIOS) $(NOTICE)

# the Trio64V+ (86C765) target: the same image under the chip's name (POST-43: one ROM for the
# Trio64 and the Trio64V+, the system BIOS loads it on either by 5333:8811), so a card run or a
# flash names the chip it is for; VENDOR/DEVICE/MCLK/PAD as for $(VBIOS), which it copies
$(VBIOS765): $(VBIOS)
	cp $< $@

vbios-86c765: $(VBIOS765) $(NOTICE)

build/diag/video/rein:
	mkdir -p $@

$(DIAGBIOS): src/rom/s3trio64.asm $(ROM_INCS) src/rom/build.py $(FONTS) build/sha.txt build/mclk.txt | build/diag/video/rein
	python3 src/rom/build.py --nasm "$(NASMBIN)" --fonts build/fonts -o $@ --pad $(PAD) --mclk $(MCLK) --diag $(if $(VENDOR),--vendor $(VENDOR)) $(if $(DEVICE),--device $(DEVICE))

vbios-86c764-diag: $(DIAGBIOS) $(NOTICE)

vbios: vbios-86c764

# the ROM version a.b.c (src/rom/build.py VERSION): c up by one, once in each pull request that
# changes src/rom; a and b are set by hand
rom-bump:
	python3 src/rom/build.py --bump

vbios-86c764-test: $(VBIOS)
	python3 src/emu/rom_test.py $(VBIOS)

vbios-86c765-test: $(VBIOS765)
	python3 src/emu/rom_test.py $(VBIOS765) --chip 765

# the return export (cleanroom-facts/s3/cleanroom/return-export.md): the ROM, its build record,
# the emulator test output, the card logs and the questions, checked and packed into $(DIR).zip;
# VENDOR/DEVICE/PAD/MCLK as the image was built with them, so that the export can build it again
QUESTIONS ?= return/dirty-side-questions.md
return-export: $(FONTS) | nasm-check
	@test -n "$(DIR)" -a -n "$(ROM)" || { echo "return-export: set DIR=<folder> and ROM=<image>"; exit 2; }
	python3 return/return_export.py --dir "$(DIR)" --rom "$(ROM)" --questions "$(QUESTIONS)" \
	  --nasm "$(NASMBIN)" --fonts build/fonts --pad $(PAD) \
	  $(if $(CARDLOGS),--cardlogs "$(CARDLOGS)") $(if $(ALLOW_MODIFIED),--allow-modified) \
	  $(if $(VENDOR),--vendor $(VENDOR)) $(if $(DEVICE),--device $(DEVICE)) \
	  $(if $(filter-out 50,$(MCLK)),--mclk $(MCLK))

return-export-test:
	python3 -m unittest return/test_return_export.py

# the Python conventions (python.md): every signature typed, checked by mypy with the settings in
# pyproject.toml [tool.mypy]; no function or method longer than 120 lines
typecheck:
	python3 -m mypy
	python3 src/funclen.py

# the emulator suite: every test of src/emu/tests.py tagged clean, on the ROM built here or ROM=<image>;
# a test or check listed in its EXPECTED_FAIL reports XFAIL, so only a new failure fails (exit code 1);
# first, the generated tables must be what their generators write from the public sources
check: tools $(if $(ROM),,$(VBIOS)) | nasm-check
	python3 src/tools/validate/vgaref.py --check
	python3 src/rom/vgaparm.py --check
	python3 src/rom/vesaparm.py --check
	python3 src/emu/tests.py --nasm "$(NASMBIN)" --rom "$(or $(ROM),$(VBIOS))" --build build -t clean \
	  -j $(JOBS) --logs src/emu/logs --chip $(CHIP)

# empty build/ (the tools, the ROM and everything else in it);
# without this, a stale build/video/rein/86c764.vbi makes "make all" say "Nothing to be done" forever
clean:
	rm -rf build

FORCE:

.PHONY: all tools nasm-check clean FORCE fonts return-export return-export-test typecheck rom-bump vbios vbios-86c764 vbios-86c764-test vbios-86c764-diag vbios-86c765 vbios-86c765-test check
