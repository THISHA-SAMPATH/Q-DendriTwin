import { Shield, TriangleAlert } from 'lucide-react'
import { lazy, Suspense, useEffect, useState } from 'react'

import { useRun } from '@/app/runContext'
import { QuantityValue } from '@/components/provenance/QuantityValue'
import { EmptyState } from '@/components/ui/EmptyState'
import { Panel } from '@/components/ui/Panel'
import { asPercent, NOT_MEASURED } from '@/types/quantity'
import { Problem } from '@/components/ui/Problem'
import { cn } from '@/lib/utils'
import { SectionHeading } from '@/components/ui/SectionHeading'
import { Skeleton } from '@/components/ui/Skeleton'
import { StatusPill, type Status } from '@/components/ui/StatusPill'

import { CurveTable } from './CurveTable'
import { DetectorComparison } from './DetectorComparison'
import { FederatedReplay } from './FederatedReplay'
import { FederatedRound } from './FederatedRound'
import { SessionControl } from './SessionControl'
import {
  useFederatedRound,
  useKeyRateCurve,
  useProgression,
  useQkdSession,
} from './queries'
import { ATTACKS, type AttackId, type QkdSession } from './schemas'

/**
 * ECharts is 544 kB minified — larger than the whole rest of the application.
 * The chart also starts below the fold in this panel. Loading it eagerly would
 * cost every visitor that transfer and parse before they can run a session, on
 * a machine the project targets at 8 GB of RAM with integrated graphics, so it
 * is split out and fetched when the panel actually renders it.
 */
const KeyRateChart = lazy(() =>
  import('./KeyRateChart').then((m) => ({ default: m.KeyRateChart })),
)

/**
 * Module 2 — simulated decoy-state BB84 and QKD-gated federated learning.
 *
 * Nothing in this panel is a measurement of a physical system. Every quantity
 * it renders carries SIMULATED provenance except the federated accuracy, which
 * is DERIVED from real ultrasound scans. There is no quantum channel, no
 * photons, and no cryptographic security — see docs/SECURITY_MODEL.md §1.
 *
 * The panel shows BOTH abort criteria on every session, because showing only
 * QBER would render a photon-number-splitting attack as a healthy link. See
 * DetectorComparison.
 */

function verdict(session: QkdSession | undefined): { status: Status; label: string } {
  if (!session) return { status: 'unknown', label: 'No session' }
  if (session.secure) return { status: 'good', label: 'Key established' }
  if (session.missedByQberRule) return { status: 'critical', label: 'Aborted · QBER blind' }
  return { status: 'critical', label: 'Aborted' }
}

/**
 * What a screen reader is told when a session finishes.
 *
 * Running a session replaces the panel's contents in place, which is silent to
 * assistive technology: a user who activates "Run session" otherwise gets no
 * confirmation that anything happened, let alone what the verdict was. The
 * announcement leads with the outcome and names the QBER disagreement
 * explicitly, because that is the one thing a reader must not miss.
 */
function announce(session: QkdSession): string {
  const rate = `key rate ${
    session.keyRate.value === null ? NOT_MEASURED : session.keyRate.value.toExponential(2)
  } bits per pulse`
  const qber = `QBER ${asPercent(session.qber, 2)}`

  if (session.secure) return `Session accepted. ${rate}, ${qber}. Simulated.`

  const missed = session.missedByQberRule
    ? ' The QBER rule would have accepted this session; only the decoy-state bound rejected it.'
    : ''
  return `Session aborted. ${rate}, ${qber}.${missed} Simulated.`
}

export function SecurityPanel() {
  const [distanceKm, setDistanceKm] = useState(50)
  const [pulses, setPulses] = useState(2_000_000)
  const [attack, setAttack] = useState<AttackId>(null)
  const [eve, setEve] = useState(false)

  const session = useQkdSession()
  const curve = useKeyRateCurve()
  const round = useFederatedRound(eve)
  const progression = useProgression(eve)
  const { publishRun } = useRun()

  const result = session.data?.data
  const run = session.data?.run

  // Hand the run to the top rail, so a screenshot of this panel carries the id
  // and seed that produced the figures in it.
  useEffect(() => {
    if (run) publishRun(run, 'Security')
  }, [run, publishRun])
  // The attack the EXECUTED session used, not the one currently selected in
  // the dropdown: changing the dropdown after a run must not relabel the run.
  const attackRun = result?.attack
    ? (ATTACKS.find((item) => item.id === result.attack) ?? null)
    : null

  const { status, label } = verdict(result)

  return (
    <Panel
      label="Security"
      hint="Simulated decoy-state BB84 · no real cryptographic security"
      actions={<StatusPill status={status}>{label}</StatusPill>}
    >
      <div className="flex flex-col gap-4">
        <section className="flex flex-col gap-2" aria-label="Session parameters">
          <SessionControl
            distanceKm={distanceKm}
            pulses={pulses}
            attack={attack}
            pending={session.isPending}
            onDistanceChange={setDistanceKm}
            onPulsesChange={setPulses}
            onAttackChange={setAttack}
            onRun={() => session.mutate({ distanceKm, pulses, attack })}
          />
        </section>

        <section className="flex flex-col gap-2" aria-label="Session outcome">
          {/* Outside the conditional below, so the region is in the
              accessibility tree before its text changes. A live region added to
              the DOM at the same moment as its content is not reliably
              announced. */}
          <p role="status" aria-live="polite" className="sr-only">
            {session.isPending
              ? 'Running session.'
              : result
                ? announce(result)
                : ''}
          </p>

          {session.isError ? <Problem error={session.error} /> : null}

          {session.isPending ? (
            <Skeleton className="h-28" />
          ) : result ? (
            /* The sweep marks the moment the gate fired, and only then. It is
               keyed by the session's own figures so a repeat run replays it
               rather than leaving a stale element that never animates again;
               it runs once, lasts 400ms, and the global reduced-motion rule in
               index.css collapses it for anyone who has asked for stillness.
               The abort is also stated in words below and announced through
               the live region above, so nothing depends on seeing it. */
            <div
              key={`${result.qber.value}-${result.keyRate.value}-${String(result.aborted)}`}
              className={cn(
                'relative flex flex-col gap-3',
                result.aborted ? 'qdt-abort-sweep' : undefined,
              )}
            >
              <div className="flex flex-wrap items-end gap-x-6 gap-y-2">
                <div className="flex flex-col gap-0.5">
                  <span className="qdt-label text-[10px]">Secure key rate</span>
                  <QuantityValue quantity={result.keyRate} size="lg" />
                </div>
                <div className="flex flex-col gap-0.5">
                  <span className="qdt-label text-[10px]">QBER</span>
                  <QuantityValue quantity={result.qber} digits={4} />
                </div>
              </div>

              <p className="m-0 text-[12px] leading-relaxed text-ink-2">
                {result.interpretation}
              </p>

              <DetectorComparison session={result} />

              {result.abortReason ? (
                <p className="m-0 text-[11px] text-ink-3">
                  <span className="qdt-label mr-1 text-[10px]">Abort reason</span>
                  <code className="qdt-num text-[11px]">{result.abortReason}</code>
                </p>
              ) : null}
            </div>
          ) : (
            <EmptyState
              icon={Shield}
              title="No session run yet"
              body={
                <>
                  Choose an eavesdropper and run a session. Both abort criteria are
                  reported: the blueprint&rsquo;s QBER threshold and this
                  platform&rsquo;s decoy-state key-rate test. They disagree on
                  photon-number splitting, which is the point.
                </>
              }
            />
          )}
        </section>

        <section className="flex flex-col gap-2" aria-label="Key rate against distance">
          {/* The channel is named in the heading, not left to the caption.
              This curve is the honest channel and cannot be anything else: the
              analytic model has no attacker in it, so a
              reader who takes it for the session they just ran would read the
              attack as harmless. */}
          <SectionHeading>Key rate · distance · honest channel</SectionHeading>
          {curve.isPending ? (
            <Skeleton className="h-44" />
          ) : curve.isError ? (
            <Problem error={curve.error} />
          ) : curve.data ? (
            <>
              {/* ABOVE the chart, deliberately. A correction placed under
                  the figure it corrects is read second, and in a panel this
                  tall it is often not read at all -- it sat below the fold.
                  Shown only when the session above was run under attack, which
                  is the only state in which the two can be read as one claim.
                  Without it the panel reported "Aborted -- QBER blind" above a
                  curve captioned "QBER is still only 6.9%", and the second
                  number silently described a different channel. */}
              {attackRun ? (
                <div
                  className="flex gap-2 rounded-sm border border-warning/60 bg-[var(--qdt-warning-wash)] p-2"
                  role="note"
                >
                  <TriangleAlert
                    aria-hidden
                    className="mt-0.5 size-3.5 shrink-0 text-warning"
                  />
                  <p className="m-0 text-[11px] leading-relaxed text-ink-2">
                    <span className="font-medium text-warning">
                      This curve is not the session you just ran.
                    </span>{' '}
                    It is the same link with no eavesdropper on it. The{' '}
                    {attackRun.label.toLowerCase()} session is not on this curve at
                    all — the analytic channel model has no attacker in it, so the
                    attack can only be seen in the session result above.
                  </p>
                </div>
              ) : null}

              <Suspense fallback={<Skeleton className="h-44" />}>
                <KeyRateChart
                  curve={curve.data.data}
                  sessionDistanceKm={result?.distanceKm.value ?? undefined}
                />
              </Suspense>

              {curve.data.data.qberAtCutoff ? (
                <p className="m-0 text-[11px] leading-relaxed text-ink-3">
                  With no eavesdropper, the link stops producing key between{' '}
                  {curve.data.data.cutoffLowKm?.value} and{' '}
                  {curve.data.data.cutoffHighKm?.value} km, where QBER is still only{' '}
                  {asPercent(curve.data.data.qberAtCutoff)} — below the
                  11% threshold. A QBER-only rule would keep this link open.
                </p>
              ) : null}
              <CurveTable curve={curve.data.data} />
            </>
          ) : null}
        </section>

        <section className="flex flex-col gap-2" aria-label="Federated aggregation">
          <SectionHeading>Federated aggregation</SectionHeading>
          {round.isPending ? (
            <Skeleton className="h-24" />
          ) : round.isError ? (
            <Problem error={round.error} />
          ) : round.data ? (
            <FederatedRound round={round.data.data} eve={eve} onEveChange={setEve} />
          ) : null}

          {progression.isPending ? <Skeleton className="h-28" /> : null}
          {progression.isError ? <Problem error={progression.error} /> : null}
          {progression.data ? (
            <FederatedReplay
              // Keyed by condition: the two arms are different recordings, and
              // resuming the attacked run at round 11 because the honest one
              // happened to be there would compare nothing with nothing.
              key={String(eve)}
              progression={progression.data.data}
            />
          ) : null}
        </section>
      </div>
    </Panel>
  )
}
