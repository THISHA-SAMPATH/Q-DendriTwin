/**
 * The rail has to answer "which run?", not just show an id.
 *
 * Four modules publish into one slot, last-write-wins. That is a reasonable
 * design for a rail whose job is "what produced what is on screen" — but only
 * if the rail says whose write won. It did not, so the id changed whenever
 * another panel recomputed and nothing on screen said which panel that was.
 *
 * `MODEL` was worse: it read `—` after every successful scan, because the
 * diagnostics route created its run row before touching the segmenter and
 * never came back to record the model. The one field a provenance rail exists
 * for was empty in the state where a reader would look at it. See ADR-0044.
 *
 * No jest-dom matchers: this project has no Vitest setup file, so these use
 * Testing Library queries (which throw when nothing matches) with plain Vitest
 * assertions.
 */

import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import type { RunMeta } from '@/types/provenance'

import { TopRail } from './TopRail'

const RUN: RunMeta = {
  runId: 'b181bf24-42c6-4179-84c7-e96169cae03a',
  gitSha: '588889b1f9a5b47f201051c1a3086100755ce67e',
  seed: 20261222,
  modelVersion: 'unet-v1-busi-deduplicated-train-split',
  createdAt: '2026-12-23T15:54:37.940470Z',
}

describe('TopRail', () => {
  it('names the module whose run it is showing', () => {
    render(<TopRail run={RUN} runSource="Diagnostics" backendReachable />)
    screen.getByText('Run · Diagnostics')
  })

  it('names a different module when that one published instead', () => {
    //: The reassignment itself is by design. Being silent about it was not.
    render(<TopRail run={RUN} runSource="Security" backendReachable />)
    screen.getByText('Run · Security')
    expect(screen.queryByText('Run · Diagnostics')).toBeNull()
  })

  it('falls back to a bare label when nothing has published', () => {
    render(<TopRail backendReachable={null} />)
    screen.getByText('Run')
    expect(screen.queryByText(/Run · /)).toBeNull()
  })

  it('shows the model a run recorded', () => {
    render(<TopRail run={RUN} runSource="Diagnostics" backendReachable />)
    screen.getByText('unet-v1-busi-deduplicated-train-split')
  })

  it('keeps the full model version reachable when it truncates', () => {
    // 37 characters needing 266px: truncated at 768px though not at 1280px,
    // so the whole value has to stay available the way the run id's does.
    const { container } = render(
      <TopRail run={RUN} runSource="Diagnostics" backendReachable />,
    )
    const titled = [...container.querySelectorAll('[title]')].map((el) =>
      el.getAttribute('title'),
    )
    expect(titled).toContain(RUN.modelVersion)
    expect(titled).toContain(RUN.runId)
  })

  it('shows a dash for the model only when nothing has run at all', () => {
    //: The dash used to mean two things — nothing has run, and a run that did
    //: not record its model — and the second was the common case. Every route
    //: that uses a model now records it, so the dash has one meaning again.
    render(<TopRail backendReachable={null} />)
    const dashes = screen.getAllByText('—')
    expect(dashes.length).toBe(4)
  })
})
