# Google Fonts' usual commands; "make" alone lists them.

help:
	@echo "make build   build the fonts into fonts/ (sources/build.sh -h tells more)"
	@echo "make test    check fonts/ttf with Fontspector, Google Fonts' checker; the report goes to out/fontspector/"
	@echo "make proof   write proof pages of fonts/ttf to out/proof/ (needs diff3proof)"
	@echo "make clean   delete the Python environment and everything built"

venv/touchfile: requirements.txt
	test -d venv || python3 -m venv venv
	. venv/bin/activate; pip install -r requirements.txt
	touch venv/touchfile

build: venv/touchfile
	. venv/bin/activate; sources/build.sh

# Fontspector: https://github.com/fonttools/fontspector/releases or "cargo binstall fontspector"
test:
	mkdir -p out/fontspector
	fontspector --profile googlefonts -l warn --full-lists --succinct \
		--html out/fontspector/report.html --ghmarkdown out/fontspector/report.md fonts/ttf/*.ttf

# diff3proof takes one font at a time: "cargo binstall diffenator3"
proof:
	set -e; for f in fonts/ttf/*.ttf; do \
		d=out/proof/$$(basename $$f .ttf); mkdir -p $$d; diff3proof $$f --output $$d; done

clean:
	rm -rf venv fonts out

.PHONY: help build test proof clean
