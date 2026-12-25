import { type ReactNode } from 'react'
import { Link } from 'react-router-dom'

import { ProvenanceBadge } from '@/components/provenance/ProvenanceBadge'
import { QuantityValue } from '@/components/provenance/QuantityValue'
import { Button } from '@/components/ui/Button'
import { buttonVariants } from '@/components/ui/buttonVariants'
import { EmptyState } from '@/components/ui/EmptyState'
import { Panel } from '@/components/ui/Panel'
import { SkeletonStat } from '@/components/ui/Skeleton'
import { StatusPill } from '@/components/ui/StatusPill'
import { PROVENANCE, type Provenance } from '@/types/provenance'

import { TopRail } from './TopRail'
import { useScrollable } from '@/lib/useScrollable'

/**
 * The living design reference.
 *
 * This is the ONLY route that renders numeric values before the backend exists,
 * and every value on it is synthetic and labelled as such. It is a component
 * gallery, not a dashboard, and it is reachable only at /design.
 */

function Row({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="space-y-2">
      <h3 className="qdt-label">{title}</h3>
      <div className="flex flex-wrap items-center gap-2">{children}</div>
    </div>
  )
}

function Swatch({ name, varName }: { name: string; varName: string }) {
  return (
    <div className="flex w-24 flex-col gap-1">
      <div
        className="h-10 rounded-sm border border-hairline"
        style={{ background: `var(${varName})` }}
      />
      <span className="truncate text-[10px] text-ink-3" title={varName}>
        {name}
      </span>
    </div>
  )
}

const SAMPLE_UNITS: Record<Provenance, { value: number; unit: string; note: string }> = {
  measured: { value: 780, unit: 'images', note: 'Counted from the dataset on disk.' },
  derived: { value: 0.7841, unit: '', note: 'Dice computed from a mask and a prediction.' },
  simulated: { value: 0.0834, unit: 'QBER', note: 'Output of the BB84 channel simulation.' },
  synthetic: { value: 18.4, unit: 'kPa', note: 'Literature value assigned by tissue class. Not measured.' },
  illustrative: { value: 7960, unit: 'tri', note: 'Pseudo-volume mesh, not anatomy.' },
}

export function DesignReference() {
  const body = useScrollable<HTMLDivElement>('Design reference')
  return (
    <div className="flex h-full flex-col bg-plane">
      <TopRail />

      <div
        ref={body.ref}
        {...body.props}
        className="min-h-0 flex-1 overflow-auto p-3"
      >
        <div className="mx-auto max-w-5xl space-y-3">
          <div className="flex items-center justify-between gap-3">
            <div>
              <h1 className="text-lg font-semibold tracking-tight">Design reference</h1>
              <p className="text-[12px] text-ink-3">
                Component and token gallery. Every number on this page is
                synthetic sample data for layout purposes only.
              </p>
            </div>
            <Link
              to="/command"
              className={buttonVariants({ variant: 'secondary', size: 'sm' })}
            >
              Back to command centre
            </Link>
          </div>

          <Panel label="Provenance" hint="The grammar that makes integrity visible">
            <div className="space-y-4">
              <Row title="Badges">
                {PROVENANCE.map((p) => (
                  <ProvenanceBadge key={p} provenance={p} expanded />
                ))}
                <span className="text-[11px] text-ink-3">
                  (measured renders no badge — it is the baseline)
                </span>
              </Row>

              <Row title="Values">
                <div className="grid w-full gap-2 sm:grid-cols-2 lg:grid-cols-3">
                  {PROVENANCE.map((p) => {
                    const sample = SAMPLE_UNITS[p]
                    return (
                      <div
                        key={p}
                        className="rounded-sm border border-hairline bg-surface-2 p-2"
                      >
                        <div className="qdt-label mb-1 text-[9px]">{p}</div>
                        <QuantityValue
                          quantity={{
                            value: sample.value,
                            unit: sample.unit || null,
                            provenance: p,
                            note: sample.note,
                          }}
                        />
                      </div>
                    )
                  })}
                </div>
              </Row>

              <Row title="With a confidence interval">
                <QuantityValue
                  size="lg"
                  quantity={{
                    value: 0.812,
                    provenance: 'derived',
                    ciLow: 0.771,
                    ciHigh: 0.849,
                    note: 'Bootstrap interval over 5-fold CV.',
                  }}
                />
              </Row>
            </div>
          </Panel>

          <Panel label="Status" hint="Reserved for security and safety state only">
            <Row title="Pills — always icon plus label, never colour alone">
              <StatusPill status="good">Key rate positive</StatusPill>
              <StatusPill status="warning">QBER elevated</StatusPill>
              <StatusPill status="serious">Yield anomaly</StatusPill>
              <StatusPill status="critical">Round aborted</StatusPill>
              <StatusPill status="unknown">No session</StatusPill>
            </Row>
          </Panel>

          <Panel label="Controls">
            <div className="space-y-4">
              <Row title="Buttons">
                <Button variant="primary">Run analysis</Button>
                <Button variant="secondary">Export report</Button>
                <Button variant="ghost">Reset view</Button>
                <Button variant="danger">Simulate eavesdropper</Button>
                <Button variant="secondary" disabled>
                  Disabled
                </Button>
              </Row>
              <Row title="Loading">
                <SkeletonStat className="w-40" />
                <SkeletonStat className="w-40" />
              </Row>
            </div>
          </Panel>

          <Panel label="Colour" hint="Validated against this project's own surfaces">
            <div className="space-y-4">
              <Row title="Surfaces and ink">
                <Swatch name="plane" varName="--qdt-plane" />
                <Swatch name="surface-1" varName="--qdt-surface-1" />
                <Swatch name="surface-2" varName="--qdt-surface-2" />
                <Swatch name="surface-3" varName="--qdt-surface-3" />
                <Swatch name="ink-1" varName="--qdt-ink-1" />
                <Swatch name="ink-2" varName="--qdt-ink-2" />
                <Swatch name="ink-3" varName="--qdt-ink-3" />
              </Row>
              <Row title="Accent — the single teal, #0F4C5C family">
                <Swatch name="accent" varName="--qdt-accent" />
                <Swatch name="accent-hover" varName="--qdt-accent-hover" />
                <Swatch name="accent-muted" varName="--qdt-accent-muted" />
              </Row>
              <Row title="Status">
                <Swatch name="good" varName="--qdt-good" />
                <Swatch name="warning" varName="--qdt-warning" />
                <Swatch name="serious" varName="--qdt-serious" />
                <Swatch name="critical" varName="--qdt-critical" />
              </Row>
              <Row title="Categorical series — validated order, never reordered">
                {[1, 2, 3, 4, 5, 6, 7, 8].map((i) => (
                  <Swatch key={i} name={`series-${i}`} varName={`--qdt-series-${i}`} />
                ))}
              </Row>
              <p className="text-[11px] leading-relaxed text-ink-3">
                Scatter, bubble, choropleth and small-multiple forms cap at the
                first three slots. Past three, fold into &ldquo;Other&rdquo; or
                facet: no four of these eight hues clear the all-pairs separation
                floors in both themes.
              </p>
            </div>
          </Panel>

          <Panel label="Typography">
            <div className="space-y-2">
              <p className="text-[28px] leading-tight">Display 28 — panel headline</p>
              <p className="text-xl">Heading 20</p>
              <p className="text-base">Body 16</p>
              <p className="text-sm">Body 14 — the interface default</p>
              <p className="text-[13px]">Dense 13 — tables and controls</p>
              <p className="text-[12px] text-ink-2">Secondary 12</p>
              <p className="qdt-label">Label 11 — sentence case, untracked</p>
              <p className="qdt-num text-base">
                0123456789 — tabular figures, so telemetry digits never jitter
              </p>
            </div>
          </Panel>

          <Panel label="Empty state">
            <EmptyState
              title="No data"
              body="The honest default for every operational panel until a real backend response exists."
              pending="Example"
            />
          </Panel>
        </div>
      </div>
    </div>
  )
}
