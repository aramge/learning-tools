-- Begriffsliste Kiswahili · English (· Deutsch, wenn die Spalte de da ist), gelesen aus
-- basics/glossary/glossary.tsv und topics.tsv. Geladen von tex/begriffe.tex; Erklärung dort und in
-- basics/glossary/notes.org (mathe) bzw. notes.md (NgarumaVTC/math).
--
-- Die TSV-Felder sind LaTeX-Quelltext und werden unverändert gesetzt.

local M = {}

local function locate(name)
  for i = 0, 6 do
    local f = string.rep("../", i) .. "basics/glossary/" .. name
    if lfs.isfile(f) then return f end
  end
  tex.error("begriffe: basics/glossary/" .. name .. " not found")
end

local function split(line)
  local t = {}
  for f in (line .. "\t"):gmatch("([^\t]*)\t") do t[#t + 1] = f end
  return t
end

-- Liest eine TSV mit Kopfzeile; leere Zeilen und Zeilen mit # am Anfang zählen nicht.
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

M.terms = read("glossary.tsv")
-- Hat die Liste eine Spalte de? Ohne sie (NgarumaVTC/math) fällt die Spalte Deutsch weg.
M.hasde = M.terms[1] ~= nil and M.terms[1].de ~= nil
tex.sprint(M.hasde and "\\begriffedeutschtrue" or "\\begriffedeutschfalse")
M.topics = read("topics.tsv")
M.byid = {}
for _, r in ipairs(M.terms) do
  if M.byid[r.id] then tex.error("begriffe: duplicate id " .. r.id) end
  M.byid[r.id] = r
end
local known = {}
for _, t in ipairs(M.topics) do known[t.id] = t end
for _, r in ipairs(M.terms) do
  if not known[r.topic] then tex.error("begriffe: unknown topic " .. r.topic .. " (" .. r.id .. ")") end
end

local function out(s) tex.sprint(s) end

local function get(id)
  local r = M.byid[id]
  if not r then
    tex.error("begriffe: unknown id " .. id)
    return { sw = "??" .. id .. "??", en = "??" .. id .. "??", de = "??", sym = "" }
  end
  return r
end

local function ids(list)
  local t = {}
  for id in list:gmatch("[^,%s]+") do t[#t + 1] = id end
  return t
end

-- Am Satzanfang und in Überschriften: erster Buchstabe groß.
local function cap(s, yes) if yes then return (s:gsub("^%l", string.upper)) end return s end

-- Ein Begriff im Fließtext: Kiswahili, dahinter klein das englische Wort.
function M.term(id, upper)
  local r = get(id)
  out("\\begriffsatz{" .. cap(r.sw, upper) .. "}{" .. r.en .. "}")
end

-- Nur ein Feld eines Begriffs, etwa für eine Wiederholung im selben Absatz.
function M.field(id, f, upper) out(cap(get(id)[f], upper)) end

-- Wortschatz eines Kapitels: Paare Kiswahili – English, drei je Zeile.
function M.vocab(list)
  local t = ids(list)
  for i = 1, #t, 3 do
    for k = 0, 2 do
      local id = t[i + k]
      if k > 0 then out(" & ") end
      if id then
        local r = get(id)
        out("\\wortpaar{" .. r.sw .. "}{" .. r.en .. "}")
      end
    end
    out("\\\\")
  end
end

-- Wortleiste der Übungsstufe 2: „english = kiswahili“ in einer Zeile.
function M.strip(list)
  local t = ids(list)
  for i, id in ipairs(t) do
    local r = get(id)
    if i > 1 then out("\\wortleistentrenner ") end
    out("\\wortleistenpaar{" .. r.en .. "}{" .. r.sw .. "}")
  end
end

-- Vokabelkarten Kiswahili → English, als Zeilen der Lernkarten-Tabelle.
function M.cards(list)
  for _, id in ipairs(ids(list)) do
    local r = get(id)
    out("\\wortkarte{" .. r.sw .. "}{" .. r.en .. "}{" .. r.sym .. "}")
  end
end

-- Zeilen der Schülerliste: je Thema eine Überschrift, dann Kiswahili | Zeichen | English | Deutsch.
function M.table()
  for _, t in ipairs(M.topics) do
    if M.hasde then
      out("\\begriffthema{" .. t.sw .. "}{" .. t.en .. "}{" .. t.de .. "}")
    else
      out("\\begriffthemadrei{" .. t.sw .. "}{" .. t.en .. "}")
    end
    for _, r in ipairs(M.terms) do
      if r.topic == t.id then
        if M.hasde then
          out("\\begriffzeile{" .. r.sw .. "}{" .. r.sym .. "}{" .. r.en .. "}{" .. r.de .. "}")
        else
          out("\\begriffzeiledrei{" .. r.sw .. "}{" .. r.sym .. "}{" .. r.en .. "}")
        end
      end
    end
  end
end

local sources = {
  LP2023 = "Muhtasari 2023",
  LP2019 = "Muhtasari 2019",
  VETA = "VETA",
  Vorschlag = "\\textbf{new}",
}
local function source(s)
  local parts = {}
  for p in s:gmatch("[^,%s]+") do parts[#parts + 1] = sources[p] or p end
  return table.concat(parts, ", ")
end

-- Zeilen der Prüfliste: Nr | Zeichen | English | Kiswahili | Quelle | Hinweis.
function M.review()
  local n = 0
  for _, t in ipairs(M.topics) do
    n = n + 1
    out("\\prueftheme{" .. n .. "}{" .. t.en .. "}{" .. t.sw .. "}")
    for _, r in ipairs(M.terms) do
      if r.topic == t.id then
        n = n + 1
        out("\\pruefzeile{" .. n .. "}{" .. r.sym .. "}{" .. r.en .. "}{" .. r.sw .. "}{"
          .. source(r.src) .. "}{" .. r.note .. "}{" .. r.checked .. "}")
      end
    end
  end
end

-- Wie viele Kiswahili-Einträge noch niemand geprüft hat (Spalte checked leer).
function M.unchecked()
  local n = 0
  for _, r in ipairs(M.terms) do if r.checked == "" then n = n + 1 end end
  for _, t in ipairs(M.topics) do if t.checked == "" then n = n + 1 end end
  return n
end

function M.count() return #M.terms end

return M
