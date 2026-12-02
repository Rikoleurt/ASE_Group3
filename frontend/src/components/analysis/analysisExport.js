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
    { text: VERDICTS[formula.verdict]?.label ?? 'Fraction formula', indent: 0 },
    ...(formula.steps ?? []).map((text) => ({ text, indent: 1 })),
  ])
}

/** Splits `text` into lines no wider than `maxWidth` pixels at the context's current font. */
function wrap(ctx, text, maxWidth) {
  const lines = []
  let line = ''
  for (const word of text.split(' ')) {
    const next = line ? `${line} ${word}` : word
    if (line && ctx.measureText(next).width > maxWidth) {
      lines.push(line)
      line = word
    } else {
      line = next
    }
  }
  return [...lines, line]
}

// Narrow tablets still get a canvas wide enough to read the legend and the equation.
export const MIN_WIDTH = 720

/**
 * Where everything goes in the PNG: the tablet on top, then a footer with the legend and
 * the equation, both wrapped to the canvas width. The footer is measured with `ctx`, so
 * the canvas is exactly as tall as what is drawn in it.
 */
export function layout(ctx, width, height, formulas) {
  const total = Math.max(width, MIN_WIDTH)
  const unit = Math.max(14, Math.round(total / 50))
  ctx.font = `${unit}px sans-serif`

  const legend = []
  let row = 0
  let x = unit
  for (const { color, label } of Object.values(ROLES)) {
    const size = unit * 1.4 + ctx.measureText(label).width
    if (x > unit && x + size > total - unit) {
      row += 1
      x = unit
    }
    legend.push({ color, label, x, row })
    x += size + unit * 1.2
  }

  const room = total - unit * 2
  const text = formulaLines(formulas).flatMap(({ text: line, indent }) =>
    wrap(ctx, line, room - indent * unit * 1.5).map((part, index) => ({
      text: part,
      x: unit * (1 + 1.5 * (indent + (index ? 1 : 0))),
    })),
  )
  const legendHeight = unit * 1.6 * (row + 1)
  const footer = Math.round(
    unit * 1.2 + legendHeight + unit * 0.6 + unit * 1.5 * text.length + unit,
  )
  return {
    unit,
    width: total,
    height: height + footer,
    left: (total - width) / 2,
    legend,
    text,
    legendHeight,
  }
}

/**
 * Draws the annotated tablet on `ctx`: the image, one box per visible sign in its role colour,
 * a dashed box per formula in its verdict colour, then the legend and the equation.
 * The canvas must be `layout(...)` sized.
 */
export function drawAnnotated(ctx, image, { width, height, signs, formulas }) {
  const plan = layout(ctx, width, height, formulas)
  const { unit, left } = plan
  const markers = new Set(formulas.flatMap((formula) => formula.marker_ids ?? []))

  ctx.fillStyle = '#ffffff'
  ctx.fillRect(0, 0, plan.width, plan.height)
  ctx.drawImage(image, left, 0, width, height)

  ctx.lineWidth = Math.max(2, unit / 5)
  ctx.setLineDash([unit / 2, unit / 3])
  for (const formula of formulas) {
    ctx.strokeStyle = resolveColor(formula.verdict ? VERDICTS[formula.verdict].color : GROUP_COLOR)
    const pad = unit / 4
    ctx.strokeRect(
      left + formula.box.x * width - pad,
      formula.box.y * height - pad,
      formula.box.w * width + 2 * pad,
      formula.box.h * height + 2 * pad,
    )
  }
  ctx.setLineDash([])
  for (const sign of signs) {
    ctx.strokeStyle = ROLES[roleKey(sign, markers)].color
    ctx.strokeRect(
      left + sign.box.x * width,
      sign.box.y * height,
      sign.box.w * width,
      sign.box.h * height,
    )
  }

  ctx.font = `${unit}px sans-serif`
  ctx.textBaseline = 'middle'
  for (const { color, label, x, row } of plan.legend) {
    const y = height + unit * 1.2 + unit * 0.8 + unit * 1.6 * row
    ctx.fillStyle = color
    ctx.fillRect(x, y - unit / 2, unit, unit)
    ctx.fillStyle = '#111111'
    ctx.fillText(label, x + unit * 1.4, y)
  }
  const textTop = height + unit * 1.2 + plan.legendHeight + unit * 0.6
  plan.text.forEach(({ text, x }, index) => {
    ctx.fillStyle = '#111111'
    ctx.fillText(text, x, textTop + unit * 1.5 * (index + 0.5))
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
