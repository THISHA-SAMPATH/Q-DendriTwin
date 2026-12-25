/**
 * The recorded federated run, replayed round by round.
 *
 * This is not decoration added to make the panel move. The run has fifteen
 * rounds and the panel previously showed one number from the last of them,
 * which hides the thing the experiment was built to measure: what the security
 * gate costs as it accumulates. Replaying the rounds shows the global metric
 * climbing in both conditions, and -- in the attacked one -- hospital-B being
 * refused every single round, with the payload dropping by exactly its share.
 *
 * Nothing here is live. It is a recording being replayed, and the panel says so.
 *
 * Motion is CSS, not JavaScript. The travelling update is a transform
 * animation the compositor runs for free; driving it from a frame loop would
 * add per-frame work for something the browser already does, and would need
 * its own `prefers-reduced-motion` handling instead of inheriting the one the
 * stylesheet already has. React state changes once per round, not per frame.
 */

import { Pause, Play, SkipBack } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'

import { QuantityValue } from '@/components/provenance/QuantityValue'
import { Button } from '@/components/ui/Button'
import { useReducedMotion } from '@/lib/useReducedMotion'

import { bytesThrough, clientLabels, clientsInRound, metricPosition } from './replay'
import type { Progression } from './schemas'

/** Long enough to read a round before it changes, short enough to watch. */
const ROUND_MS = 1100

export function FederatedReplay({ progression }: { progression: Progression }) {
  const rounds = progression.rounds
  const [index, setIndex] = useState(0)
  const [playing, setPlaying] = useState(false)
  const reducedMotion = useReducedMotion()
  const timer = useRef<ReturnType<typeof setInterval> | null>(null)

  const condition = progression.eve

  useEffect(() => {
    if (!playing) return
    timer.current = setInterval(() => {
      setIndex((current) => {
        if (current + 1 >= rounds.length) {
          setPlaying(false)
          return current
        }
        return current + 1
      })
    }, ROUND_MS)
    return () => {
      if (timer.current) clearInterval(timer.current)
    }
  }, [playing, rounds.length])

  const round = rounds[index]
  if (!round) return null

  const labels = clientLabels(progression)
  const { clients, unattributed } = clientsInRound(labels, round)
  const height = metricPosition(rounds, index)
  const atEnd = index + 1 >= rounds.length

  return (
    <section className="flex flex-col gap-2" aria-label="Federated run replay">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-1.5">
          <Button
            size="sm"
            variant={playing ? 'secondary' : 'ghost'}
            aria-pressed={playing}
            onClick={() => {
              if (atEnd && !playing) setIndex(0)
              setPlaying((on) => !on)
            }}
            title={playing ? 'Pause the replay' : 'Replay the recorded rounds'}
          >
            {playing ? <Pause aria-hidden size={13} /> : <Play aria-hidden size={13} />}
            {playing ? 'Pause' : 'Replay'}
          </Button>
          <Button
            size="sm"
            variant="ghost"
            onClick={() => {
              setPlaying(false)
              setIndex(0)
            }}
            title="Back to the first round"
          >
            <SkipBack aria-hidden size={13} />
            Reset
          </Button>
        </div>

        <label className="flex flex-1 items-center gap-2 text-[11px] text-ink-3">
          Round
          <input
            type="range"
            className="h-1 min-w-24 flex-1 accent-[var(--qdt-accent)]"
            min={0}
            max={rounds.length - 1}
            step={1}
            value={index}
            aria-label="Round"
            aria-valuetext={`Round ${round.index + 1} of ${rounds.length}`}
            onChange={(event) => {
              setPlaying(false)
              setIndex(Number(event.target.value))
            }}
          />
          <span className="tabular-nums text-ink-1">
            {round.index + 1}/{rounds.length}
          </span>
        </label>
      </div>

      <div className="grid gap-2 sm:grid-cols-[1fr_auto]">
        <ul className="m-0 flex list-none flex-col gap-1 p-0">
          {clients.map((client) => (
            <li
              key={client.name}
              className="flex items-center gap-2 rounded-sm border border-grid bg-surface-2 px-2 py-1"
            >
              <span className="min-w-20 font-mono text-[11px] text-ink-2">
                {client.name}
              </span>

              {/* The wire. The travelling update is keyed by round so it
                  restarts each time, and is drawn only when this client's
                  update actually crossed. */}
              <span
                aria-hidden
                className="relative h-px flex-1 bg-grid"
                data-testid={`wire-${client.name}`}
              >
                {client.refused ? null : (
                  <span
                    key={`${condition}-${index}`}
                    className="qdt-packet absolute top-1/2 size-1.5 -translate-y-1/2 rounded-full bg-accent"
                  />
                )}
              </span>

              <span
                className={`min-w-14 text-right text-[10px] ${
                  client.refused ? 'text-critical' : 'text-good'
                }`}
              >
                {client.refused ? 'refused' : 'accepted'}
              </span>
            </li>
          ))}

          {unattributed > 0 ? (
            <li className="text-[10px] text-warning">
              {unattributed} further refusal{unattributed === 1 ? '' : 's'} in this round
              that the recording does not attribute to a named client.
            </li>
          ) : null}
        </ul>

        {/* The aggregate. Height tracks the metric's place in this run's own
            range, so the climb is visible; the number beside it is the figure
            that actually matters. */}
        <div className="flex items-end gap-2 rounded-sm border border-grid bg-surface-2 px-2.5 py-2">
          <span
            aria-hidden
            className="flex h-12 w-2 items-end overflow-hidden rounded-full bg-grid"
          >
            {/* Scaled rather than resized: animating `height` relights layout
                on every frame for all three clients at once, which the Intel
                HD 4600 target cannot afford. `scaleY` stays on the compositor
                and draws the same bar. */}
            <span
              className="h-full w-full origin-bottom rounded-full bg-accent transition-transform duration-300"
              style={{ transform: `scaleY(${(height ?? 0).toFixed(3)})` }}
            />
          </span>
          <div className="flex flex-col gap-0.5">
            <span className="qdt-label text-[10px] text-ink-3">Global model</span>
            {round.globalMetric ? (
              <QuantityValue
                quantity={round.globalMetric}
                digits={4}
                size="sm"
                showInterval={false}
              />
            ) : (
              <span className="text-[11px] text-ink-3">not recorded</span>
            )}
            <span className="text-[10px] text-ink-3">
              {bytesThrough(rounds, index).toLocaleString()} bytes through round{' '}
              {round.index + 1}
            </span>
          </div>
        </div>
      </div>

      {clients.some((c) => c.reason) ? (
        <p className="m-0 text-[10px] leading-relaxed text-critical">
          {clients.find((c) => c.reason)?.reason}
        </p>
      ) : null}

      <p className="m-0 text-[10px] leading-relaxed text-ink-3">
        {progression.note}
        {reducedMotion
          ? ' Motion is reduced at your system’s request, so the update markers are not drawn travelling. The replay itself is left alone: it never starts on its own, it stops when you press pause, and suppressing something you pressed would be the wrong way round.'
          : ''}
      </p>
    </section>
  )
}
