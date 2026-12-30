# Blank cards and tab cards. Blank cards use the common card layout (tex/karteikarten.tex);
# cards with text are made in the content repositories (cut_out.py, from_table.py).
#
#   make          build/blanko.pdf, build/reiter.pdf, build/schedule.pdf

export TEXINPUTS := $(abspath ../../tex):$(TEXINPUTS)

.PHONY: all
all: build/blanko.pdf build/reiter.pdf build/schedule.pdf

build/blanko.pdf: blanko.tex ../../tex/karteikarten.tex
	latexmk -lualatex -interaction=nonstopmode -halt-on-error -silent -outdir=build blanko.tex
build/schedule.pdf: schedule.tex ../../tex/karteikarten.tex
	latexmk -lualatex -interaction=nonstopmode -halt-on-error -silent -outdir=build schedule.tex
build/reiter.pdf: reiter.py
	./reiter.py
