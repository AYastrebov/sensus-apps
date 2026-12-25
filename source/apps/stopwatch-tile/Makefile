# make          the package folder, build/pkg
# make test     the program in the simulator and the QML in the PC's Qt, pictures in build/test
# make dist     dist/: the package as a zip
ROOT    := ../..
IHU_SDK := $(ROOT)/OpenIHU/sdk
SHARED  := ../slint-showcase/host
APP     := build/unused
EXE     := build/stopwatch.exe
QT      := build/lib
PKG     := build/pkg
VERSION := $(shell sed -n 's/^VersionName *= *\([^ ;]*\).*/\1/p' app.conf)
include $(IHU_SDK)/sdk.mk
.DEFAULT_GOAL := pkg
# for the Cortex-A9 of the IHU 3.0 as well, see ../slint-showcase/Makefile
IHU_CFLAGS := $(subst cortex-a15,cortex-a9,$(subst vfpv4-d16,vfpv3-d16,$(IHU_CFLAGS)))
OBJ     := $(addprefix build/,host.o rt64.o crt0.o ihulib.o entry.o)

pkg: $(EXE) $(wildcard qml/*.qml icons/*.png) app.conf LICENSE THIRD-PARTY.md
	rm -rf $(PKG) && mkdir -p $(PKG)
	cp -r qml $(PKG)/
	cp $(EXE) icons/*.png LICENSE THIRD-PARTY.md $(PKG)/
	python3 $(ROOT)/tools/ihu-manifest.py app.conf $(PKG)
build/host.o: host/host.cpp $(SHARED)/qt51.h $(SHARED)/guard.h Makefile | build
	clang++ $(IHU_CFLAGS) -I$(SHARED) -std=c++17 -fno-exceptions -fno-rtti -fno-threadsafe-statics -c $< -o $@
build/%.o: $(SHARED)/%.c Makefile | build
	$(CC) $(IHU_CFLAGS) -c $< -o $@
build/%.o: $(IHU_SDK)/crt/%.c Makefile | build
	$(CC) $(IHU_CFLAGS) -c $< -o $@
build/entry.o: $(IHU_SDK)/crt/entry.s | build
	$(CC) --target=thumbv7-pc-windows-msvc -c $< -o $@
build: ; mkdir -p build
$(QT)/libihu_qt.a: $(SHARED)/qt.imports | build
	python3 $(IHU_SDK)/tools/ihu-cxximports.py $< --lib $(QT) --tmp build/imports
$(EXE): $(OBJ) $(QT)/libihu_qt.a
	$(LD) /machine:arm /filealign:0x1000 /subsystem:windows /entry:ihu_arm_entry /nodefaultlib /base:0x10000 /Brepro \
	  /merge:.rdata=.data /out:$@ $(OBJ) $(QT)/libihu_qt.a $(QT)/Qt5Core.lib $(QT)/Qt5Gui.lib $(QT)/Qt5Quick.lib \
	  $(IHU_SDK)/lib/libihu_coredll.a $(IHU_SDK)/lib/coredll.lib
	python3 $(IHU_SDK)/tools/ihu-cefix.py $@
	python3 $(IHU_SDK)/tools/ihu-check.py $@
	@llvm-objdump -d --triple=thumbv7-windows-msvc --mcpu=cortex-a15 $(OBJ) 2>/dev/null | \
	  awk '/^[0-9a-f]+ </ { data = /\.L(CPI|JTI)/ } !data && /[ \t](sdiv|udiv|vfn?m[as])[. \t]/ { print; bad = 1 } END { exit bad }' || \
	  { echo "not for a Cortex-A9 (IHU 3.0)"; rm $@; exit 1; }
test: pkg
	uv run --no-project --python 3.13 --with PySide6-Essentials tests/run.py $(PKG) build/test
dist: pkg
	mkdir -p dist && rm -f dist/stopwatch-$(VERSION).zip
	cd $(PKG) && zip -qrX $(CURDIR)/dist/stopwatch-$(VERSION).zip . && ls -l $(CURDIR)/dist
.PHONY: pkg test dist
