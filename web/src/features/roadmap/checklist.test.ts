import { describe, expect, it } from 'vitest'
import { checklist, checkState } from './checklist'
import type { GraphNode } from '@/types/api'

const n = (name: string, over: Partial<GraphNode> = {}) => ({ skill_id: name, name, status: 'ready', target: 3, proficiency: 0, evidence_count: 0, learning_progress: 0, depth: 0, ...over }) as GraphNode

describe('skill checklist', () => {
  it('ticks a skill only when the backend says it is mastered', () => {
    expect(checkState(n('a', { status: 'mastered', proficiency: 4, evidence_count: 2 }))).toBe('done')
    expect(checkState(n('b', { status: 'in_progress', proficiency: 4, evidence_count: 1 }))).toBe('confirm')
  })
  it('separates started, outdated and untouched skills', () => {
    expect(checkState(n('a', { status: 'in_progress', proficiency: 1, evidence_count: 1 }))).toBe('progress')
    expect(checkState(n('b', { learning_progress: 0.5 }))).toBe('progress')
    expect(checkState(n('c', { status: 'needs_revision', proficiency: 4, evidence_count: 3 }))).toBe('revise')
    expect(checkState(n('d', { status: 'not_started' }))).toBe('todo')
  })
  it('groups done first and orders by depth, dropping empty groups', () => {
    const g = checklist([n('z', { depth: 1 }), n('y'), n('x', { status: 'mastered' })])
    expect(g.map((x) => [x.key, x.items.map((i) => i.node.name)])).toEqual([['done', ['x']], ['todo', ['y', 'z']]])
  })
})
