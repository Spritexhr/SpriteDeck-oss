export interface DragTrailPoint {
  x: number
  t: number
}

export function clampDragOffset(px: number, maxPx: number): number {
  const safeMax = Math.max(0, Number.isFinite(maxPx) ? maxPx : 0)
  if (!Number.isFinite(px)) return 0
  return Math.max(0, Math.min(px, safeMax))
}

export function computeMaxDragPx(
  containerWidth: number,
  naturalWidth: number,
  pieceWidth: number,
  handleWidth: number = 0,
): number {
  if (!containerWidth || !naturalWidth || naturalWidth <= 0) return 0
  const maxByPiece = Math.max(0, (naturalWidth - pieceWidth) * (containerWidth / naturalWidth))
  if (handleWidth > 0) {
    return Math.min(maxByPiece, Math.max(0, containerWidth - handleWidth))
  }
  return maxByPiece
}

export function toNaturalOffsetX(
  dragPx: number,
  containerWidth: number,
  naturalWidth: number,
): number {
  if (!containerWidth || containerWidth <= 0 || !naturalWidth || naturalWidth <= 0) return 0
  return Math.round((dragPx * naturalWidth) / containerWidth)
}

export function compactDragTrail(points: DragTrailPoint[], maxPoints: number = 60): DragTrailPoint[] {
  if (points.length <= maxPoints) return points
  if (maxPoints <= 2) return [points[0], points[points.length - 1]]
  const result: DragTrailPoint[] = []
  const step = (points.length - 1) / (maxPoints - 1)
  for (let i = 0; i < maxPoints; i++) {
    result.push(points[Math.round(i * step)])
  }
  return result
}
