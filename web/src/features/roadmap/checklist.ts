import type { GraphNode } from '@/types/api'

export type CheckState = 'done' | 'confirm' | 'revise' | 'progress' | 'todo'

/** Done comes from the backend's mastery status only; learners cannot tick a skill by hand. */
export function checkState(n: GraphNode): CheckState {
  if (n.status === 'mastered') return 'done'
  if (n.status === 'needs_revision') return 'revise'
  if (n.evidence_count > 0 && n.proficiency >= n.target) return 'confirm'   // level reached, evidence still too thin
  if (n.evidence_count > 0 || n.learning_progress > 0) return 'progress'
  return 'todo'
}

export interface CheckItem { node: GraphNode; state: CheckState }
export interface CheckGroup { key: 'done' | 'active' | 'todo'; label: string; items: CheckItem[] }

/** Done first, then started skills, then the rest in learning order (foundations first). Empty groups are dropped. */
export function checklist(nodes: GraphNode[]): CheckGroup[] {
  const items = [...nodes].sort((a, b) => a.depth - b.depth || a.name.localeCompare(b.name)).map((node) => ({ node, state: checkState(node) }))
  const groups: CheckGroup[] = [
    { key: 'done', label: 'Done', items: items.filter((i) => i.state === 'done') },
    { key: 'active', label: 'In progress', items: items.filter((i) => i.state !== 'done' && i.state !== 'todo') },
    { key: 'todo', label: 'To do', items: items.filter((i) => i.state === 'todo') },
  ]
  return groups.filter((g) => g.items.length)
}
