# Leitner cards in the shared cut-out layout (tex/karteikarten.tex), plus blank cards and tab
# cards (karten.py, reiter.py).
#
#   make          build/leitner.pdf (English with Kiswahili), build/leitner.de.pdf, blanko, reiter
#   make clean    remove by-products, keep the PDFs

TOOLS ?= $(abspath $(CURDIR)/../../tex)
export TEXINPUTS := $(TOOLS):$(TEXINPUTS)
LATEXMK := latexmk -lualatex -interaction=nonstopmode -halt-on-error -outdir=build

.PHONY: all clean
all: build/leitner.pdf build/leitner.de.pdf build/blanko.pdf build/reiter.pdf

build/leitner.pdf: leitner.tex FORCE
	$(LATEXMK) $<
build/leitner.de.pdf: leitner.de.tex FORCE
	$(LATEXMK) $<
build/blanko.pdf: karten.py
	./karten.py --blanko 1
build/reiter.pdf: reiter.py karten.py
	./reiter.py

clean:
	cd build && rm -f *.aux *.log *.fls *.fdb_latexmk

.PHONY: FORCE
FORCE:
