# Blank cards and tab cards (karten.py, reiter.py). Cards with text, the Leitner cards
# included, are made in the content repositories (tex/karteikarten.tex).
#
#   make          build/blanko.pdf, build/reiter.pdf

.PHONY: all
all: build/blanko.pdf build/reiter.pdf

build/blanko.pdf: karten.py
	./karten.py --blanko 1
build/reiter.pdf: reiter.py karten.py
	./reiter.py
