/**
 * The one component whose output is a scientific claim.
 *
 * No jest-dom matchers here: this project has no Vitest setup file, so these
 * use Testing Library queries (which throw when nothing matches) with plain
 * Vitest assertions.
 */

import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { DetectorComparison } from './DetectorComparison'
import { qkdSessionEnvelope } from './schemas'
import sessionPns from './__fixtures__/session-pns.json'

const pns = qkdSessionEnvelope.parse(sessionPns).data

describe('DetectorComparison under a photon-number-splitting attack', () => {
  it('shows the QBER rule as silent and the decoy bound as fired', () => {
    render(<DetectorComparison session={pns} />)

    expect(screen.getByTestId('detector-qber').textContent).toContain('Silent')
    expect(screen.getByTestId('detector-decoy').textContent).toContain('Fired')
  })

  it('states plainly that a QBER-only rule would have accepted the session', () => {
    render(<DetectorComparison session={pns} />)
    const callout = screen.getByRole('status')
    expect(callout.textContent).toContain('would have accepted this session')
    expect(callout.textContent).toContain('photon-number-splitting signature')
  })

  it('renders both detector verdicts as words, never as colour alone', () => {
    render(<DetectorComparison session={pns} />)
    // If either label disappeared, a colour-blind or greyscale reader would
    // have nothing left to distinguish the two states.
    expect(screen.getByText('Silent')).toBeDefined()
    expect(screen.getByText('Fired')).toBeDefined()
  })
})

describe('DetectorComparison on an honest channel', () => {
  const honest = { ...pns, aborted: false, missedByQberRule: false, pnsFlagged: false }

  it('shows no missed-detection callout', () => {
    render(<DetectorComparison session={honest} />)
    expect(screen.queryByRole('status')).toBeNull()
  })
})
