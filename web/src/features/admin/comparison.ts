import type { Comparison, RankRow, Ranking } from '@/services/admin'

export function formatValue(r: RankRow, ranking: Pick<Ranking, 'scope' | 'tab'>): string {
  if (r.value == null) return 'Not enough data'
  if (ranking.tab === 'engagement') return `${r.value} active day${r.value === 1 ? '' : 's'}`
  const percent = ranking.scope === 'role'
  const text = percent ? `${Math.round(r.value * 100)}${ranking.tab === 'improvement' ? ' points' : '%'}` : r.value.toFixed(ranking.tab === 'improvement' ? 2 : 1)
  return ranking.tab === 'improvement' && r.value > 0 ? `+${text}` : text
}
export function comparisonOption(c: Comparison) {
  return {
    tooltip: { trigger: 'axis' }, legend: { type: 'scroll', top: 0 },
    xAxis: { type: 'value', min: 0, max: 5, name: 'Proficiency' },
    yAxis: { type: 'category', inverse: true, data: c.skills.map((s) => s.skill) },
    series: c.learners.map((l) => ({ name: l.name, type: 'bar', data: c.skills.map((s) => { const cell = s.cells[l.user_id]; return cell ? +cell.proficiency.toFixed(2) : null }) })),
  }
}
