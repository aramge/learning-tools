-- Attribute der Lernkarten, gelesen aus flashcards/cards.tsv (je Karte: Fach, Leitidee,
-- Thema, Status) und flashcards/schedule.tsv (je Karte und Schulart: Stufe, Modul, Woche).
-- Geladen von tex/kartendaten.tex; Erklärung in flashcards/notes.org (aramge/mathe).
--
-- Das Fach steht in cards.tsv als ID der Begriffsliste basics/glossary/glossary.tsv und wird
-- in der Sprache des Blattes ausgeschrieben.

local M = {}

local function locate(name)
  for i = 0, 6 do
    local f = string.rep("../", i) .. name
    if lfs.isfile(f) then return f end
  end
  tex.error("kartendaten: " .. name .. " not found")
end

local function split(line)
  local t = {}
  for f in (line .. "\t"):gmatch("([^\t]*)\t") do t[#t + 1] = f end
  return t
end

-- TSV mit Kopfzeile; leere Zeilen und Zeilen mit # am Anfang zählen nicht.
local function read(name)
  local path = locate(name)
  -- latexmk erfährt über die .fls-Datei, dass das Blatt von dieser Datei abhängt.
  kpse.record_input_file(path)
  local rows, head = {}, nil
  for line in io.lines(path) do
    if line ~= "" and line:sub(1, 1) ~= "#" then
      local v = split(line)
      if not head then
        head = v
      else
        local r = {}
        for i, k in ipairs(head) do r[k] = v[i] or "" end
        rows[#rows + 1] = r
      end
    end
  end
  return rows
end

M.card = {}
for _, r in ipairs(read("flashcards/cards.tsv")) do M.card[r.ID] = r end

M.plan = {}
for _, r in ipairs(read("flashcards/schedule.tsv")) do
  M.plan[r.ID .. "\t" .. r.Schulart] = r
end

M.term = {}
for _, r in ipairs(read("basics/glossary/glossary.tsv")) do M.term[r.id] = r end

-- Schulart: Vorgabe aus learning-tools.conf (schulart=vtc), sonst gymnasium; ein Blatt
-- setzt sie mit \kartenschulart{…}.
local function konf(schluessel)
  for i = 0, 6 do
    local f = string.rep("../", i) .. "learning-tools.conf"
    if lfs.isfile(f) then
      for zeile in io.lines(f) do
        local w = zeile:match("^%s*" .. schluessel .. "%s*=%s*(%S+)")
        if w then return w end
      end
      return nil
    end
    if lfs.attributes(string.rep("../", i) .. ".git") then return nil end
  end
end
M.schulart = konf("schulart") or "gymnasium"

local function out(s) tex.sprint(s) end

-- Stufe der Karte in der Schulart des Blattes, gesetzt über \stufenzeichen.
function M.stufe(id)
  local r = M.plan[id .. "\t" .. M.schulart]
  if not r then
    tex.error("kartendaten: " .. id .. " has no row for " .. M.schulart .. " in schedule.tsv")
    out("??")
    return
  end
  out("\\stufenzeichen{" .. M.schulart .. "}{" .. r.Stufe .. "}")
end

-- Fach der Karte, ausgeschrieben in drei Sprachen, erster Buchstabe groß.
function M.fach(id)
  local c = M.card[id]
  local t = c and M.term[c.Fach]
  if not t then
    tex.error("kartendaten: no subject for " .. id)
    out("??")
    return
  end
  local function cap(s) return (s:gsub("^%l", string.upper)) end
  out("\\txt{" .. cap(t.de or t.en) .. "}{" .. cap(t.en) .. "}{" .. cap(t.sw) .. "}")
end

return M
