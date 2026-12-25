# make          the package folder, build/pkg
# make run      in the simulator
# make look     what is on the screens, as text and pictures, and the mistakes in them; sim/ihu_look.py has the steps
# make test     everything; ONLY=car or ONLY="note thread" for the tests that start so. Results and pictures: build/test
# make shots    build/shots: a picture of every page
# make dist     dist/: the package as a zip and the source code as a zip
# make usb VER=AB   dist/: a VBF for a USB stick (docs/packaging.md: letters go up every time; not the shape for an IHU 3.2)
ROOT    := ../..
IHU_SDK := $(ROOT)/OpenIHU/sdk
APP     := build/unused
EXE     := build/showcase.exe
RUST    := target/armv7-ihu-ce7/release/showcase.lib
QT      := build/lib
PKG     := build/pkg
VERSION := $(shell sed -n 's/^VersionName *= *\([^ ;]*\).*/\1/p' app.conf)
include $(IHU_SDK)/sdk.mk
.DEFAULT_GOAL := pkg
# The IHU 3.0 has a Cortex-A9: no divide instruction, no fused multiply-add. A program for the 3.2's A15 crashes there.
IHU_CFLAGS := $(subst cortex-a15,cortex-a9,$(subst vfpv4-d16,vfpv3-d16,$(IHU_CFLAGS)))
OBJ     := $(addprefix build/,host.o screen.o rt64.o start.o ihulib.o entry.o) $(patsubst host/car/%.c,build/%.o,$(wildcard host/car/*.c))

# the internet and the position: only with the folder host/net
ifneq ($(wildcard host/net),)
BEARSSL := $(ROOT)/third_party/bearssl
OBJ     += build/net.o build/roots.o
TLS     := build/bearssl.lib
# BearSSL gets its random numbers and the time from host/net/net.c
TLS_CFLAGS := -isystem host/net/libc -I$(BEARSSL)/inc -DBR_USE_WIN32_RAND=0 -DBR_USE_WIN32_TIME=0
build/%.o: host/net/%.c host/net/net.h host/host.h Makefile | build
	$(CC) $(IHU_CFLAGS) $(TLS_CFLAGS) -c $< -o $@
build/bearssl.lib: $(patsubst $(BEARSSL)/src/%.c,build/bearssl/%.o,$(shell find $(BEARSSL)/src -name '*.c'))
	rm -f $@ && llvm-ar rcs $@ $^
build/bearssl/%.o: $(BEARSSL)/src/%.c Makefile
	@mkdir -p $(@D)
	@$(CC) $(IHU_CFLAGS) $(TLS_CFLAGS) -I$(BEARSSL)/src -w -c $< -o $@
endif

pkg: $(EXE) app/qml/main.qml app.conf $(wildcard icons/*.png) LICENSE THIRD-PARTY.md
	rm -rf $(PKG) && mkdir -p $(PKG)/qml
	cp $(EXE) icons/*.png LICENSE THIRD-PARTY.md $(PKG)/
	cp app/qml/main.qml $(PKG)/qml/
	python3 $(ROOT)/tools/ihu-manifest.py app.conf $(PKG)
build/%.o: host/%.c host/host.h Makefile | build
	$(CC) $(IHU_CFLAGS) -c $< -o $@
build/%.o: host/car/%.c host/car/car.h host/host.h Makefile | build
	$(CC) $(IHU_CFLAGS) -c $< -o $@
build/%.o: host/%.cpp host/host.h host/qt51.h host/guard.h Makefile | build
	clang++ $(IHU_CFLAGS) -std=c++17 -fno-exceptions -fno-rtti -fno-threadsafe-statics -c $< -o $@
build/%.o: $(IHU_SDK)/crt/%.c Makefile | build
	$(CC) $(IHU_CFLAGS) -c $< -o $@
build/entry.o: $(IHU_SDK)/crt/entry.s | build
	$(CC) --target=thumbv7-pc-windows-msvc -c $< -o $@
build: ; mkdir -p build
$(QT)/libihu_qt.a: host/qt.imports | build
	python3 $(IHU_SDK)/tools/ihu-cxximports.py $< --lib $(QT) --tmp build/imports
$(RUST): rustflags.py $(wildcard src/*.rs icons/icon.svg) $(wildcard ui/*.slint ui/icons/*.svg ui/kit/*.slint ui/kit/icons/*.svg) Cargo.toml Cargo.lock build.rs armv7-ihu-ce7.json .cargo/config.toml
	CARGO_ENCODED_RUSTFLAGS="$$(python3 rustflags.py)" cargo build --release
$(EXE): $(OBJ) $(RUST) $(QT)/libihu_qt.a $(TLS)
	$(LD) /machine:arm /filealign:0x1000 /subsystem:windows /entry:ihu_arm_entry /nodefaultlib /base:0x10000 /Brepro \
	  /merge:.rdata=.data /out:$@ $(OBJ) $(RUST) $(TLS) $(QT)/libihu_qt.a $(QT)/Qt5Core.lib $(QT)/Qt5Gui.lib $(QT)/Qt5Quick.lib \
	  $(IHU_SDK)/lib/libihu_coredll.a $(IHU_SDK)/lib/coredll.lib
	python3 $(IHU_SDK)/tools/ihu-cefix.py $@
	python3 $(IHU_SDK)/tools/ihu-check.py $@
	@llvm-objdump -d --triple=thumbv7-windows-msvc --mcpu=cortex-a15 $(OBJ) $(RUST) $(TLS) 2>/dev/null | \
	  awk '/^[0-9a-f]+ </ { data = /\.L(CPI|JTI)/ } !data && /[ \t](sdiv|udiv|vfn?m[as])[. \t]/ { print; bad = 1 } END { exit bad }' || \
	  { echo "not for a Cortex-A9 (IHU 3.0)"; rm $@; exit 1; }
run: pkg
	$(ROOT)/sim/ihu-tile-sim.py $(PKG)/showcase.exe
# the app as text, with the mistakes in its screens: make look STEPS="full 'tap Add' look"
look: pkg
	$(ROOT)/sim/ihu_look.py . $(STEPS)
test: pkg
	uv run --no-project --python 3.13 --with PySide6-Essentials --with pillow tests/run.py $(PKG) build/test $(ONLY)
# pictures for the README of the store repository
shots: pkg
	uv run --no-project --python 3.13 --with pillow tests/shots.py $(PKG) build/shots
THIRD-PARTY.md: Cargo.lock licences.py ; python3 licences.py
# the source zip holds all that a build needs besides the Rust crates, which Cargo.lock names
SRC := slint-showcase-$(VERSION)-source
FILES := apps/slint-showcase $(if $(BEARSSL),third_party/bearssl) tools/ihu-manifest.py sim/ihu-sim.py sim/ihu-tile-sim.py sim/ihu_look.py sim/ihu_loop.py sim/ihu_trouble.py sim/ihu_cover.py $(addprefix OpenIHU/sdk/,crt include spec tools runtime Makefile sdk.mk LICENSE)
dist: pkg
	mkdir -p dist && rm -rf dist/$(SRC)* dist/slint-showcase-$(VERSION).zip
	cd $(PKG) && zip -qrX $(CURDIR)/dist/slint-showcase-$(VERSION).zip .
	mkdir dist/$(SRC) && tar -C $(ROOT) --exclude=target --exclude=build --exclude=dist --exclude=__pycache__ --exclude='*.o' --exclude='*.exe' -cf - $(FILES) | tar -C dist/$(SRC) -xf -
	cp README.md LICENSE dist/$(SRC)/
	cd dist && zip -qrX $(SRC).zip $(SRC) && rm -rf $(SRC) && ls -l
VER ?= AA
usb: pkg
	mkdir -p dist && python3 $(ROOT)/tools/ihu-usb-pack.py $(PKG) dist/slint-showcase-$(VER).vbf --version $(VER)
.PHONY: pkg run look test shots dist usb
