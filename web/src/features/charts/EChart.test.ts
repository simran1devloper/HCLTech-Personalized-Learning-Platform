import { describe, expect, it, vi } from 'vitest'
import EChart from './EChart.vue'
import { mountApp, flushPromises } from '@/test-utils'

vi.mock('./echarts', () => ({ init: () => { throw new Error('chunk missing') } }))

describe('chart wrapper', () => {
  it('says so and offers a reload instead of staying blank when the chart cannot load', async () => {
    const { wrapper } = await mountApp(EChart, { props: { option: {}, label: 'Skill chart', summary: 's' }, global: { stubs: { EChart: false } } })
    await vi.waitFor(() => expect(wrapper.text()).toContain('The chart could not be loaded.')); await flushPromises()
    expect(wrapper.find('button').text()).toBe('Reload page')
  })
})
