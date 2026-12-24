/**
 * The ranking as a claim a reader can check.
 *
 * No jest-dom matchers: this project has no Vitest setup file, so these use
 * Testing Library queries (which throw when nothing matches) with plain Vitest
 * assertions.
 */

import { render, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import rankingQuantum from './__fixtures__/ranking-quantum.json'
import rankingTanimoto from './__fixtures__/ranking-tanimoto.json'
import { RankingTable } from './RankingTable'
import { screeningEnvelope } from './schemas'

const quantum = screeningEnvelope.parse(rankingQuantum).data
const tanimoto = screeningEnvelope.parse(rankingTanimoto).data

describe('RankingTable', () => {
  it('never shows a hit count without the base rate beside it', () => {
    // 22 of 25 reads as near-perfect until you learn half the candidates are
    // active. The multiple is what makes the number interpretable, so the two
    // must not be separable.
    render(<RankingTable selected={null} onSelect={() => {}} screening={quantum} />)
    const summary = screen.getByTestId('ranking-summary').textContent ?? ''
    expect(summary).toMatch(/×/)
    expect(summary).toMatch(/at random would have returned/)
  })

  it('counts the hits it actually displays, not a figure of its own', () => {
    render(<RankingTable selected={null} onSelect={() => {}} screening={quantum} />)
    const hits = quantum.compounds.filter((c) => c.knownLabel === 1).length
    const summary = screen.getByTestId('ranking-summary').textContent ?? ''
    expect(summary).toContain(`${hits}/${quantum.compounds.length}`)
  })

  it('gives every row a measured label, so the ranking can be scored', () => {
    render(<RankingTable selected={null} onSelect={() => {}} screening={quantum} />)
    const rows = within(screen.getByRole('table')).getAllByRole('row').slice(1)
    expect(rows.length).toBe(quantum.compounds.length)
    for (const row of rows) {
      expect(row.textContent).toMatch(/active|inactive|unknown/)
    }
  })

  it('labels a hit with a word, never colour alone', () => {
    render(<RankingTable selected={null} onSelect={() => {}} screening={quantum} />)
    expect(screen.getAllByText('active').length).toBeGreaterThan(0)
  })

  it('renders a different backend without borrowing the first one figures', () => {
    const { unmount } = render(<RankingTable selected={null} onSelect={() => {}} screening={quantum} />)
    const quantumHits = quantum.compounds.filter((c) => c.knownLabel === 1).length
    unmount()

    render(<RankingTable selected={null} onSelect={() => {}} screening={tanimoto} />)
    const tanimotoHits = tanimoto.compounds.filter((c) => c.knownLabel === 1).length
    const summary = screen.getByTestId('ranking-summary').textContent ?? ''
    expect(summary).toContain(`${tanimotoHits}/`)
    if (tanimotoHits !== quantumHits) {
      expect(summary).not.toContain(`${quantumHits}/`)
    }
  })

  it('states what random selection would have returned', () => {
    // 22 of 25 only means something next to the ~12 a coin would have found.
    render(<RankingTable selected={null} onSelect={() => {}} screening={quantum} />)
    const summary = screen.getByTestId('ranking-summary').textContent ?? ''
    const hits = quantum.compounds.filter((c) => c.knownLabel === 1).length
    const enrichment = quantum.enrichmentAtK!.value!
    expect(summary).toContain(String(Math.round(hits / enrichment)))
  })

  it('announces the compound id it displays, not the SMILES behind it', () => {
    // The id is now a button that opens the structure, so the name to guard is
    // the button's. `title` alone would make the accessible name ninety
    // characters of SMILES while the screen reads "BACE_45" (WCAG 2.5.3); text
    // content wins over `title` in the accessible-name calculation, so the
    // button announces what it shows.
    render(<RankingTable selected={null} onSelect={() => {}} screening={quantum} />)
    const first = quantum.compounds[0]!
    const button = screen.getByRole('button', { name: first.sourceId })
    expect(button.textContent).toBe(first.sourceId)
    expect(button.textContent).not.toBe(first.smiles)
  })

  it('still offers the full SMILES as the row tooltip', () => {
    //: Mouse users had the structure string on hover before the id became a
    //: control, and losing it would be a quiet regression.
    render(<RankingTable selected={null} onSelect={() => {}} screening={quantum} />)
    const first = quantum.compounds[0]!
    const cell = screen
      .getByRole('button', { name: first.sourceId })
      .closest('td')
    expect(cell?.getAttribute('title')).toBe(first.smiles)
  })

  it('opens a structure when a compound id is activated', () => {
    const opened: string[] = []
    render(
      <RankingTable selected={null} onSelect={(cid) => opened.push(cid)} screening={quantum} />,
    )
    const first = quantum.compounds[0]!
    screen.getByRole('button', { name: first.sourceId }).click()
    expect(opened).toEqual([first.sourceId])
  })

  it('marks the open compound as pressed, so the row and the viewer agree', () => {
    const first = quantum.compounds[0]!
    render(
      <RankingTable selected={first.sourceId} onSelect={() => {}} screening={quantum} />,
    )
    expect(
      screen.getByRole('button', { name: first.sourceId }).getAttribute('aria-pressed'),
    ).toBe('true')
  })

  it('names the target and backend in the table caption', () => {
    render(<RankingTable selected={null} onSelect={() => {}} screening={quantum} />)
    const caption = screen.getByRole('table').querySelector('caption')
    expect(caption?.textContent).toContain(quantum.target)
    expect(caption?.textContent).toContain(quantum.backend)
  })
})
