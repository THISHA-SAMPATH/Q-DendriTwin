/**
 * The panels a reader can jump to, and the key that jumps there.
 *
 * Five panels sit on one scrolling page, which is right for an instrument --
 * a reviewer compares the verdict against the twin against the session -- and
 * wrong for reaching the fourth one, which is two screens down. The digits
 * are the lift, nothing more: there is no router to drive and no state to
 * change, so a shortcut here scrolls and moves focus.
 *
 * Order matches reading order on a narrow screen, not the wide grid, because
 * that is the order someone pressing 1 through 5 in sequence will experience.
 */
export interface PanelTarget {
  /** The DOM id on the panel's wrapper. */
  readonly id: string
  /** How the panel is named in the interface, for the shortcut list. */
  readonly label: string
  /** The key that jumps to it. */
  readonly key: string
}

export const PANELS: readonly PanelTarget[] = [
  { id: 'panel-diagnostics', label: 'Diagnostics', key: '1' },
  { id: 'panel-security', label: 'Security', key: '2' },
  { id: 'panel-twin', label: 'Bio-digital twin', key: '3' },
  { id: 'panel-pharmacology', label: 'Molecular screener', key: '4' },
  { id: 'panel-report', label: 'Session report', key: '5' },
] as const

/** The key that opens the shortcut list. */
export const HELP_KEY = '?'
