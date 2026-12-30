/** Auto-alignement magnétique sur les demi-mesures, quarts, bords, autres motifs et écarts. */
const EPS = 1e-6
const TIE_MM = 0.35

const fmtGap = g => Number(g).toLocaleString('fr-FR', { maximumFractionDigits: 2 })

function buildTargets(axis, a, bounds, sheetSize, others, gap, crossPos) {
  const [l, t, r, b] = bounds
  const isX = axis === 'x'
  const min = isX ? l : t
  const max = isX ? r : b
  const span = max - min
  const crossMin = isX ? t : l
  const crossMax = isX ? b : r
  const sheetLen = isX ? sheetSize.w : sheetSize.h
  const sheetCross = isX ? sheetSize.h : sheetSize.w
  const size = isX ? a.w : a.h
  const crossSize = isX ? a.h : a.w
  const crossStart = crossPos
  const crossEnd = crossStart + crossSize
  const allAnchors = [0, size / 2, size]
  const targets = []

  // Demi-mesures, quarts et bords de la zone utile.
  const zoneMarks = [
    [0.5, '½ zone', 0, 'half'],
    [0.25, '¼ zone', 1, 'quarter'],
    [0.75, '¾ zone', 1, 'quarter'],
  ]
  for (const [frac, label, priority, kind] of zoneMarks) {
    targets.push({ pos: min + span * frac, from: crossMin, to: crossMax, label, priority, kind, anchors: allAnchors })
  }
  targets.push({ pos: min, from: crossMin, to: crossMax, label: 'Bord', priority: 2, kind: 'edge', anchors: [0] })
  targets.push({ pos: max, from: crossMin, to: crossMax, label: 'Bord', priority: 2, kind: 'edge', anchors: [size] })

  // Demi-mesures et quarts du support complet s’ils diffèrent de la zone utile.
  const sheetMarks = [
    [0.5, '½ support', 0, 'half'],
    [0.25, '¼ support', 1, 'quarter'],
    [0.75, '¾ support', 1, 'quarter'],
  ]
  for (const [frac, label, priority, kind] of sheetMarks) {
    const pos = sheetLen * frac
    if (Math.abs(pos - (min + span * frac)) > 0.2) {
      targets.push({ pos, from: 0, to: sheetCross, label, priority, kind, anchors: allAnchors })
    }
  }

  // Alignement et écart exact avec les autres motifs.
  for (const z of others) {
    const zMin = isX ? z.x : z.y
    const zSize = isX ? z.w : z.h
    const zMax = zMin + zSize
    const zCrossMin = isX ? z.y : z.x
    const zCrossMax = zCrossMin + (isX ? z.h : z.w)
    const spanFrom = Math.min(crossStart, zCrossMin)
    const spanTo = Math.max(crossEnd, zCrossMax)

    for (const pos of [zMin, zMin + zSize / 2, zMax]) {
      targets.push({ pos, from: spanFrom, to: spanTo, label: 'Aligné', priority: 0, kind: 'align', anchors: allAnchors })
    }

    if (gap > 0 && crossStart <= zCrossMax + gap && crossEnd >= zCrossMin - gap) {
      const gapFrom = Math.min(crossStart, zCrossMin)
      const gapTo = Math.max(crossEnd, zCrossMax)
      const gapLabel = `Écart ${fmtGap(gap)} mm`
      targets.push({ pos: zMax + gap, from: gapFrom, to: gapTo, label: gapLabel, priority: 1, kind: 'gap', anchors: [0] })
      targets.push({ pos: zMin - gap, from: gapFrom, to: gapTo, label: gapLabel, priority: 1, kind: 'gap', anchors: [size] })
    }
  }

  // Milieu entre deux motifs lorsque l’espace libre peut contenir le motif.
  if (others.length >= 2) {
    const sorted = [...others].sort((p, q) => (isX ? p.x - q.x : p.y - q.y))
    for (let i = 0; i < sorted.length - 1; i++) {
      const z1 = sorted[i]
      const z2 = sorted[i + 1]
      const z1End = (isX ? z1.x + z1.w : z1.y + z1.h)
      const z2Start = (isX ? z2.x : z2.y)
      if (z2Start - z1End < size - EPS) continue
      const z1CrossMin = isX ? z1.y : z1.x
      const z1CrossMax = z1CrossMin + (isX ? z1.h : z1.w)
      const z2CrossMin = isX ? z2.y : z2.x
      const z2CrossMax = z2CrossMin + (isX ? z2.h : z2.w)
      targets.push({
        pos: (z1End + z2Start) / 2,
        from: Math.min(crossStart, z1CrossMin, z2CrossMin),
        to: Math.max(crossEnd, z1CrossMax, z2CrossMax),
        label: 'Milieu',
        priority: 0,
        kind: 'mid',
        anchors: [size / 2],
      })
    }
  }

  return targets
}

function pickBest(rawStart, size, min, max, targets, threshold) {
  let best = null
  for (const target of targets) {
    for (const anchor of target.anchors) {
      const snappedStart = target.pos - anchor
      if (snappedStart < min - EPS || snappedStart + size > max + EPS) continue
      const dist = Math.abs(snappedStart - rawStart)
      if (dist > threshold) continue
      if (
        !best ||
        dist < best.dist - TIE_MM ||
        (Math.abs(dist - best.dist) <= TIE_MM && target.priority < best.priority)
      ) {
        best = {
          value: Math.max(min, Math.min(max - size, snappedStart)),
          dist,
          priority: target.priority,
          target,
        }
      }
    }
  }
  return best
}

export function snapPosition(rawX, rawY, a, opts = {}) {
  const bounds = opts.bounds
  if (!bounds || bounds.length !== 4 || !a) {
    return { x: rawX, y: rawY, guides: [] }
  }
  const [l, t, r, b] = bounds
  const sheetSize = opts.sheetSize || { w: r, h: b }
  const others = opts.others || []
  const gap = Number.isFinite(opts.gap) ? opts.gap : 5
  const threshold = Number.isFinite(opts.threshold) ? opts.threshold : 3

  const targetsX = buildTargets('x', a, bounds, sheetSize, others, gap, rawY)
  const bestX = pickBest(rawX, a.w, l, r, targetsX, threshold)
  const x = bestX ? bestX.value : rawX

  const targetsY = buildTargets('y', a, bounds, sheetSize, others, gap, rawX)
  const bestY = pickBest(rawY, a.h, t, b, targetsY, threshold)
  const y = bestY ? bestY.value : rawY

  const guides = []
  if (bestX) {
    const { pos, from, to, label, kind } = bestX.target
    guides.push({ axis: 'x', pos, from, to, label, kind })
  }
  if (bestY) {
    const { pos, from, to, label, kind } = bestY.target
    guides.push({ axis: 'y', pos, from, to, label, kind })
  }
  return { x, y, guides }
}
