// Filtering and exporting an /analysis result: the confidence threshold, the JSON file
// and the annotated PNG (tablet, boxes, legend and the fraction check). No dependencies:
// the PNG is drawn on a plain canvas.
import { GROUP_COLOR, ROLES, VERDICTS, roleKey } from './colors.js'

/** The signs the reader is at least `threshold` percent confident about. */
export function visibleSigns(signs, threshold) {
  return signs.filter((sign) => sign.confidence >= threshold)
}

/**
 * The result as a JSON-ready object: the signs above the threshold, without their
 * pixel crops. Lines and formulas are computed from every detected sign, so they are
 * kept whole; `confidence_threshold` records what was filtered.
 */
export function exportJson(analysis, threshold) {
  return {
    ...analysis,
    confidence_threshold: threshold,
    signs: visibleSigns(analysis.signs, threshold).map(({ crop: _crop, ...sign }) => sign),
  }
}

/** `tablet.png` -> `tablet-analysis.json`. */
export function exportName(filename, extension) {
  const stem = (filename || 'tablet').replace(/\.[^./\\]+$/, '') || 'tablet'
  return `${stem}-analysis.${extension}`
}

/** Canvas colours cannot be CSS variables, so `var(--x)` is read from the page. */
function resolveColor(color) {
  const variable = /^var\((--[\w-]+)\)$/.exec(color)
  if (!variable) return color
  return (
    getComputedStyle(document.documentElement).getPropertyValue(variable[1]).trim() || GROUP_COLOR
  )
}

function formulaLines(formulas) {
  return formulas.flatMap((formula) => [
    VERDICTS[formula.verdict]?.label ?? 'Fraction formula',
    ...(formula.steps ?? []).map((step) => `  ${step}`),
  ])
}

/** Sizes for the PNG: the tablet on top, a footer with the legend and the equation below. */
export function layout(width, height, formulas) {
  const unit = Math.max(14, Math.round(width / 50))
  const footer = Math.round(unit * (2.6 + 1.5 * formulaLines(formulas).length))
  return { unit, footer, width, height: height + footer }
}

/**
 * Draws the annotated tablet on `ctx`, whose canvas must be `layout(...)` sized:
 * the image, one box per visible sign in its role colour, a dashed box per formula in
 * its verdict colour, then the legend and the equation.
 */
export function drawAnnotated(ctx, image, { width, height, signs, formulas }) {
  const { unit, height: total } = layout(width, height, formulas)
  const markers = new Set(formulas.flatMap((formula) => formula.marker_ids ?? []))

  ctx.fillStyle = '#ffffff'
  ctx.fillRect(0, 0, width, total)
  ctx.drawImage(image, 0, 0, width, height)

  ctx.lineWidth = Math.max(2, unit / 5)
  ctx.setLineDash([unit / 2, unit / 3])
  for (const formula of formulas) {
    ctx.strokeStyle = resolveColor(formula.verdict ? VERDICTS[formula.verdict].color : GROUP_COLOR)
    const pad = unit / 4
    ctx.strokeRect(
      formula.box.x * width - pad,
      formula.box.y * height - pad,
      formula.box.w * width + 2 * pad,
      formula.box.h * height + 2 * pad,
    )
  }
  ctx.setLineDash([])
  for (const sign of signs) {
    ctx.strokeStyle = ROLES[roleKey(sign, markers)].color
    ctx.strokeRect(sign.box.x * width, sign.box.y * height, sign.box.w * width, sign.box.h * height)
  }

  ctx.font = `${unit}px sans-serif`
  ctx.textBaseline = 'middle'
  let x = unit
  const legendY = height + unit * 1.3
  for (const { color, label } of Object.values(ROLES)) {
    ctx.fillStyle = color
    ctx.fillRect(x, legendY - unit / 2, unit, unit)
    ctx.fillStyle = '#111111'
    ctx.fillText(label, x + unit * 1.4, legendY)
    x += unit * 1.4 + ctx.measureText(label).width + unit * 1.2
  }
  formulaLines(formulas).forEach((line, index) => {
    ctx.fillStyle = '#111111'
    ctx.fillText(line, unit, height + unit * (3 + 1.5 * index))
  })
}

/** Saves `blob` as `filename` through a temporary link. */
export function download(blob, filename) {
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  link.click()
  URL.revokeObjectURL(url)
}
