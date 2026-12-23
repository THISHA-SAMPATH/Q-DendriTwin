import { Play } from 'lucide-react'
import { useId } from 'react'

import { Button } from '@/components/ui/Button'

import { ATTACKS, type AttackId } from './schemas'

/**
 * Choosing what to simulate.
 *
 * The pulse count is offered as three named presets rather than a free number
 * field. The reason is measured: near the 175–190 km cutoff the decoy gain is
 * about 2e-6, so a session needs roughly 1.7e8 pulses before the decoy estimate
 * has even fifty detections to work with. A user who types 1e6 and runs a long
 * link gets `insufficient_detections` and learns nothing about the physics. The
 * presets each state what they are for.
 */

const PULSE_PRESETS = [
  { value: 2_000_000, label: '2M', hint: 'Fast. Adequate out to about 100 km.' },
  { value: 20_000_000, label: '20M', hint: 'Stable bounds to about 150 km.' },
  {
    value: 500_000_000,
    label: '500M',
    hint: 'Needed near the cutoff, where few decoy pulses are detected at all.',
  },
] as const

const DISTANCE_PRESETS = [10, 50, 100, 150, 200] as const

export interface SessionControlProps {
  distanceKm: number
  pulses: number
  attack: AttackId
  pending: boolean
  onDistanceChange: (value: number) => void
  onPulsesChange: (value: number) => void
  onAttackChange: (value: AttackId) => void
  onRun: () => void
}

export function SessionControl({
  distanceKm,
  pulses,
  attack,
  pending,
  onDistanceChange,
  onPulsesChange,
  onAttackChange,
  onRun,
}: SessionControlProps) {
  const attackId = useId()
  const distanceId = useId()
  const pulsesId = useId()

  const selectedAttack = ATTACKS.find((item) => item.id === attack) ?? ATTACKS[0]
  const selectedPulses =
    PULSE_PRESETS.find((item) => item.value === pulses) ?? PULSE_PRESETS[0]

  // These three were the only interactive controls in the application with no
  // hover state: the pointer gave no sign they could be operated, so they read
  // as static readouts of a fixed configuration rather than as the parameters
  // of the session you are about to run.
  const selectClasses =
    'h-7 w-full rounded-sm border border-hairline-strong bg-surface-2 px-1.5 ' +
    'text-[12px] text-ink-1 transition-colors ' +
    'hover:border-accent-muted hover:bg-surface-3 ' +
    'focus-visible:outline-2 focus-visible:outline-offset-1 ' +
    'focus-visible:outline-accent'

  return (
    <div className="flex flex-col gap-2">
      <div className="grid grid-cols-2 gap-2 sm:grid-cols-[1.4fr_1fr_1fr_auto]">
        <div className="flex flex-col gap-1">
          <label htmlFor={attackId} className="qdt-label text-[10px]">
            Eavesdropper
          </label>
          <select
            id={attackId}
            className={selectClasses}
            value={attack ?? ''}
            onChange={(event) =>
              onAttackChange((event.target.value || null) as AttackId)
            }
          >
            {ATTACKS.map((item) => (
              <option key={item.label} value={item.id ?? ''}>
                {item.label}
              </option>
            ))}
          </select>
        </div>

        <div className="flex flex-col gap-1">
          <label htmlFor={distanceId} className="qdt-label text-[10px]">
            Distance
          </label>
          <select
            id={distanceId}
            className={selectClasses}
            value={distanceKm}
            onChange={(event) => onDistanceChange(Number(event.target.value))}
          >
            {DISTANCE_PRESETS.map((value) => (
              <option key={value} value={value}>
                {value} km
              </option>
            ))}
          </select>
        </div>

        <div className="flex flex-col gap-1">
          <label htmlFor={pulsesId} className="qdt-label text-[10px]">
            Pulses
          </label>
          <select
            id={pulsesId}
            className={selectClasses}
            value={pulses}
            onChange={(event) => onPulsesChange(Number(event.target.value))}
          >
            {PULSE_PRESETS.map((item) => (
              <option key={item.value} value={item.value}>
                {item.label}
              </option>
            ))}
          </select>
        </div>

        <div className="col-span-2 flex flex-col gap-1 sm:col-span-1">
          {/* A spacer that keeps the button's top edge level with the selects,
              which sit below their labels. Removed entirely below `sm`, where
              the button is on its own row and needs no alignment -- leaving it
              `invisible` there would show a stray "Run" that is also
              aria-hidden, i.e. visible to exactly the people it is not for. */}
          <span
            className="qdt-label hidden text-[10px] sm:block sm:invisible"
            aria-hidden="true"
          >
            Run
          </span>
          <Button variant="primary" size="sm" onClick={onRun} disabled={pending}>
            <Play className="h-3 w-3" aria-hidden="true" />
            {pending ? 'Running' : 'Run session'}
          </Button>
        </div>
      </div>

      <p className="text-[11px] leading-relaxed text-ink-3">
        <span className="text-ink-2">{selectedAttack.description}</span>{' '}
        {selectedPulses.hint}
      </p>
    </div>
  )
}
