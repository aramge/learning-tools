-- Ziffernwolke für die Rückseiten von memory.de.tex.
--
-- Wie das Sicherheitsmuster in einem PIN-Brief: Ziffern 0 bis 9, dicht und
-- ineinandergeschoben, jede in einer der vier Lagen N, O, S, W. Verdeckt sieht jede
-- Karte gleich aus, und was auf der Vorderseite steht, scheint nicht durch.
--
-- Die Wolke läuft über die ganze Seite und nicht je Karte. Darum müssen Vorder- und
-- Rückseite beim Duplexdruck nicht deckungsgleich sitzen, und keine Karte lässt sich
-- an ihrem Muster wiedererkennen.
--
-- Aufgerufen in einer pgfpicture, deren Ursprung die linke untere Seitenecke ist.
-- Gesetzt wird mit \pgftext und den vorgeladenen Schnitten \wolkei bis \wolkeviii
-- aus memory.de.tex, nicht mit TikZ-Knoten und \fontsize: bei zehntausend Ziffern je
-- Seite macht das den Bau um ein Vielfaches schneller.
--
-- Die feste Saat macht den Bau wiederholbar.

local schnitte = {"i", "ii", "iii", "iv", "v", "vi", "vii", "viii"}

function ziffernwolke(saat, anzahl)
  math.randomseed(saat)
  local breite, hoehe, rand = 210, 297, 6   -- mm; rand: über die Seite hinaus
  local lagen = {0, 90, 180, 270}
  for _ = 1, anzahl do
    local x = math.random() * (breite + 2 * rand) - rand
    local y = math.random() * (hoehe + 2 * rand) - rand
    tex.sprint(string.format(
      "\\pgftext[at={\\pgfpoint{%.2fmm}{%.2fmm}},rotate=%d]{\\wolke%s %d}",
      x, y, lagen[math.random(4)], schnitte[math.random(#schnitte)],
      math.random(0, 9)))
  end
end
