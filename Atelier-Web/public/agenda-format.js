/** Formatage structuré et lisible des détails d’événements de l’Agenda (zéro JSON brut affiché). */
const esc = x => String(x ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]))
const baseName = p => String(p ?? '').split(/[\\/]/).filter(Boolean).pop() || String(p ?? '')
const fmtNum = n => Number(n).toLocaleString('fr-FR', { maximumFractionDigits: 2 })

const PROFILES = {
  plexi_scotch: 'Gravure · Plexiglas',
  papier_feutre: 'Dessin · Feutre',
}
const METHODS = {
  equilibre: 'Équilibré',
  axe: 'Axe médian',
  contour: 'Contour',
  original: 'Original',
  fin: 'Fin',
}

function parseBool(v) {
  const s = String(v ?? '').trim().toLowerCase()
  if (s === 'true' || s === 'oui' || s === '1') return true
  if (s === 'false' || s === 'non' || s === '0') return false
  return null
}

function extractComposition(segment) {
  const m = segment.match(/^Composition\s+(\{[\s\S]*\})$/i)
  if (!m) return null
  try {
    const parsed = JSON.parse(m[1])
    return parsed && typeof parsed === 'object' ? parsed : null
  } catch {
    return null
  }
}

export function formatAgendaDetails(rawDetails, opts = {}) {
  const preview = typeof opts.preview === 'function' ? opts.preview : (id => '/api/preview?id=' + encodeURIComponent(id))
  const fichier = opts.fichier || ''
  const text = String(rawDetails ?? '').trim()
  if (!text && !fichier) return ''

  const lines = text.split(/\r?\n/).map(l => l.trim()).filter(Boolean)
  const kv = new Map()
  const extraPairs = []
  const notes = []
  let composition = null
  let traitsLine = null
  let idleLine = null
  let estLine = null
  let estModel = ''

  for (const line of lines) {
    // Ligne métriques "Traits 591 → 591 • déplacement à vide 24546 → 1049 mm"
    if (/^Traits\s+\d+/i.test(line) || /déplacement à vide/i.test(line)) {
      const tm = line.match(/Traits\s+([\d\s]+)\s*→\s*([\d\s]+)/i)
      if (tm) traitsLine = { before: Number(tm[1].replace(/\s/g, '')), after: Number(tm[2].replace(/\s/g, '')) }
      const vm = line.match(/déplacement à vide\s+([\d\s.,]+)\s*→\s*([\d\s.,]+)\s*mm/i)
      if (vm) {
        idleLine = {
          before: Number(vm[1].replace(/\s/g, '').replace(',', '.')),
          after: Number(vm[2].replace(/\s/g, '').replace(',', '.')),
        }
      }
      if (!tm && !vm) notes.push(line)
      continue
    }

    // Ligne estimation "Estimation 00:12:44 → 00:04:54 (modèle ...)"
    const em = line.match(/^Estimation\s+([0-9:]+)\s*→\s*([0-9:]+)(?:\s*\(([^)]+)\))?/i)
    if (em) {
      estLine = { before: em[1], after: em[2] }
      estModel = em[3] || ''
      continue
    }

    // Ligne clé/valeur séparée par " · " (sans casser un éventuel JSON contenant des points médians)
    if (line.includes(' · ') && /^(?:Support|Largeur|Hauteur|Marge|Profil|Rotation|Miroir|Geometrie|Géométrie|Traits|Composition|Vitesse|Pression|Passes|Profondeur)\b/i.test(line)) {
      // Protéger temporairement le JSON Composition {...}
      let work = line
      const compMatch = work.match(/Composition\s+(\{.*\})(?=\s*·\s*[A-ZÀ-Ÿa-z]|\s*$)/)
      if (compMatch) {
        const c = extractComposition('Composition ' + compMatch[1])
        if (c) {
          composition = c
          work = work.replace(compMatch[0], '__COMPOSITION__')
        }
      }
      const parts = work.split(/\s*·\s*/).filter(Boolean)
      for (const part of parts) {
        if (part === '__COMPOSITION__') continue
        const c2 = extractComposition(part)
        if (c2) { composition = c2; continue }
        const pair = part.match(/^([A-Za-zÀ-ÿ][A-Za-zÀ-ÿ0-9 _/-]*)\s+(\S+)$/)
        if (!pair) { notes.push(part); continue }
        const k = pair[1].trim()
        const v = pair[2].trim()
        const norm = k.toLowerCase().normalize('NFD').replace(/\p{M}/gu, '')
        kv.set(norm, { label: k, value: v })
      }
      continue
    }

    notes.push(line)
  }

  const hasStructured = composition || kv.size >= 2 || traitsLine || idleLine || estLine
  if (!hasStructured) {
    if (fichier) {
      const thumb = `<img class="ev-source" src="${esc(preview(fichier))}" alt="${esc(baseName(fichier))}" width="84" height="84" loading="lazy" decoding="async">`
      return `<div class="ev-with-media">${thumb}<p>${esc(text)}</p></div>`
    }
    return `<p>${esc(text)}</p>`
  }

  // Cartes métriques principales
  const metrics = []
  const profilRaw = kv.get('profil')?.value
  if (profilRaw) {
    metrics.push({ label: 'Profil', value: PROFILES[profilRaw] || profilRaw })
  }

  const sw = kv.get('support largeur mm')?.value
  const sh = kv.get('support hauteur mm')?.value
  if (sw && sh) {
    metrics.push({ label: 'Support', value: `${fmtNum(sw)} × ${fmtNum(sh)} mm` })
  } else if (sw) {
    metrics.push({ label: 'Largeur support', value: `${fmtNum(sw)} mm` })
  }

  const traitsVal = traitsLine ? traitsLine.after : (kv.get('traits')?.value ? Number(kv.get('traits').value) : null)
  if (Number.isFinite(traitsVal)) {
    const sub = traitsLine && traitsLine.before !== traitsLine.after ? `avant : ${fmtNum(traitsLine.before)}` : ''
    metrics.push({ label: 'Traits', value: fmtNum(traitsVal), sub })
  }

  if (idleLine && Number.isFinite(idleLine.before) && Number.isFinite(idleLine.after)) {
    const gain = idleLine.before > 0 ? Math.round((1 - idleLine.after / idleLine.before) * 100) : 0
    metrics.push({
      label: 'À vide',
      value: `${fmtNum(idleLine.after)} mm`,
      sub: gain > 0 ? `−${gain} % (avant ${fmtNum(idleLine.before)} mm)` : `avant ${fmtNum(idleLine.before)} mm`,
    })
  }

  if (estLine) {
    metrics.push({
      label: 'Estimation',
      value: estLine.after,
      sub: estLine.before !== estLine.after ? `avant : ${estLine.before}` : '',
    })
  }

  const geo = parseBool(kv.get('geometrie ok')?.value)
  if (geo !== null) {
    metrics.push({
      label: 'Géométrie',
      value: geo ? 'Valide' : 'À corriger',
      badge: geo ? 'ok' : 'warn',
    })
  }

  // Détails techniques secondaires (fermés par défaut)
  const used = new Set(['profil', 'support largeur mm', 'support hauteur mm', 'traits', 'geometrie ok'])
  const margin = kv.get('marge mm')?.value
  if (margin) { extraPairs.push(['Marge', `${fmtNum(margin)} mm`]); used.add('marge mm') }
  const width = kv.get('largeur mm')?.value
  if (width) { extraPairs.push(['Largeur motif', `${fmtNum(width)} mm`]); used.add('largeur mm') }
  const rot = kv.get('rotation')?.value
  if (rot !== undefined) { extraPairs.push(['Rotation', `${rot}°`]); used.add('rotation') }
  const mir = parseBool(kv.get('miroir')?.value)
  if (mir !== null) { extraPairs.push(['Miroir', mir ? 'Oui' : 'Non']); used.add('miroir') }
  if (composition && composition.ecart !== undefined) {
    extraPairs.push(['Écart entre motifs', `${fmtNum(composition.ecart)} mm`])
  }
  if (estModel) extraPairs.push(['Modèle d’estimation', estModel])
  for (const [norm, entry] of kv.entries()) {
    if (!used.has(norm)) extraPairs.push([entry.label, entry.value])
  }

  const parts = []

  if (metrics.length) {
    parts.push(`<dl class="ev-metrics">${metrics.map(m => {
      const valHtml = m.badge
        ? `<span class="ev-badge ev-${m.badge}">${esc(m.value)}</span>`
        : esc(m.value)
      return `<div><dt>${esc(m.label)}</dt><dd>${valHtml}${m.sub ? `<small>${esc(m.sub)}</small>` : ''}</dd></div>`
    }).join('')}</dl>`)
  }

  if (composition?.objets?.length) {
    parts.push(`<ul class="ev-objects" aria-label="Motifs placés">${composition.objets.map(obj => {
      const name = baseName(obj.id)
      const chips = []
      if (Number.isFinite(Number(obj.width))) chips.push(`${fmtNum(obj.width)} mm`)
      if (Number.isFinite(Number(obj.x)) && Number.isFinite(Number(obj.y))) chips.push(`X ${fmtNum(obj.x)} · Y ${fmtNum(obj.y)} mm`)
      if (obj.methode) chips.push(METHODS[obj.methode] || obj.methode)
      if (Number.isFinite(Number(obj.pointe))) chips.push(`Pointe ${fmtNum(obj.pointe)} mm`)
      if (Number.isFinite(Number(obj.lissage)) && Number(obj.lissage) > 0) chips.push(`Lissage ${fmtNum(obj.lissage)} mm`)
      if (Number(obj.rotation)) chips.push(`${obj.rotation}°`)
      if (obj.mirror) chips.push('Miroir')
      const thumb = obj.id
        ? `<img class="ev-thumb" src="${esc(preview(obj.id))}" alt="${esc(name)}" width="68" height="68" loading="lazy" decoding="async">`
        : ''
      return `<li>${thumb}<div class="ev-obj-info"><b>${esc(name)}</b><span class="ev-chips">${chips.map(c => `<span>${esc(c)}</span>`).join('')}</span></div></li>`
    }).join('')}</ul>`)
  } else if (fichier) {
    const thumb = `<img class="ev-source" src="${esc(preview(fichier))}" alt="${esc(baseName(fichier))}" width="84" height="84" loading="lazy" decoding="async">`
    const rest = parts.splice(0).join('')
    parts.push(`<div class="ev-with-media">${thumb}<div class="stack">${rest}</div></div>`)
  }

  if (notes.length) {
    parts.push(`<p>${esc(notes.join('\n'))}</p>`)
  }

  if (extraPairs.length) {
    parts.push(`<details class="ev-more"><summary>Détails techniques</summary><dl class="ev-kv">${extraPairs.map(([k, v]) => `<div><dt>${esc(k)}</dt><dd>${esc(v)}</dd></div>`).join('')}</dl></details>`)
  }

  return parts.join('')
}
