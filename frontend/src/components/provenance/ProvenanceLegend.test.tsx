/**
 * The legend's one job is to not become a second source of truth.
 *
 * A legend that restates the badge's classes starts lying the first time the
 * badge changes, and nothing fails when it does. These tests pin the two
 * properties that keep it honest: it covers every label the type declares,
 * and it renders the real badge rather than a copy.
 */

import { render, screen, fireEvent } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { PROVENANCE, PROVENANCE_META } from '@/types/provenance'

import { ProvenanceLegend } from './ProvenanceLegend'

function open() {
  render(<ProvenanceLegend />)
  fireEvent.click(screen.getByRole('button', { name: /provenance key/i }))
}

describe('ProvenanceLegend', () => {
  it('is closed until asked for, so it costs no rail space', () => {
    render(<ProvenanceLegend />)
    expect(screen.queryByRole('dialog')).toBeNull()
  })

  it('documents every label the type declares', () => {
    //: Not a fixed list of five. A sixth label added to PROVENANCE without a
    //: line here would leave a badge on screen that the key does not explain.
    open()
    for (const provenance of PROVENANCE) {
      screen.getByText(PROVENANCE_META[provenance].label)
    }
  })

  it('explains that an unbadged value is the measured baseline', () => {
    // `measured` has no badge, so its absence is the signal. Four present
    // badges cannot teach a reader what a missing one means.
    open()
    screen.getByText('no badge')
    screen.getByText(/A value with no badge is measured/i)
  })

  it('renders the real badge, not a restatement of its styles', () => {
    open()
    const dialog = screen.getByRole('dialog')
    //: The hatch texture is the synthetic badge's distinguishing treatment and
    //: comes from ProvenanceBadge. Finding it here proves the component was
    //: used rather than its appearance re-described.
    expect(dialog.querySelector('.qdt-hatch')).not.toBeNull()
    expect(dialog.querySelector('.border-dotted')).not.toBeNull()
  })

  it('closes on Escape', () => {
    open()
    fireEvent.keyDown(document, { key: 'Escape' })
    expect(screen.queryByRole('dialog')).toBeNull()
  })
})
