function stripJsonc(raw) {
  return String(raw || "")
    .replace(/^\s*\/\/[^\n]*(\n|$)/gm, "")
    .replace(/,(\s*[}\]])/g, "$1")
}

function normalizeAliases(value) {
  if (Array.isArray(value)) return value.filter(function(v) { return v })
  if (typeof value === "string" && value) return [value]
  return []
}

function normalizeItem(id, raw) {
  var value = raw || {}
  var aliases = normalizeAliases(value.aliases)
  var parent = value.parent
  if (parent === undefined)
    parent = id.indexOf(".") >= 0 ? id.split(".").slice(0, -1).join(".") : "root"
  if (id === "root") parent = ""

  var kind = value.action ? "action" : (value.target ? "link" : "menu")
  var channelIcons = {
    "\u{1F7E2}": "svg:channel-stable",
    "\u{1F7E1}": "svg:channel-rc",
    "\u{1F7E0}": "svg:channel-edge",
    "\u{1F534}": "svg:channel-dev"
  }
  var icon = value.icon || ""
  if (id.indexOf("update.channel.") === 0 && channelIcons[icon]) icon = channelIcons[icon]

  return {
    id: id,
    parent: parent,
    kind: kind,
    icon: icon,
    iconFont: value.iconFont || "",
    label: value.label || id,
    title: value.title || "",
    target: value.target || "",
    description: value.description || value.detail || "",
    action: value.action || "",
    provider: value.provider || "",
    aliases: aliases,
    when: value.when || "",
    checked: value.checked || ""
  }
}

function parseMenuJsonc(raw) {
  var stripped = stripJsonc(raw)
  if (!stripped.trim()) return []

  var parsed
  try {
    parsed = JSON.parse(stripped)
  } catch (e) {
    return []
  }
  if (typeof parsed !== "object" || parsed === null) return []

  var source = (parsed.items && typeof parsed.items === "object" && !Array.isArray(parsed.items))
    ? parsed.items
    : parsed
  var out = []
  for (var id in source) {
    var entry = source[id]
    if (!entry || typeof entry !== "object" || Array.isArray(entry)) continue
    out.push(normalizeItem(id, entry))
  }
  return out
}

function mergeMenuSources(defaultItems, userItems) {
  var nextItems = ({})
  var nextOrder = []
  var sources = [defaultItems || [], userItems || []]

  for (var s = 0; s < sources.length; s++) {
    var src = sources[s]
    for (var i = 0; i < src.length; i++) {
      var entry = src[i]
      if (!entry || !entry.id) continue
      if (!nextItems[entry.id]) nextOrder.push(entry.id)
      var prior = nextItems[entry.id] || {}
      var merged = {}
      for (var k in prior) merged[k] = prior[k]
      for (var k2 in entry) merged[k2] = entry[k2]
      merged.id = entry.id
      nextItems[entry.id] = merged
    }
  }

  if (!nextItems.root) {
    nextItems.root = { id: "root", parent: "", kind: "menu", icon: "", iconFont: "", label: "Go", title: "", target: "", description: "", aliases: [], when: "", checked: "", action: "", provider: "" }
    nextOrder.unshift("root")
  }
  for (var k3 = 0; k3 < nextOrder.length; k3++) nextItems[nextOrder[k3]].order = k3

  return {
    items: nextItems,
    itemOrder: nextOrder
  }
}

// Both merges below return fresh items/itemOrder objects for the caller to
// assign in one go. They must never write into the maps they are handed: those
// live in QML `var` properties, and an in-place write into such an object is
// occasionally dropped by the engine — the key lands with an undefined value.
// A lost write used to leave an id in itemOrder with no item behind it, and
// the next merge then kept that orphan and appended a second row for the same
// app, so the launcher listed it twice (and again on every later rescan).

// Swaps every app row for the current set. Rows keep the order they arrive in;
// ids already claimed (including duplicate desktop ids) are listed once.
function mergeAppRows(items, itemOrder, appRows) {
  var source = items || ({})
  var order = Array.isArray(itemOrder) ? itemOrder : []
  var rows = Array.isArray(appRows) ? appRows : []
  var nextItems = ({})
  var nextOrder = []

  for (var i = 0; i < order.length; i++) {
    var id = order[i]
    var existing = source[id]
    // Orphans (an id with no item) are dropped rather than carried forward,
    // so a single lost write cannot compound into a duplicate row.
    if (!existing || existing.kind === "app") continue
    nextItems[id] = existing
    nextOrder.push(id)
  }

  for (var j = 0; j < rows.length; j++) {
    var row = rows[j]
    if (!row || !row.id || nextItems[row.id]) continue
    row.order = nextOrder.length
    nextItems[row.id] = row
    nextOrder.push(row.id)
  }

  return { items: nextItems, itemOrder: nextOrder }
}

// Swaps the rows one provider contributed, leaving every other item untouched.
// Rows carry the id of the submenu that produced them, so a provider that runs
// again drops its previous batch — a plugin that was just enabled disappears
// from the Enable list — without disturbing static children declared in JSONC.
function swapProviderRows(items, itemOrder, menuId, rows) {
  var source = items || ({})
  var order = Array.isArray(itemOrder) ? itemOrder : []
  var incoming = Array.isArray(rows) ? rows : []
  var nextItems = ({})
  var nextOrder = []

  for (var i = 0; i < order.length; i++) {
    var id = order[i]
    var existing = source[id]
    if (!existing || existing.providerMenu === menuId) continue
    nextItems[id] = existing
    nextOrder.push(id)
  }

  for (var j = 0; j < incoming.length; j++) {
    var row = incoming[j]
    if (!row || !row.id || nextItems[row.id]) continue
    row.providerMenu = menuId
    row.order = nextOrder.length
    nextItems[row.id] = row
    nextOrder.push(row.id)
  }

  return { items: nextItems, itemOrder: nextOrder }
}

function item(items, id) {
  return items && items[id] ? items[id] : null
}

// Routes may name a real id (`system`, `setup.power`) or an alias declared in
// JSONC (`power-menu`, `settings`). An exact id beats any alias, and app rows
// are never routable: their aliases carry .desktop Keywords and GenericName
// for search, so an installed application could otherwise shadow a menu route
// (htop ships `Keywords=system;...`). Unknown strings fall through as the
// literal input so misspellings still attempt to open that id.
function resolveRoute(items, itemOrder, input) {
  var raw = String(input || "").toLowerCase().replace(/_/g, "-")
  if (!raw || raw === "go" || raw === "menu") return "root"
  if (item(items, raw)) return raw
  var order = Array.isArray(itemOrder) ? itemOrder : []
  for (var i = 0; i < order.length; i++) {
    var entry = item(items, order[i])
    if (!entry || entry.kind === "app" || !entry.aliases) continue
    for (var j = 0; j < entry.aliases.length; j++) {
      var alias = String(entry.aliases[j] || "").toLowerCase().replace(/_/g, "-")
      if (alias === raw) return entry.id
    }
  }
  return raw
}

function slugify(value) {
  return String(value || "").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "") || "item"
}

function depthFor(items, id) {
  var depth = 0
  var current = item(items, id)
  var guard = 0

  while (current && current.parent && current.parent !== "root" && guard < 32) {
    depth += 1
    current = item(items, current.parent)
    guard += 1
  }

  return depth
}

function pathFor(items, id) {
  var labels = []
  var current = item(items, id)
  var guard = 0

  while (current && current.id !== "root" && guard < 32) {
    labels.unshift(current.label)
    current = item(items, current.parent)
    guard += 1
  }

  return labels.join(" › ")
}

function parentPathFor(items, id) {
  var entry = item(items, id)
  if (!entry || !entry.parent || entry.parent === "root") return ""
  return pathFor(items, entry.parent)
}

function isDescendantOf(items, id, ancestorId) {
  if (ancestorId === "root") return id !== "root"

  var current = item(items, id)
  var guard = 0
  while (current && current.parent && guard < 32) {
    if (current.parent === ancestorId) return true
    current = item(items, current.parent)
    guard += 1
  }

  return false
}

function childCount(items, itemOrder, id) {
  var count = 0
  var order = Array.isArray(itemOrder) ? itemOrder : []
  for (var i = 0; i < order.length; i++) {
    var entry = item(items, order[i])
    if (entry && entry.parent === id) count += 1
  }
  return count
}

function isVisible(items, itemOrder, whenResults, entry, depth) {
  if (!entry) return false
  if (entry.when && whenResults && whenResults[entry.id] === false) return false
  if (entry.kind !== "menu" && entry.kind !== "link") return true
  if (entry.provider) return true

  var guard = depth || 0
  if (guard >= 32) return false

  var target = entry.kind === "link" ? entry.target : entry.id
  var order = Array.isArray(itemOrder) ? itemOrder : []
  for (var i = 0; i < order.length; i++) {
    var child = item(items, order[i])
    if (child && child.parent === target && isVisible(items, itemOrder, whenResults, child, guard + 1)) return true
  }

  return false
}

function labelFor(entry, checkedResults) {
  if (!entry) return ""
  if (entry.checked && checkedResults && checkedResults[entry.id]) return entry.label + " ✓"
  return entry.label
}

function searchableToken(value) {
  return String(value || "").replace(/[._-]+/g, " ")
}

function leafIdFor(id) {
  var parts = String(id || "").split(".")
  return parts.length > 0 ? parts[parts.length - 1] : id
}

function nameSearchText(entry) {
  if (!entry) return ""
  var aliases = []
  var values = Array.isArray(entry.aliases) ? entry.aliases : []
  for (var i = 0; i < values.length; i++) aliases.push(searchableToken(values[i]))
  return [entry.label, searchableToken(leafIdFor(entry.id)), aliases.join(" ")].join(" ").toLowerCase()
}

function termInSearchWords(term, text) {
  var words = String(text || "").toLowerCase().split(/\s+/)
  for (var i = 0; i < words.length; i++) {
    if (words[i] === term) return true
  }
  return false
}

function descriptionTextMatches(query, text) {
  var terms = String(query || "").toLowerCase().trim().split(/\s+/)
  for (var i = 0; i < terms.length; i++) {
    if (terms[i] && !termInSearchWords(terms[i], text)) return false
  }
  return true
}

function matchesQuery(entry, query, visible) {
  if (!entry || entry.id === "root") return false
  if (!visible) return false

  var nameText = nameSearchText(entry)
  var descriptionText = String(entry.description || "").toLowerCase()
  var terms = String(query || "").toLowerCase().trim().split(/\s+/)

  for (var i = 0; i < terms.length; i++) {
    if (!terms[i]) continue
    if (nameText.indexOf(terms[i]) >= 0) continue
    if (termInSearchWords(terms[i], descriptionText)) continue
    return false
  }

  return true
}

function searchScore(items, entry, query) {
  var needle = String(query || "").toLowerCase().trim()
  var label = entry.label.toLowerCase()
  var nameText = nameSearchText(entry)
  var descriptionText = String(entry.description || "").toLowerCase()
  var score = 80

  if (label === needle) score = entry.parent === "root" ? 2 : 0
  // An installed app whose name contains the query as a whole word ("zen"
  // for Zen Browser) beats exact-labeled menu entries like Install > Zen.
  else if (entry.kind === "app" && label.split(/\s+/).indexOf(needle) >= 0) score = 0
  else if (label.indexOf(needle) === 0) score = 10
  else if (label.indexOf(needle) >= 0) score = 30
  else if (nameText.indexOf(needle) >= 0) score = 40
  else if (descriptionTextMatches(needle, descriptionText)) score = 60

  if (entry.kind === "menu" || entry.kind === "link") score -= 2
  // App rows sort after all menu items, so they lose the tiebreak below to an
  // equal match. Outrank those, but stay inside the tier so better ones win.
  if (entry.kind === "app") score -= 5

  return score * 1000 + depthFor(items, entry.id) * 25 + entry.order
}

function displayRow(items, itemOrder, checkedResults, entry, detail, score, section) {
  var target = entry.kind === "link" ? entry.target : entry.id
  return {
    itemId: entry.id,
    kind: entry.kind,
    icon: entry.icon,
    iconFont: entry.iconFont || "",
    appIcon: entry.appIcon || "",
    appId: entry.appId || "",
    label: labelFor(entry, checkedResults),
    target: target,
    detail: detail || "",
    path: pathFor(items, entry.id),
    childCount: (entry.kind === "menu" || entry.kind === "link") ? childCount(items, itemOrder, target) : 0,
    action: entry.action || "",
    provider: entry.provider || "",
    score: score || 0,
    section: section || ""
  }
}

// ---------------------------------------------------------------------------
// Pre-computed menu & search index cache.
// Built once whenever items/itemOrder change (startup, JSONC reload, app list
// or provider swap), eliminating O(N^2) tree scans and regex/lowercasing churn
// on every keystroke.
// ---------------------------------------------------------------------------

function buildIndex(items, itemOrder) {
  var source = items || ({})
  var order = Array.isArray(itemOrder) ? itemOrder : []
  var metaById = ({})
  var childrenByParent = ({})
  var childCountById = ({})
  var entries = []

  // First pass: register parent -> child lists and child counts in O(N).
  for (var i = 0; i < order.length; i++) {
    var id = order[i]
    var entry = source[id]
    if (!entry) continue
    var parent = entry.parent || ""
    if (parent) {
      var list = childrenByParent[parent]
      if (!list) {
        list = []
        childrenByParent[parent] = list
      }
      list.push(entry)
      childCountById[parent] = (childCountById[parent] || 0) + 1
    }
  }

  // Second pass: pre-compute paths, depths, and lowercased search fields.
  for (var j = 0; j < order.length; j++) {
    var itemId = order[j]
    var e = source[itemId]
    if (!e) continue

    var label = String(e.label || "")
    var labelLower = label.toLowerCase()
    var labelWords = labelLower.split(/\s+/)
    var nameText = nameSearchText(e)
    var descLower = String(e.description || "").toLowerCase()
    var descWordSet = null
    if (descLower) {
      var rawWords = descLower.split(/\s+/)
      descWordSet = ({})
      for (var w = 0; w < rawWords.length; w++) {
        if (rawWords[w]) descWordSet[rawWords[w]] = true
      }
    }

    var depth = depthFor(source, itemId)
    var path = pathFor(source, itemId)
    var pathLower = path.toLowerCase()
    var parentPath = (e.parent && e.parent !== "root") ? pathFor(source, e.parent) : ""
    var target = e.kind === "link" ? e.target : e.id

    var meta = {
      id: itemId,
      entry: e,
      parent: e.parent || "",
      kind: e.kind,
      target: target,
      order: e.order || j,
      depth: depth,
      path: path,
      pathLower: pathLower,
      parentPath: parentPath,
      labelLower: labelLower,
      labelWords: labelWords,
      nameText: nameText,
      descLower: descLower,
      descWordSet: descWordSet,
      childCount: (e.kind === "menu" || e.kind === "link") ? (childCountById[target] || 0) : 0
    }
    metaById[itemId] = meta
    if (itemId !== "root") entries.push(meta)
  }

  return {
    items: source,
    metaById: metaById,
    childrenByParent: childrenByParent,
    childCountById: childCountById,
    entries: entries
  }
}

// Compute visibility for every item in a single memoized O(N) pass.
function computeVisibility(index, whenResults) {
  var visMap = ({})
  if (!index || !index.metaById) return visMap
  var metaById = index.metaById
  var childrenByParent = index.childrenByParent
  var whenMap = whenResults || ({})
  var visiting = ({})

  function resolve(id, depth) {
    if (visMap[id] !== undefined) return visMap[id]
    var meta = metaById[id]
    if (!meta) {
      visMap[id] = false
      return false
    }
    var e = meta.entry
    if (e.when && whenMap[id] === false) {
      visMap[id] = false
      return false
    }
    if (e.kind !== "menu" && e.kind !== "link") {
      visMap[id] = true
      return true
    }
    if (e.provider) {
      visMap[id] = true
      return true
    }
    if (depth >= 32 || visiting[id]) {
      visMap[id] = false
      return false
    }

    visiting[id] = true
    var target = meta.target
    var children = childrenByParent[target]
    var anyVisible = false
    if (children) {
      for (var i = 0; i < children.length; i++) {
        if (resolve(children[i].id, depth + 1)) {
          anyVisible = true
          break
        }
      }
    }
    visiting[id] = false
    visMap[id] = anyVisible
    return anyVisible
  }

  var entries = index.entries
  for (var i = 0; i < entries.length; i++) resolve(entries[i].id, 0)
  if (metaById["root"]) visMap["root"] = true
  return visMap
}

function isDescendantInIndex(index, id, ancestorId) {
  if (ancestorId === "root") return id !== "root"
  var metaById = index.metaById
  var cur = metaById[id]
  var guard = 0
  while (cur && cur.parent && guard < 32) {
    if (cur.parent === ancestorId) return true
    cur = metaById[cur.parent]
    guard += 1
  }
  return false
}

function metaMatchesTerms(meta, terms) {
  var nameText = meta.nameText
  var descWords = meta.descWordSet
  for (var i = 0; i < terms.length; i++) {
    var term = terms[i]
    if (!term) continue
    if (nameText.indexOf(term) >= 0) continue
    if (descWords && descWords[term] === true) continue
    return false
  }
  return true
}

function metaSearchScore(meta, needle, terms) {
  var label = meta.labelLower
  var score = 80

  if (label === needle) score = meta.parent === "root" ? 2 : 0
  else if (meta.kind === "app" && meta.labelWords.indexOf(needle) >= 0) score = 0
  else if (label.indexOf(needle) === 0) score = 10
  else if (label.indexOf(needle) >= 0) score = 30
  else if (meta.nameText.indexOf(needle) >= 0) score = 40
  else if (meta.descWordSet) {
    var allInDesc = true
    for (var i = 0; i < terms.length; i++) {
      if (terms[i] && meta.descWordSet[terms[i]] !== true) {
        allInDesc = false
        break
      }
    }
    if (allInDesc) score = 60
  }

  if (meta.kind === "menu" || meta.kind === "link") score -= 2
  if (meta.kind === "app") score -= 5

  return score * 1000 + meta.depth * 25 + meta.order
}

function materializeDisplayRow(meta, checkedResults, detail, score, section) {
  var e = meta.entry
  return {
    itemId: meta.id,
    kind: meta.kind,
    icon: e.icon,
    iconFont: e.iconFont || "",
    appIcon: e.appIcon || "",
    appId: e.appId || "",
    label: labelFor(e, checkedResults),
    target: meta.target,
    detail: detail || "",
    path: meta.path,
    childCount: meta.childCount,
    action: e.action || "",
    provider: e.provider || "",
    score: score || 0,
    section: section || ""
  }
}

function compareIndexedHits(a, b) {
  if (a.score !== b.score) return a.score - b.score
  var pa = a.meta.pathLower
  var pb = b.meta.pathLower
  if (pa < pb) return -1
  if (pa > pb) return 1
  return 0
}

function searchIndexed(index, visMap, checkedResults, activeId, query, maxResults) {
  var needle = String(query || "").toLowerCase().trim()
  if (!index || !needle) return { rows: [], totalCount: 0, hasDivider: false }

  var rawTerms = needle.split(/\s+/)
  var terms = []
  for (var t = 0; t < rawTerms.length; t++) {
    if (rawTerms[t]) terms.push(rawTerms[t])
  }
  if (terms.length === 0) return { rows: [], totalCount: 0, hasDivider: false }

  var isRoot = (activeId === "root")
  var entries = index.entries
  var currentHits = []
  var drilldownHits = []

  for (var i = 0; i < entries.length; i++) {
    var meta = entries[i]
    if (visMap && visMap[meta.id] === false) continue
    if (!isRoot && !isDescendantInIndex(index, meta.id, activeId)) continue
    if (!metaMatchesTerms(meta, terms)) continue

    var hit = { meta: meta, score: metaSearchScore(meta, needle, terms) }
    if (meta.parent === activeId) currentHits.push(hit)
    else drilldownHits.push(hit)
  }

  currentHits.sort(compareIndexedHits)
  drilldownHits.sort(compareIndexedHits)

  var totalCount = currentHits.length + drilldownHits.length
  var limit = (maxResults && maxResults > 0) ? maxResults : totalCount
  var out = []
  var curCount = Math.min(currentHits.length, limit)
  for (var c = 0; c < curCount; c++) {
    var ch = currentHits[c]
    out.push(materializeDisplayRow(ch.meta, checkedResults, ch.meta.parentPath, ch.score, ""))
  }

  var remaining = limit - curCount
  var drillCount = Math.min(drilldownHits.length, remaining > 0 ? remaining : 0)
  var hasDivider = curCount > 0 && drillCount > 0
  var drillSection = hasDivider ? "drilldown" : ""
  for (var d = 0; d < drillCount; d++) {
    var dh = drilldownHits[d]
    out.push(materializeDisplayRow(dh.meta, checkedResults, dh.meta.parentPath, dh.score, drillSection))
  }

  return { rows: out, totalCount: totalCount, hasDivider: hasDivider }
}

function childrenDisplayRows(index, visMap, checkedResults, activeId) {
  if (!index || !index.childrenByParent) return []
  var children = index.childrenByParent[activeId]
  if (!children || children.length === 0) return []

  var metaById = index.metaById
  var rows = []
  for (var i = 0; i < children.length; i++) {
    var child = children[i]
    if (visMap && visMap[child.id] === false) continue
    var meta = metaById[child.id]
    if (!meta) continue
    rows.push(materializeDisplayRow(meta, checkedResults, child.description, child.order, ""))
  }

  if (activeId === "apps") {
    rows.sort(function(a, b) {
      var aLabel = metaById[a.itemId] ? metaById[a.itemId].labelLower : String(a.label || "").toLowerCase()
      var bLabel = metaById[b.itemId] ? metaById[b.itemId].labelLower : String(b.label || "").toLowerCase()
      if (aLabel < bLabel) return -1
      if (aLabel > bLabel) return 1
      if (a.itemId < b.itemId) return -1
      if (a.itemId > b.itemId) return 1
      return 0
    })
  }

  return rows
}

// Commands a `checked:` expression reads a value out of. Every sibling row
// asks the same one -- Defaults > Browser has seven rows all comparing
// against `omarchy-default-browser` -- so the batch runs it once and the rows
// read the captured answer.
//
// The capture has to be eager. These are read inside `$(...)`, and a value
// cached while one expression runs lives in that subshell only, so a lazy
// memo never survives to the expression after it.
var GUARD_READERS = [
  "omarchy-channel-current",
  "omarchy-default-agent",
  "omarchy-default-browser",
  "omarchy-default-editor",
  "omarchy-default-terminal",
  "omarchy-dns"
]

// Package and command presence account for most of what the guards ask, and
// asked one at a time they are almost all fork: the shipped menu spends over
// a second on them. Answer them inside the guard process instead. These
// shadow the real commands for the batch only, so they have to agree with
// them everywhere, including for no arguments at all (present is true of
// nothing, missing is not).
//
// `pacman -Q` resolves a name through what installed packages provide, not
// just what they are called -- with gvim installed it reports `vim` as
// present -- so the set has to carry provides too, or `install.editor.vim`
// comes back and offers to install what is already there. A version
// constraint (`bash>=1`) is not a name any set can answer, so it goes to
// pacman itself; no shipped guard writes one.
//
// `pacman -Qi` wraps a long list across continuation lines whenever COLUMNS
// is set in the environment, which a login shell may well have done, so the
// parser follows the indented lines rather than reading the first one and
// dropping half of what is installed.
function guardHelpers() {
  return 'declare -A __omarchy_pkgs=()\n'
    + '__omarchy_cache_dir="${XDG_RUNTIME_DIR:-/tmp}"\n'
    + '__omarchy_pkg_cache="$__omarchy_cache_dir/omarchy-menu-pkgs.cache"\n'
    + '__omarchy_pkg_stamp="$(stat -c \'%Y\' /var/lib/pacman/local 2>/dev/null || echo 0)"\n'
    + '__omarchy_pkg_cached_stamp=""\n'
    + '[[ -r $__omarchy_pkg_cache ]] && IFS= read -r __omarchy_pkg_cached_stamp < "$__omarchy_pkg_cache"\n'
    + 'if [[ -n $__omarchy_pkg_stamp && $__omarchy_pkg_cached_stamp == "$__omarchy_pkg_stamp" ]]; then\n'
    + '  mapfile -t -s 1 __omarchy_pkg_names < "$__omarchy_pkg_cache"\n'
    + 'else\n'
    + '  mapfile -t __omarchy_pkg_names < <({ pacman -Qq; LC_ALL=C pacman -Qi'
    + " | awk '/^[A-Za-z]/ { provides = ($0 ~ /^Provides/); sub(/^[^:]*: /, \"\") }"
    + ' provides && $0 != "None" { n = split($0, p, " ");'
    + ' for (i = 1; i <= n; i++) { sub(/[<>=].*/, "", p[i]); print p[i] } }\'; } 2>/dev/null)\n'
    + '  if [[ -d $__omarchy_cache_dir && -n $__omarchy_pkg_stamp ]]; then\n'
    + '    __omarchy_tmp="$__omarchy_pkg_cache.$$"\n'
    + '    { printf \'%s\\n\' "$__omarchy_pkg_stamp"; printf \'%s\\n\' "${__omarchy_pkg_names[@]}"; } > "$__omarchy_tmp" && mv -f "$__omarchy_tmp" "$__omarchy_pkg_cache"\n'
    + '  fi\n'
    + 'fi\n'
    + 'for __omarchy_pkg in "${__omarchy_pkg_names[@]}"; do [[ -n $__omarchy_pkg ]] && __omarchy_pkgs[$__omarchy_pkg]=1; done\n'
    + '__omarchy_pkg_has() { [[ -n ${__omarchy_pkgs[$1]-} ]] && return 0; '
    + '[[ $1 == *[\\<\\>=]* ]] && { pacman -Q "$1" &>/dev/null; return; }; return 1; }\n'
    + 'omarchy-pkg-present() { local p; for p in "$@"; do __omarchy_pkg_has "$p" || return 1; done; return 0; }\n'
    + 'omarchy-pkg-missing() { local p; for p in "$@"; do __omarchy_pkg_has "$p" || return 0; done; return 1; }\n'
    + 'omarchy-cmd-present() { local c; for c in "$@"; do command -v "$c" &>/dev/null || return 1; done; return 0; }\n'
    + 'omarchy-cmd-missing() { local c; for c in "$@"; do command -v "$c" &>/dev/null || return 0; done; return 1; }\n'
}

// Pure-bash readers and tiny runtime caches for high-frequency menu guards
// that otherwise spawn dozens of subprocesses (Python/Rust/NTFS globs) on
// every single menu open.
function guardFastShadows(guards) {
  var out = ""
  var stateDirLoaded = false
  function ensureStateDir() {
    if (!stateDirLoaded) {
      out += '__omarchy_state_dir="${XDG_STATE_HOME:-$HOME/.local/state}/omarchy"\n'
      stateDirLoaded = true
    }
  }

  if (guards.indexOf("omarchy-screensaver-select") >= 0) {
    out += '__omarchy_ss_mode=""; __omarchy_ss_theme=""; __omarchy_ss_rot="false"\n'
      + '__omarchy_ss_cfg="${XDG_CONFIG_HOME:-$HOME/.config}/omarchy-screensaver/config.toml"\n'
      + 'if [[ -r $__omarchy_ss_cfg ]]; then\n'
      + '  __omarchy_ss_sec=""\n'
      + '  while IFS= read -r __omarchy_line || [[ -n $__omarchy_line ]]; do\n'
      + '    __omarchy_line="${__omarchy_line%%#*}"\n'
      + '    if [[ $__omarchy_line =~ ^[[:space:]]*\\[([^]]+)\\][[:space:]]*$ ]]; then __omarchy_ss_sec="${BASH_REMATCH[1]}"; continue; fi\n'
      + '    [[ $__omarchy_ss_sec == "general" && $__omarchy_line == *=* ]] || continue\n'
      + '    __omarchy_k="${__omarchy_line%%=*}"; __omarchy_v="${__omarchy_line#*=}"\n'
      + '    __omarchy_k="${__omarchy_k#"${__omarchy_k%%[![:space:]]*}"}"; __omarchy_k="${__omarchy_k%"${__omarchy_k##*[![:space:]]}"}"\n'
      + '    __omarchy_v="${__omarchy_v#"${__omarchy_v%%[![:space:]]*}"}"; __omarchy_v="${__omarchy_v%"${__omarchy_v##*[![:space:]]}"}"\n'
      + '    __omarchy_v="${__omarchy_v%\\"}"; __omarchy_v="${__omarchy_v#\\"}"\n'
      + '    case "$__omarchy_k" in\n'
      + '      mode) __omarchy_ss_mode="$__omarchy_v" ;;\n'
      + '      theme) __omarchy_ss_theme="$__omarchy_v" ;;\n'
      + '      rotation) __omarchy_ss_rot="$__omarchy_v" ;;\n'
      + '    esac\n'
      + '  done < "$__omarchy_ss_cfg"\n'
      + 'fi\n'
      + 'omarchy-screensaver-select() {\n'
      + '  case "$1" in\n'
      + '    is-mode) [[ $# -ge 2 && $__omarchy_ss_mode == "$2" ]] ;;\n'
      + '    is-theme) [[ $# -ge 2 && $__omarchy_ss_theme == "$2" ]] ;;\n'
      + '    is-rotation) [[ $__omarchy_ss_rot == "true" ]] ;;\n'
      + '    *) command omarchy-screensaver-select "$@" ;;\n'
      + '  esac\n'
      + '}\n'
  }

  if (guards.indexOf("omarchy-animation-style") >= 0) {
    ensureStateDir()
    out += '__omarchy_anim_style="tokyo"; __omarchy_anim_intensity="balanced"; __omarchy_anim_reduced="false"\n'
      + 'if [[ -r $__omarchy_state_dir/animation-style ]]; then\n'
      + '  IFS= read -r __omarchy_v < "$__omarchy_state_dir/animation-style" || :\n'
      + '  __omarchy_v="${__omarchy_v//[[:space:]]/}"\n'
      + '  case "$__omarchy_v" in default|unfold|liquid|snap|bloom|ignition|morph|orbit|parallax|quantum|cosmic|tokyo|ghost|snappy|cyberpunk|fluid|comic|jelly|matrix) __omarchy_anim_style="$__omarchy_v" ;; esac\n'
      + 'fi\n'
      + 'if [[ -r $__omarchy_state_dir/animation-intensity ]]; then\n'
      + '  IFS= read -r __omarchy_v < "$__omarchy_state_dir/animation-intensity" || :\n'
      + '  __omarchy_v="${__omarchy_v//[[:space:]]/}"\n'
      + '  case "$__omarchy_v" in subtle|balanced|expressive) __omarchy_anim_intensity="$__omarchy_v" ;; esac\n'
      + 'fi\n'
      + 'if [[ -r $__omarchy_state_dir/reduced-motion ]]; then\n'
      + '  IFS= read -r __omarchy_v < "$__omarchy_state_dir/reduced-motion" || :\n'
      + '  __omarchy_v="${__omarchy_v//[[:space:]]/}"\n'
      + '  case "$__omarchy_v" in true|false) __omarchy_anim_reduced="$__omarchy_v" ;; esac\n'
      + 'fi\n'
      + 'omarchy-animation-style() {\n'
      + '  case "$1" in\n'
      + '    get) [[ $# -ge 2 && $__omarchy_anim_style == "$2" ]] ;;\n'
      + '    intensity) [[ $2 == "get" && $# -ge 3 && $__omarchy_anim_intensity == "$3" ]] ;;\n'
      + '    reduced-motion) [[ $2 == "get" && $# -ge 3 && $__omarchy_anim_reduced == "$3" ]] ;;\n'
      + '    *) command omarchy-animation-style "$@" ;;\n'
      + '  esac\n'
      + '}\n'
  }

  if (guards.indexOf("omarchy-theme-transition") >= 0) {
    ensureStateDir()
    out += '__omarchy_trans_mode="color-morph"\n'
      + 'if [[ -r $__omarchy_state_dir/theme-transition-mode ]]; then\n'
      + '  __omarchy_v="$(<"$__omarchy_state_dir/theme-transition-mode")"\n'
      + '  __omarchy_v="${__omarchy_v//[[:space:]]/}"\n'
      + '  [[ -n $__omarchy_v ]] && __omarchy_trans_mode="$__omarchy_v"\n'
      + 'fi\n'
      + 'omarchy-theme-transition() {\n'
      + '  if [[ $1 == "get" && $# -ge 2 ]]; then [[ $__omarchy_trans_mode == "$2" ]]; else command omarchy-theme-transition "$@"; fi\n'
      + '}\n'
  }

  if (guards.indexOf("omarchy-theme-extras") >= 0) {
    out += 'omarchy-theme-extras() {\n'
      + '  local cache="$__omarchy_cache_dir/omarchy-menu-theme-extras.cache"\n'
      + '  local stamp now cached_stamp cached_rc cached_ts rc=0\n'
      + '  stamp="$(stat -Lc \'%Y\' "$HOME/.config/omarchy/themes" 2>/dev/null || echo 0)"\n'
      + '  now="${EPOCHSECONDS:-$(date +%s)}"\n'
      + '  if [[ -r $cache ]]; then\n'
      + '    IFS=: read -r cached_stamp cached_rc cached_ts < "$cache"\n'
      + '    if [[ $cached_stamp == "$stamp" && $((now - cached_ts)) -lt 120 ]]; then\n'
      + '      return "${cached_rc:-1}"\n'
      + '    fi\n'
      + '  fi\n'
      + '  command omarchy-theme-extras >/dev/null 2>&1 || rc=$?\n'
      + '  if [[ -d $__omarchy_cache_dir ]]; then\n'
      + '    printf \'%s:%s:%s\\n\' "$stamp" "$rc" "$now" > "$cache.$$" && mv -f "$cache.$$" "$cache"\n'
      + '  fi\n'
      + '  return "$rc"\n'
      + '}\n'
  }

  if (guards.indexOf("__omarchy_gsr_running") >= 0) {
    out += '__omarchy_gsr=0\n'
      + 'for __omarchy_cmdf in /proc/[0-9]*/cmdline; do\n'
      + '  [[ -r $__omarchy_cmdf ]] || continue\n'
      + '  IFS= read -r -d \'\' __omarchy_arg0 < "$__omarchy_cmdf" || continue\n'
      + '  if [[ $__omarchy_arg0 == gpu-screen-recorder || $__omarchy_arg0 == */gpu-screen-recorder ]]; then __omarchy_gsr=1; break; fi\n'
      + 'done\n'
      + '__omarchy_gsr_running() { (( __omarchy_gsr )); }\n'
  }

  // Shared helper for tiny TTL-cached guard commands (avoids slow forks on every open).
  out += '__omarchy_cached_stdout() {\n'
    + '  local key="$1" ttl="$2"; shift 2\n'
    + '  local cache="$__omarchy_cache_dir/omarchy-menu-g-$key.cache"\n'
    + '  local now="${EPOCHSECONDS:-$(date +%s)}" ts="" val=""\n'
    + '  if [[ -r $cache ]]; then\n'
    + '    { IFS= read -r ts; val="$(cat)"; } < "$cache"\n'
    + '    if [[ $ts =~ ^[0-9]+$ && $((now - ts)) -lt $ttl ]]; then\n'
    + '      printf \'%s\' "$val"\n'
    + '      return 0\n'
    + '    fi\n'
    + '  fi\n'
    + '  val="$("$@" 2>/dev/null || :)"\n'
    + '  if [[ -d $__omarchy_cache_dir ]]; then\n'
    + '    printf \'%s\\n%s\' "$now" "$val" > "$cache.$$" && mv -f "$cache.$$" "$cache"\n'
    + '  fi\n'
    + '  printf \'%s\' "$val"\n'
    + '}\n'
    + '__omarchy_cached_rc() {\n'
    + '  local key="$1" ttl="$2"; shift 2\n'
    + '  local cache="$__omarchy_cache_dir/omarchy-menu-g-$key.cache"\n'
    + '  local now="${EPOCHSECONDS:-$(date +%s)}" ts="" rc=0\n'
    + '  if [[ -r $cache ]]; then\n'
    + '    IFS=: read -r ts rc < "$cache"\n'
    + '    if [[ $ts =~ ^[0-9]+$ && $((now - ts)) -lt $ttl ]]; then\n'
    + '      return "${rc:-1}"\n'
    + '    fi\n'
    + '  fi\n'
    + '  "$@" >/dev/null 2>&1 || rc=$?\n'
    + '  if [[ -d $__omarchy_cache_dir ]]; then\n'
    + '    printf \'%s:%s\\n\' "$now" "$rc" > "$cache.$$" && mv -f "$cache.$$" "$cache"\n'
    + '  fi\n'
    + '  return "$rc"\n'
    + '}\n'

  if (guards.indexOf("omarchy-hw-webcam") >= 0) {
    out += 'omarchy-hw-webcam() { __omarchy_cached_rc webcam 60 command omarchy-hw-webcam; }\n'
  }
  if (guards.indexOf("omarchy-hw-hybrid-gpu") >= 0) {
    out += 'omarchy-hw-hybrid-gpu() { __omarchy_cached_rc hybrid-gpu 300 command omarchy-hw-hybrid-gpu; }\n'
  }
  if (guards.indexOf("omarchy-network-status") >= 0) {
    out += 'omarchy-network-status() { __omarchy_cached_stdout net-status 10 command omarchy-network-status "$@"; }\n'
  }

  return out
}

// Substitute the captured answer into the expression rather than shadowing
// the reader with a function. `$(reader)` and the variable holding what it
// printed are interchangeable -- both strip trailing newlines, both split the
// same way unquoted -- while a function would also catch `command -v reader`,
// `VAR=x reader`, and every other form, and answer those wrong. Anything but
// the plain substitution is left alone to run the real command.
function guardPrelude(guards) {
  var prelude = guardHelpers() + guardFastShadows(guards)

  for (var i = 0; i < GUARD_READERS.length; i++) {
    // The guards arrive already substituted, so what marks a reader as wanted
    // is the slot standing in for it, not the call it replaced.
    if (guards.indexOf(guardReaderSlot(i)) < 0) continue
    var reader = GUARD_READERS[i]
    if (reader === "omarchy-default-editor") {
      prelude += '__omarchy_read_' + i + '=""\n'
        + '[[ -r $HOME/.local/state/omarchy/defaults/editor ]] && IFS= read -r __omarchy_read_' + i + ' < "$HOME/.local/state/omarchy/defaults/editor" || :\n'
        + '[[ -n ${__omarchy_read_' + i + '} ]] || __omarchy_read_' + i + '="nvim"\n'
    } else if (reader === "omarchy-default-agent") {
      prelude += '__omarchy_read_' + i + '=""\n'
        + '[[ -r $HOME/.config/omarchy/defaults/agent ]] && IFS= read -r __omarchy_read_' + i + ' < "$HOME/.config/omarchy/defaults/agent" || :\n'
    } else if (reader === "omarchy-channel-current") {
      prelude += '__omarchy_read_' + i + '="$(__omarchy_cached_stdout "channel-${__omarchy_pkg_stamp}" 300 omarchy-channel-current)" || :\n'
    } else if (reader === "omarchy-default-terminal") {
      prelude += '__omarchy_read_' + i + '="$(__omarchy_cached_stdout def-term 15 omarchy-default-terminal)" || :\n'
    } else if (reader === "omarchy-default-browser") {
      prelude += '__omarchy_read_' + i + '="$(__omarchy_cached_stdout def-browser 15 omarchy-default-browser)" || :\n'
    } else if (reader === "omarchy-dns") {
      prelude += '__omarchy_read_' + i + '="$(__omarchy_cached_stdout dns 15 omarchy-dns)" || :\n'
    } else {
      // `|| :` so a reader that exits nonzero cannot take the batch down with
      // it under a login shell that turned on errexit.
      prelude += "__omarchy_read_" + i + "=$(" + reader + " 2>/dev/null) || :\n"
    }
  }

  return prelude
}

function guardReaderSlot(index) {
  return "${__omarchy_read_" + index + "}"
}

function substituteGuardReaders(expression) {
  for (var i = 0; i < GUARD_READERS.length; i++)
    expression = expression.split("$(" + GUARD_READERS[i] + ")").join(guardReaderSlot(i))

  expression = expression
    .replace(/(?:\/home\/[^/\s]+|\$HOME)\/\.local\/bin\/omarchy-screensaver-select(?=\s)/g, "omarchy-screensaver-select")
    .split("pgrep -f '^gpu-screen-recorder'").join("__omarchy_gsr_running")

  return expression
}

function guardLine(id, tag, expression) {
  return "if { " + substituteGuardReaders(expression) + "; } >/dev/null 2>&1; then echo "
    + id + ":" + tag + ":1; else echo " + id + ":" + tag + ":0; fi\n"
}

// One bash script for every `when:` and `checked:` in the menu, reporting
// `<id>:<w|c>:<0|1>` per line. Speed is the whole point: the menu opens on
// the last evaluation's answers, so however long this takes is how long a row
// can contradict the state it describes.
function guardScript(items) {
  var guards = ""
  var ids = Object.keys(items || {})

  for (var i = 0; i < ids.length; i++) {
    var entry = items[ids[i]]
    if (!entry) continue
    if (entry.when) guards += guardLine(ids[i], "w", entry.when)
    if (entry.checked) guards += guardLine(ids[i], "c", entry.checked)
  }

  return guards ? guardPrelude(guards) + guards : ""
}

if (typeof module !== "undefined") {
  module.exports = {
    guardReaders: GUARD_READERS,
    guardScript: guardScript,
    stripJsonc: stripJsonc,
    normalizeAliases: normalizeAliases,
    normalizeItem: normalizeItem,
    parseMenuJsonc: parseMenuJsonc,
    mergeMenuSources: mergeMenuSources,
    mergeAppRows: mergeAppRows,
    swapProviderRows: swapProviderRows,
    item: item,
    resolveRoute: resolveRoute,
    slugify: slugify,
    depthFor: depthFor,
    pathFor: pathFor,
    parentPathFor: parentPathFor,
    isDescendantOf: isDescendantOf,
    childCount: childCount,
    isVisible: isVisible,
    labelFor: labelFor,
    searchableToken: searchableToken,
    leafIdFor: leafIdFor,
    nameSearchText: nameSearchText,
    termInSearchWords: termInSearchWords,
    descriptionTextMatches: descriptionTextMatches,
    matchesQuery: matchesQuery,
    searchScore: searchScore,
    displayRow: displayRow,
    buildIndex: buildIndex,
    computeVisibility: computeVisibility,
    searchIndexed: searchIndexed,
    childrenDisplayRows: childrenDisplayRows
  }
}
