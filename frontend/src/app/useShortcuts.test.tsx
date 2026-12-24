/**
 * A global key listener is a hazard unless it knows when to stay out of the
 * way. These tests are mostly about when it must do nothing.
 */
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { PANELS } from './panels'
import { useShortcuts } from './useShortcuts'

function Harness({ onHelp = () => {} }: { onHelp?: () => void }) {
  useShortcuts(onHelp)
  return (
    <div>
      <input aria-label="threshold" />
      <textarea aria-label="notes" />
      <select aria-label="attack">
        <option>none</option>
      </select>
      <div contentEditable aria-label="scratch" suppressContentEditableWarning />
      <div role="dialog" aria-label="a dialog">
        <button type="button">inside</button>
      </div>
      {PANELS.map((panel) => (
        <div key={panel.id} id={panel.id} tabIndex={-1}>
          {panel.label}
        </div>
      ))}
    </div>
  )
}

describe('useShortcuts', () => {
  beforeEach(() => {
    // jsdom implements neither.
    Element.prototype.scrollIntoView = vi.fn()
    if (!window.matchMedia) {
      window.matchMedia = vi.fn().mockReturnValue({ matches: false }) as never
    }
  })

  it('scrolls to the panel whose key was pressed', async () => {
    render(<Harness />)
    await userEvent.keyboard('3')
    expect(Element.prototype.scrollIntoView).toHaveBeenCalled()
  })

  it('moves focus as well as scrolling, so the Tab order follows', async () => {
    render(<Harness />)
    await userEvent.keyboard('1')
    // Native assertions throughout: this project has no jest-dom setup
    // file, so `toHaveFocus` and `toHaveValue` are not registered.
    expect(document.activeElement).toBe(document.getElementById('panel-diagnostics'))
  })

  it('opens the shortcut list on ?', async () => {
    const onHelp = vi.fn()
    render(<Harness onHelp={onHelp} />)
    await userEvent.keyboard('?')
    expect(onHelp).toHaveBeenCalledOnce()
  })

  it('does nothing for a key no panel claims', async () => {
    render(<Harness />)
    await userEvent.keyboard('9')
    expect(Element.prototype.scrollIntoView).not.toHaveBeenCalled()
  })

  describe('stays out of the way', () => {
    it('ignores a digit typed into a text field', async () => {
      render(<Harness />)
      await userEvent.click(screen.getByLabelText('threshold'))
      await userEvent.keyboard('3')
      expect(Element.prototype.scrollIntoView).not.toHaveBeenCalled()
      expect((screen.getByLabelText('threshold') as HTMLInputElement).value).toBe('3')
    })

    it('ignores a digit typed into a textarea', async () => {
      render(<Harness />)
      await userEvent.click(screen.getByLabelText('notes'))
      await userEvent.keyboard('2')
      expect(Element.prototype.scrollIntoView).not.toHaveBeenCalled()
    })

    it('ignores a digit pressed on a select', async () => {
      render(<Harness />)
      screen.getByLabelText('attack').focus()
      await userEvent.keyboard('2')
      expect(Element.prototype.scrollIntoView).not.toHaveBeenCalled()
    })

    it('ignores a digit inside a contenteditable region', async () => {
      render(<Harness />)
      screen.getByLabelText('scratch').focus()
      await userEvent.keyboard('4')
      expect(Element.prototype.scrollIntoView).not.toHaveBeenCalled()
    })

    it('ignores keys pressed inside an open dialog', async () => {
      render(<Harness />)
      screen.getByText('inside').focus()
      await userEvent.keyboard('2')
      expect(Element.prototype.scrollIntoView).not.toHaveBeenCalled()
    })

    it('leaves Ctrl+digit to the browser', async () => {
      render(<Harness />)
      await userEvent.keyboard('{Control>}1{/Control}')
      expect(Element.prototype.scrollIntoView).not.toHaveBeenCalled()
    })

    it('leaves Alt+digit to the operating system', async () => {
      render(<Harness />)
      await userEvent.keyboard('{Alt>}1{/Alt}')
      expect(Element.prototype.scrollIntoView).not.toHaveBeenCalled()
    })

    it('does not open the help list on Ctrl+?', async () => {
      const onHelp = vi.fn()
      render(<Harness onHelp={onHelp} />)
      await userEvent.keyboard('{Control>}?{/Control}')
      expect(onHelp).not.toHaveBeenCalled()
    })
  })

  it('jumps without animation when reduced motion is requested', async () => {
    window.matchMedia = vi.fn().mockReturnValue({ matches: true }) as never
    render(<Harness />)
    await userEvent.keyboard('2')
    expect(Element.prototype.scrollIntoView).toHaveBeenCalledWith(
      expect.objectContaining({ behavior: 'auto' }),
    )
  })

  it('animates the jump when reduced motion is not requested', async () => {
    window.matchMedia = vi.fn().mockReturnValue({ matches: false }) as never
    render(<Harness />)
    await userEvent.keyboard('2')
    expect(Element.prototype.scrollIntoView).toHaveBeenCalledWith(
      expect.objectContaining({ behavior: 'smooth' }),
    )
  })

  it('stops listening once unmounted', async () => {
    const { unmount } = render(<Harness />)
    unmount()
    await userEvent.keyboard('1')
    expect(Element.prototype.scrollIntoView).not.toHaveBeenCalled()
  })
})
