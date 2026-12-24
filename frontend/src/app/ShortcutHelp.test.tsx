/**
 * The list must be generated from the registry, not restated beside it: a
 * sixth panel that does not appear here is a shortcut nobody can discover.
 */
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import { PANELS } from './panels'
import { ShortcutHelp } from './ShortcutHelp'

describe('ShortcutHelp', () => {
  it('renders nothing until it is asked for', () => {
    render(<ShortcutHelp open={false} onClose={() => {}} />)
    expect(screen.queryByRole('dialog')).toBeNull()
  })

  it('names every panel in the registry', () => {
    render(<ShortcutHelp open onClose={() => {}} />)
    for (const panel of PANELS) {
      expect(screen.getByText(panel.label)).toBeDefined()
    }
  })

  it('shows the key for every panel in the registry', () => {
    render(<ShortcutHelp open onClose={() => {}} />)
    const keys = screen
      .getAllByText(/^[1-9]$/)
      .map((node) => node.textContent)
    for (const panel of PANELS) {
      expect(keys).toContain(panel.key)
    }
  })

  it('says that keys are ignored while typing', () => {
    // The one thing a reader needs to trust about a global key listener.
    render(<ShortcutHelp open onClose={() => {}} />)
    expect(screen.getByText(/ignored while you are typing/i)).toBeDefined()
  })

  it('is a dialog, so assistive technology announces it as one', () => {
    render(<ShortcutHelp open onClose={() => {}} />)
    expect(screen.getByRole('dialog').getAttribute('aria-label')).toBe(
      'Keyboard shortcuts',
    )
  })

  it('closes on Escape', async () => {
    const onClose = vi.fn()
    render(<ShortcutHelp open onClose={onClose} />)
    await userEvent.keyboard('{Escape}')
    expect(onClose).toHaveBeenCalledOnce()
  })

  it('closes when the close button is used', async () => {
    const onClose = vi.fn()
    render(<ShortcutHelp open onClose={onClose} />)
    await userEvent.click(screen.getByRole('button', { name: /close/i }))
    expect(onClose).toHaveBeenCalled()
  })

  it('closes on a click outside it', async () => {
    const onClose = vi.fn()
    render(
      <div>
        <button type="button">elsewhere</button>
        <ShortcutHelp open onClose={onClose} />
      </div>,
    )
    await userEvent.click(screen.getByText('elsewhere'))
    expect(onClose).toHaveBeenCalled()
  })

  it('stays open on a click inside it', async () => {
    const onClose = vi.fn()
    render(<ShortcutHelp open onClose={onClose} />)
    await userEvent.click(screen.getByText('Jump to a panel'))
    expect(onClose).not.toHaveBeenCalled()
  })
})
