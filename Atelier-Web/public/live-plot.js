/** Rendu du parcours en direct : gris prévu, noir épais tracé, croix X/Y machine, zoom/pan fluide et ETA géométrique. */
export function drawLivePath(g, trace, d, W = 1300, H = 1100, opts = {}) {
  const [x, y, r, b] = trace.box
  const pad = 56
  const k0 = Math.min((W - pad * 2) / Math.max(1, r - x), (H - pad * 2) / Math.max(1, b - y))
  const X0 = u => W / 2 + (u - (x + r) / 2) * k0
  const Y0 = v => H / 2 + (v - (y + b) / 2) * k0
  const view = opts.view || {}
  const zoom = Math.max(1, Number(view.zoom) || 1)
  const panX = Number(view.panX) || 0
  const panY = Number(view.panY) || 0
  const X = u => W / 2 + (X0(u) - W / 2) * zoom + panX
  const Y = v => H / 2 + (Y0(v) - H / 2) * zoom + panY
  const invScale = 1 / Math.sqrt(zoom)
  const lastCount = Math.max(0, Math.min(trace.paths.length, d.completed || 0))
  const end = d.position_pas
  const head = opts.pos || end || (d.parked ? [0, 0, 10] : trace.paths[lastCount - 1]?.at(-1))

  g.clearRect(0, 0, W, H)
  g.lineJoin = 'round'
  g.lineCap = 'round'

  // Couche 1 : traits prévus restants
  g.beginPath()
  g.strokeStyle = '#c7cfc9'
  g.lineWidth = zoom === 1 ? 2 : Math.max(1, 2 * invScale)
  for (let i = lastCount; i < trace.paths.length; i++) {
    const pts = trace.paths[i]
    if (!pts?.length) continue
    g.moveTo(X(pts[0][0]), Y(pts[0][1]))
    for (let j = 1; j < pts.length; j++) g.lineTo(X(pts[j][0]), Y(pts[j][1]))
  }
  g.stroke()

  // Couche 2 : traits confirmés en noir épais
  g.beginPath()
  g.strokeStyle = '#111111'
  g.lineWidth = zoom === 1 ? 4.6 : Math.max(2, 4.6 * invScale)
  for (let i = 0; i < lastCount; i++) {
    const pts = trace.paths[i]
    if (!pts?.length) continue
    g.moveTo(X(pts[0][0]), Y(pts[0][1]))
    for (let j = 1; j < pts.length; j++) g.lineTo(X(pts[j][0]), Y(pts[j][1]))
  }
  g.stroke()

  // Couche 3 : trait en cours quand la pointe est posée (avec progression fluide éventuelle)
  const currentPath = trace.paths[lastCount]
  if (head?.[2] === 11 && currentPath?.length > 1) {
    let idx = Number.isFinite(opts.partialIndex) ? opts.partialIndex : -1
    if (idx < 0 && end?.[2] === 11) {
      idx = currentPath.findIndex(([u, v], i) => i > 0 && u === end[0] && v === end[1])
    }
    if (idx > 0) {
      const whole = Math.min(currentPath.length - 1, Math.floor(idx))
      g.beginPath()
      g.strokeStyle = '#000000'
      g.lineWidth = zoom === 1 ? 5.2 : Math.max(2.4, 5.2 * invScale)
      g.moveTo(X(currentPath[0][0]), Y(currentPath[0][1]))
      for (let j = 1; j <= whole; j++) g.lineTo(X(currentPath[j][0]), Y(currentPath[j][1]))
      if (whole < currentPath.length - 1 && idx > whole) {
        const frac = idx - whole
        const [ax, ay] = currentPath[whole]
        const [bx, by] = currentPath[whole + 1]
        g.lineTo(X(ax + (bx - ax) * frac), Y(ay + (by - ay) * frac))
      } else if (opts.pos) {
        g.lineTo(X(head[0]), Y(head[1]))
      }
      g.stroke()
    }
  }

  // Couche 4 : croix X/Y live de la position machine
  const penDown = head?.[2] === 11
  if (head) {
    const px = Math.max(26, Math.min(W - 26, X(head[0])))
    const py = Math.max(26, Math.min(H - 26, Y(head[1])))

    g.beginPath()
    g.strokeStyle = '#d9481f'
    g.lineWidth = 2
    g.setLineDash([12, 7])
    g.moveTo(0, py)
    g.lineTo(W, py)
    g.moveTo(px, 0)
    g.lineTo(px, H)
    g.stroke()
    g.setLineDash([])

    // Bras pleins de la croix autour de la pointe
    const arm = 26
    g.beginPath()
    g.strokeStyle = '#d9481f'
    g.lineWidth = 3
    g.moveTo(Math.max(0, px - arm), py)
    g.lineTo(Math.min(W, px + arm), py)
    g.moveTo(px, Math.max(0, py - arm))
    g.lineTo(px, Math.min(H, py + arm))
    g.stroke()

    // Halo blanc + marqueur de tête (plein si pointe posée, anneau si relevée)
    g.beginPath()
    g.fillStyle = '#ffffff'
    g.arc(px, py, penDown ? 16 : 15, 0, 2 * Math.PI)
    g.fill()

    g.beginPath()
    g.strokeStyle = '#d9481f'
    g.lineWidth = 3
    g.arc(px, py, penDown ? 15 : 14, 0, 2 * Math.PI)
    g.stroke()

    g.beginPath()
    g.fillStyle = '#d9481f'
    g.arc(px, py, penDown ? 7 : 3, 0, 2 * Math.PI)
    g.fill()

    // Étiquettes des axes X et Y en mm
    g.font = '600 20px "Segoe UI", sans-serif'
    g.textBaseline = 'middle'
    g.textAlign = 'center'

    const xLabel = 'X ' + (head[0] / 20).toFixed(1) + ' mm'
    const yLabel = 'Y ' + (head[1] / 20).toFixed(1) + ' mm'
    const pillH = 30
    const xW = Math.max(122, xLabel.length * 11 + 20)
    const yW = Math.max(122, yLabel.length * 11 + 20)
    const xBox = Math.max(8, Math.min(W - xW - 8, px - xW / 2))
    const yBox = Math.max(44, Math.min(H - pillH - 8, py - pillH / 2))

    g.fillStyle = '#113f38ee'
    g.fillRect(xBox, 8, xW, pillH)
    g.fillRect(8, yBox, yW, pillH)

    g.fillStyle = '#ffffff'
    g.fillText(xLabel, xBox + xW / 2, 8 + pillH / 2)
    g.fillText(yLabel, 8 + yW / 2, yBox + pillH / 2)
  }

  return { pos: head, penDown, X, Y, X0, Y0, k0 }
}

/** Cadence réelle mesurée Curio 2 après optimisation USB (base pour prévisions et ETA). */
export const drawMmPerSec = speed => 18 + 7 * (Math.max(1, Math.min(10, Number(speed) || 1)) - 1)
export const TRAVEL_MM_S = 45
export const STROKE_OVERHEAD_S = 1.15

/** Estimateur d’ETA pondéré par la longueur réelle des traits restants, adaptatif aux changements de vitesse. */
export function createEtaTracker(trace, speed = 1) {
  const paths = trace?.paths || []
  const n = paths.length
  const drawMm = new Float64Array(n)
  const travelMm = new Float64Array(n)
  let prev = [0, 0]
  for (let i = 0; i < n; i++) {
    const pts = paths[i]
    if (pts?.length) {
      travelMm[i] = Math.hypot(pts[0][0] - prev[0], pts[0][1] - prev[1]) / 20
      let draw = 0
      for (let j = 1; j < pts.length; j++) {
        draw += Math.hypot(pts[j][0] - pts[j - 1][0], pts[j][1] - pts[j - 1][1]) / 20
      }
      drawMm[i] = draw
      prev = pts[pts.length - 1]
    }
  }
  const cum = new Float64Array(n + 1)
  let curSpeed = Math.max(1, Math.min(10, Number(speed) || 1))
  let totalWeight = 0
  const rebuildCum = spd => {
    curSpeed = Math.max(1, Math.min(10, Number(spd) || 1))
    const vDraw = drawMmPerSec(curSpeed)
    cum[0] = 0
    for (let i = 0; i < n; i++) {
      cum[i + 1] = cum[i] + drawMm[i] / vDraw + travelMm[i] / TRAVEL_MM_S + STROKE_OVERHEAD_S
    }
    totalWeight = cum[n]
  }
  rebuildCum(curSpeed)

  let baseCompleted = null
  let baseElapsed = null
  let smoothEta = null

  return {
    get totalWeight() { return totalWeight },
    update(completed, elapsedS, status, currentSpeed) {
      const c = Math.max(0, Math.min(n, Math.floor(completed || 0)))
      const progressPct = totalWeight > 0 ? Math.min(100, (cum[c] * 100) / totalWeight) : 0
      if (status !== 'running') return { eta_s: c >= n ? 0 : smoothEta, progressPct }
      const nextSpd = Number(currentSpeed)
      if (Number.isFinite(nextSpd) && nextSpd >= 1 && nextSpd <= 10 && nextSpd !== curSpeed) {
        rebuildCum(nextSpd)
        baseCompleted = c
        baseElapsed = Number(elapsedS) || 0
      } else if (baseCompleted === null || c < baseCompleted || (elapsedS ?? 0) < baseElapsed) {
        baseCompleted = c
        baseElapsed = Number(elapsedS) || 0
      }
      const doneWeight = Math.max(0, cum[c] - cum[baseCompleted])
      const remWeight = Math.max(0, totalWeight - cum[c])
      let ratio = 1
      const dt = Math.max(0, (Number(elapsedS) || 0) - baseElapsed)
      if (doneWeight >= 4 && dt >= 3) {
        const obsRatio = Math.max(0.1, Math.min(25.0, dt / doneWeight))
        const alpha = Math.min(0.92, doneWeight / 30)
        ratio = 1 + (obsRatio - 1) * alpha
      }
      const rawEta = remWeight * ratio
      smoothEta = smoothEta === null ? rawEta : smoothEta * 0.8 + rawEta * 0.2
      return { eta_s: Math.max(0, Math.round(smoothEta)), progressPct }
    },
  }
}
