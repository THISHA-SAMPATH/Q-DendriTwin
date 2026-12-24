/**
 * The predicted lesion mask drawn over its source frame, and the control that
 * toggles it.
 *
 * Both the diagnostics view and the twin's source frame show the same mask
 * from the same run. They had grown separate copies of the tint -- an opacity,
 * a blend mode and a three-step filter chain -- which is how two views of one
 * mask end up disagreeing about what it looks like. One definition now.
 *
 * The control is named the same in both places for the same reason. "Show
 * predicted mask" says what it does and, more importantly, says the boundary
 * is the model's guess rather than a radiologist's tracing.
 */

import { cn } from '@/lib/utils'

export const MASK_TOGGLE_LABEL = 'Show predicted mask'

//: Green, half-transparent, screen-blended over a greyscale ultrasound. The
//: filter chain recolours a white mask bitmap rather than tinting it, so the
//: edge stays where the model put it.
const TINT = 'sepia(1) saturate(6) hue-rotate(120deg)'

export function MaskOverlay({ maskUrl, show }: { maskUrl: string | null; show: boolean }) {
  if (!maskUrl || !show) return null
  return (
    <img
      src={maskUrl}
      //: Decorative. The boundary it marks is described in the caption and
      //: quantified in the figures beside it, so announcing the bitmap would
      //: add nothing a screen-reader user does not already have.
      alt=""
      aria-hidden
      className="pointer-events-none absolute inset-0 block size-full opacity-45 mix-blend-screen"
      style={{ filter: TINT }}
    />
  )
}

export function MaskToggle({
  show,
  onChange,
  disabled,
  className,
}: {
  show: boolean
  onChange: (next: boolean) => void
  disabled: boolean
  className?: string
}) {
  return (
    <label
      className={cn(
        'flex cursor-pointer items-center gap-2 text-[11px] text-ink-2',
        className,
      )}
    >
      <input
        type="checkbox"
        checked={show}
        disabled={disabled}
        onChange={(event) => onChange(event.target.checked)}
        className="size-3 accent-accent"
      />
      {MASK_TOGGLE_LABEL}
    </label>
  )
}
