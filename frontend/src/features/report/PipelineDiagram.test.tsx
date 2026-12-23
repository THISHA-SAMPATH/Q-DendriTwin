/**
 * The report's one true claim must not be made when it is false.
 *
 * Three of the blueprint's four arrows do not exist, and this component's job
 * is to say so. That makes the fourth arrow — dendritic AI to the twin — the
 * only claim the report actually asserts, and therefore the only one that can
 * discredit it.
 *
 * It was served as a constant. A scan in which the segmenter localised nothing
 * produced a report reading "Connected · the twin is reconstructed from the
 * mask this analysis produced", directly above a twin panel correctly
 * reporting that no mask existed. The one honest claim became, in that state,
 * the one false one. See ADR-0043.
 *
 * No jest-dom matchers: this project has no Vitest setup file, so these use
 * Testing Library queries (which throw when nothing matches) with plain Vitest
 * assertions.
 */

import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { PipelineDiagram } from './PipelineDiagram'
import type { PipelineLink } from './schemas'

const NOTE = 'One of those four arrows is real.'

const OTHERS: PipelineLink[] = [
  {
    source: 'dendritic_edge_ai',
    target: 'federated_qkd',
    status: 'not_connected',
    detail: 'No relationship. No gradient from this scan has ever been transmitted.',
  },
  {
    source: 'federated_qkd',
    target: 'molecular_screener',
    status: 'not_connected',
    detail: 'No relationship.',
  },
  {
    source: 'dendritic_edge_ai',
    target: 'molecular_screener',
    status: 'not_connected',
    detail: 'No relationship, and the gap is larger than an unimplemented wire.',
  },
]

function twin(status: PipelineLink['status'], detail: string): PipelineLink[] {
  return [{ source: 'dendritic_edge_ai', target: 'bio_digital_twin', status, detail }, ...OTHERS]
}

const BUILT = 'Real. The twin is reconstructed from the mask this analysis produced.'
const NO_MASK = 'Real, and there was nothing to carry. The segmenter localised no lesion.'

describe('PipelineDiagram', () => {
  it('says an arrow carried this scan only when it did', () => {
    render(<PipelineDiagram links={twin('connected', BUILT)} note={NOTE} />)
    screen.getByText('Carried this scan')
    expect(screen.queryByText('Real · unused here')).toBeNull()
  })

  it('does not claim a reconstruction when none was built', () => {
    render(<PipelineDiagram links={twin('available', NO_MASK)} note={NOTE} />)

    //: The whole defect in one assertion: this state must not be rendered with
    //: the caption that asserts data crossed the arrow.
    expect(screen.queryByText('Carried this scan')).toBeNull()
    screen.getByText('Real · unused here')
  })

  it('separates what the platform implements from what this session did', () => {
    // An arrow that exists but carried nothing is still an implemented arrow.
    // Counting only `connected` would report "0 of 4 implemented" on a
    // no-lesion scan and understate the platform exactly as badly as the old
    // behaviour overstated it.
    render(<PipelineDiagram links={twin('available', NO_MASK)} note={NOTE} />)
    screen.getByText(/1 of 4 links/)
    screen.getByText(/none carried data in this session/)
  })

  it('reports both counts as one when the arrow did carry data', () => {
    render(<PipelineDiagram links={twin('connected', BUILT)} note={NOTE} />)
    screen.getByText(/1 of 4 links/)
    expect(screen.queryByText(/carried data in this session/)).toBeNull()
  })

  it('never leaves a state to colour alone', () => {
    //: Each status gets its own line treatment as well as its own caption, so
    //: the distinction survives greyscale, colour blindness and a printout.
    const lineOf = (status: PipelineLink['status']) => {
      const { container, unmount } = render(
        <PipelineDiagram links={twin(status, BUILT)} note={NOTE} />,
      )
      const line = container.querySelector('li span[aria-hidden]')
      const className = line?.className ?? ''
      unmount()
      return className
    }

    const connected = lineOf('connected')
    const available = lineOf('available')
    const severed = lineOf('not_connected')

    expect(new Set([connected, available, severed]).size).toBe(3)
    expect(available).toContain('dotted')
    expect(severed).toContain('dashed')
  })

  it('states a reason for every arrow, whatever its state', () => {
    render(<PipelineDiagram links={twin('available', NO_MASK)} note={NOTE} />)
    for (const link of twin('available', NO_MASK)) {
      screen.getByText(link.detail)
    }
  })
})
