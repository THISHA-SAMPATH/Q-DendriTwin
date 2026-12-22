import { cva } from 'class-variance-authority'

/**
 * Button styling, kept in its own module so Button.tsx exports only a component
 * and React Fast Refresh keeps working.
 *
 * Built in the shadcn/ui idiom — cva + clsx + tailwind-merge, with the component
 * code owned by this repository rather than pulled from a component dependency.
 * That is shadcn's own model, and it keeps a single component library in play.
 */
export const buttonVariants = cva(
  [
    'inline-flex shrink-0 items-center justify-center gap-1.5',
    'rounded-[var(--radius-panel)] border font-medium whitespace-nowrap',
    'transition-colors duration-[var(--qdt-dur-fast)] ease-[var(--qdt-ease)]',
    'disabled:pointer-events-none disabled:opacity-45',
  ],
  {
    variants: {
      variant: {
        primary:
          'border-accent bg-accent text-ink-inverse hover:bg-accent-hover hover:border-accent-hover',
        secondary:
          'border-hairline-strong bg-surface-2 text-ink-1 hover:bg-surface-3',
        ghost:
          'border-transparent bg-transparent text-ink-2 hover:bg-surface-2 hover:text-ink-1',
        danger:
          'border-critical bg-transparent text-critical hover:bg-[var(--qdt-critical-wash)]',
      },
      size: {
        sm: 'h-7 px-2 text-[12px]',
        md: 'h-8 px-3 text-[13px]',
        lg: 'h-10 px-4 text-sm',
        icon: 'h-7 w-7 p-0',
      },
    },
    defaultVariants: { variant: 'secondary', size: 'md' },
  },
)
