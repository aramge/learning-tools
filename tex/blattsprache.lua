-- Sprache des Blattes für praeambel.tex: setzt \blattsprache (0 de, 1 en, 2 sw).
-- Reihenfolge: \blattsprachename im Blatt, Endung des Dateinamens (.en, .sw, .de),
-- sprache=… in learning-tools.conf (vom Arbeitsordner aufwärts bis zum Repo-Wurzel-
-- verzeichnis mit .git), sonst deutsch.
local codes = {de = 0, en = 1, sw = 2}

local function aus_konf()
  local ordner = "."
  for _ = 1, 12 do
    local f = io.open(ordner .. "/learning-tools.conf", "r")
    if f then
      for zeile in f:lines() do
        local w = zeile:match("^%s*sprache%s*=%s*(%a+)")
        if w then f:close() return w end
      end
      f:close()
      return nil
    end
    local git = io.open(ordner .. "/.git", "r")
    if git then git:close() return nil end
    ordner = ordner .. "/.."
  end
end

local w = token.get_macro("blattsprachename")
if not w then
  local s = string.sub(tex.jobname, -3)
  if s == ".en" then w = "en" elseif s == ".sw" then w = "sw" elseif s == ".de" then w = "de" end
end
w = w or aus_konf() or "de"
tex.count["blattsprache"] = codes[w] or 0
