export function formatPercent(value: number) {
  return `${Math.round((Number(value) || 0) * 1000) / 10}%`;
}
