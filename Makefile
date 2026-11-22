# The clean-room distribution: the allowlisted tools.
#   make tools NASM=/path/to/nasm-3.02
# the bundled NASM 3.02 (nasm/, or unpacked from the tarball if that is here) if present, else nasm
# from PATH; the tarball is not in git (the ci_tools release asset)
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
TOOLS = build/VALIDATE.COM build/VBESHOW.COM build/VGASHOW.COM build/DACDUMP.COM build/VGALOG.COM build/VGAREGS.COM build/VGAREGSW.EXE build/RUNTESTS.BAT build/ZIP.EXE

all: tools build/TOOLS.ZIP

# the bundled NASM 3.02: unpacked from the tarball once its SHA-256 matches
$(NASM_LOCAL): $(NASM_TGZ)
	echo "$(NASM_SHA256)  $(NASM_TGZ)" | sha256sum -c
	tar xzf $(NASM_TGZ) $@
	touch $@

# the tools need NASM 3.02 (README.md); the assembler is checked before the first one is built
nasm-check: $(if $(filter $(NASM_LOCAL),$(NASM)),$(NASM_LOCAL))
	@"$(NASMBIN)" -v | grep -q 'version 3\.02' || \
	  { echo "NASM 3.02 needed, $(NASM) is: $$("$(NASMBIN)" -v)" >&2; exit 1; }

$(TOOLS): | nasm-check

build:
	mkdir -p build

build/VALIDATE.COM: src/tools/validate/validate.asm src/tools/validate/vgaref.inc $(INCS) | build
	cd src/tools/validate && "$(NASMBIN)" -f bin -i../common/ -o ../../../$@ validate.asm

build/VBESHOW.COM: src/tools/vbeshow/vbeshow.asm $(INCS) | build
	"$(NASMBIN)" -f bin -i$(COMMON)/ -o $@ $<

build/VGASHOW.COM: src/tools/vgashow/vgashow.asm $(INCS) | build
	"$(NASMBIN)" -f bin -i$(COMMON)/ -o $@ $<

build/DACDUMP.COM: src/tools/dacdump/dacdump.asm $(INCS) | build
	"$(NASMBIN)" -f bin -i$(COMMON)/ -o $@ $<

# VGALOG, the INT 10h logger
build/VGALOG.COM: src/tools/vgalog/vgalog.asm $(INCS) | build
	"$(NASMBIN)" -f bin -i$(COMMON)/ -o $@ $<

# VGAREGS (DOS) and VGAREGSW (Windows 9x console), the register snapshot
build/VGAREGS.COM: src/tools/vgaregs/vgaregs.asm $(INCS) | build
	"$(NASMBIN)" -f bin -i$(COMMON)/ -o $@ $<

build/VGAREGSW.EXE: src/tools/vgaregs/vgaregsw.asm $(INCS) | build
	"$(NASMBIN)" -f bin -i$(COMMON)/ -o $@ $<

# RUNTESTS.BAT, the test run (VALIDATE, VBESHOW /R, VGASHOW /R under VGALOG, VGAREGS snapshots): copied
# next to the tools
build/RUNTESTS.BAT: src/tools/runtests.bat | build
	cp $< $@

# ZIP.EXE (Info-ZIP for DOS): RUNTESTS.BAT packs its results into RESULTS.ZIP with it
build/ZIP.EXE: src/tools/ZIP.EXE | build
	cp $< $@

tools: $(TOOLS)

# the tools in one flat archive, to copy to the DOS machine
build/TOOLS.ZIP: $(TOOLS)
	rm -f $@
	zip -j -q $@ $^

clean:
	rm -rf build

.PHONY: all tools nasm-check clean
