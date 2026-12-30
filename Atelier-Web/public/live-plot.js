/** Rendu du parcours en direct : gris prévu, noir épais tracé, croix X/Y machine. */
export function drawLivePath(g, trace, d, W = 1300, H = 1100) {
  const [x, y, r, b] = trace.box
  const pad = 56
  const k = Math.min((W - pad * 2) / Math.max(1, r - x), (H - pad * 2) / Math.max(1, b - y))
  const X = u => W / 2 + (u - (x + r) / 2) * k
  const Y = v => H / 2 + (v - (y + b) / 2) * k
  const lastCount = Math.max(0, Math.min(trace.paths.length, d.completed || 0))
  const end = d.position_pas

  g.clearRect(0, 0, W, H)
  g.lineJoin = 'round'
  g.lineCap = 'round'

  // Couche 1 : traits prévus restants
  g.beginPath()
  g.strokeStyle = '#c7cfc9'
  g.lineWidth = 2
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
  g.lineWidth = 4.6
  for (let i = 0; i < lastCount; i++) {
    const pts = trace.paths[i]
    if (!pts?.length) continue
    g.moveTo(X(pts[0][0]), Y(pts[0][1]))
    for (let j = 1; j < pts.length; j++) g.lineTo(X(pts[j][0]), Y(pts[j][1]))
  }
  g.stroke()

  // Couche 3 : trait en cours quand la pointe est posée
  const currentPath = trace.paths[lastCount]
  if (end?.[2] === 11 && currentPath?.length > 1) {
    const idx = currentPath.findIndex(([u, v], i) => i > 0 && u === end[0] && v === end[1])
    if (idx > 0) {
      g.beginPath()
      g.strokeStyle = '#000000'
      g.lineWidth = 5.2
      g.moveTo(X(currentPath[0][0]), Y(currentPath[0][1]))
      for (let j = 1; j <= idx; j++) g.lineTo(X(currentPath[j][0]), Y(currentPath[j][1]))
      g.stroke()
    }
  }

  // Couche 4 : croix X/Y live de la position machine
  const pos = end || (d.parked ? [0, 0, 10] : trace.paths[lastCount - 1]?.at(-1))
  const penDown = pos?.[2] === 11
  if (pos) {
    const px = Math.max(26, Math.min(W - 26, X(pos[0])))
    const py = Math.max(26, Math.min(H - 26, Y(pos[1])))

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

    const xLabel = 'X ' + (pos[0] / 20).toFixed(1) + ' mm'
    const yLabel = 'Y ' + (pos[1] / 20).toFixed(1) + ' mm'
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

  return { pos, penDown }
}
