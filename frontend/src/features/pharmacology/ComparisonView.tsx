/**
 * Two candidates side by side.
 *
 * The ranking tells a reader that one compound scored above another. It does
 * not tell them *what the two molecules are*, and that is the question a
 * reader with any medicinal chemistry asks first. This section answers it with
 * the only things in the record that genuinely compare.
 *
 * What compares, and what does not, is the whole design of this view:
 *
 *   - **Descriptors compare.** They are deterministic functions of the
 *     structure, computed by the same RDKit version from the same kind of
 *     input. A difference between them is real.
 *   - **Composition and bonding compare.** Counts of heavy atoms, elements and
 *     bonds are read off the structures themselves.
 *   - **Scores compare, within one ranking.** Both come from the same backend
 *     on the same run, so the margin between them is the model's own ordering.
 *     Across backends it would be two different models and no comparison at
 *     all, which is why the panel clears the pair when the backend changes.
 *   - **Coordinates do not compare.** Each conformer was embedded and relaxed
 *     independently from its own SMILES. The two drawings share no frame of
 *     reference, so "this atom is further left than that one" means nothing.
 *     Nothing here aligns, overlays or superposes them, because this record
 *     cannot support it.
 *
 * And the limit that matters most: a descriptor difference is not a potency
 * difference. Two molecules differing by 40 g/mol differ by 40 g/mol. The note
 * at the foot says so, because a side-by-side view is exactly the arrangement
 * that invites the other reading.
 */

import { ArrowLeftRight, X } from 'lucide-react'
import { lazy, Suspense, useState } from 'react'

import { ViewportBoundary } from '@/components/ViewportBoundary'
import { QuantityValue } from '@/components/provenance/QuantityValue'
import { Button } from '@/components/ui/Button'
import { Problem } from '@/components/ui/Problem'
import { SectionHeading } from '@/components/ui/SectionHeading'
import { Skeleton } from '@/components/ui/Skeleton'

import { delta, descriptorKeys, labelWord, ordering } from './comparison'
import { descriptorLabel, elementCounts } from './molecule'
import { useMolecule } from './queries'
import { AtomDetail, Composition } from './StructureView'

import type { Molecule, ScoredCompound } from './schemas'

const MoleculeViewer = lazy(() =>
  import('./MoleculeViewer').then((m) => ({ default: m.MoleculeViewer })),
)

function describe(molecule: Molecule, side: string): string {
  const counts = elementCounts(molecule.elements)
    .map(([symbol, n]) => `${n} ${symbol}`)
    .join(', ')
  return (
    `${side} of a side-by-side comparison: ball-and-stick drawing of ` +
    `${molecule.cid}, formula ${molecule.formula}. ` +
    `${molecule.elements.length} heavy atoms (${counts}) and ` +
    `${molecule.bonds.length} bonds. The coordinates are a computed conformer, ` +
    `not a measured structure, and are not aligned to the other molecule.`
  )
}

export function ComparisonView({
  left,
  right,
  onSwap,
  onClear,
}: {
  left: ScoredCompound
  right: ScoredCompound
  onSwap: () => void
  onClear: () => void
}) {
  const a = useMolecule(left.sourceId)
  const b = useMolecule(right.sourceId)

  const moleculeA = a.data?.data
  const moleculeB = b.data?.data

  const error = a.error ?? b.error
  const pending = a.isPending || b.isPending

  return (
    <section
      className="flex flex-col gap-3 rounded-sm border border-grid p-2.5"
      aria-label={`Comparison of ${left.sourceId} and ${right.sourceId}`}
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <SectionHeading>
          {`Comparing · ${left.sourceId} and ${right.sourceId}`}
        </SectionHeading>
        <div className="flex items-center gap-1">
          <Button
            size="sm"
            variant="ghost"
            onClick={onSwap}
            title="Put the right-hand compound on the left"
          >
            <ArrowLeftRight aria-hidden size={13} />
            Swap
          </Button>
          <Button
            size="sm"
            variant="ghost"
            onClick={onClear}
            title="Close the comparison"
          >
            <X aria-hidden size={13} />
            Close
          </Button>
        </div>
      </div>

      {/* The disagreement, stated before the pictures. A reader looking at two
          molecules will not derive it from two rank numbers, and when the
          model has put an inactive above an active it is the single most
          informative thing on screen. */}
      <Disagreement left={left} right={right} />

      {error ? <Problem error={error} /> : null}

      {pending && !error ? (
        <div className="grid gap-3 lg:grid-cols-2">
          <Skeleton className="h-56" />
          <Skeleton className="h-56" />
        </div>
      ) : null}

      {moleculeA && moleculeB ? (
        <>
          <div className="grid gap-3 lg:grid-cols-2">
            <Side
              molecule={moleculeA}
              compound={left}
              side="Left"
              probeId="molecule-left"
            />
            <Side
              molecule={moleculeB}
              compound={right}
              side="Right"
              probeId="molecule-right"
            />
          </div>

          <DescriptorDelta a={moleculeA} b={moleculeB} />

          <p className="m-0 text-[10px] leading-relaxed text-ink-3">
            The two conformers were embedded and relaxed independently, so they
            share no frame of reference and are not aligned to each other.
            Nothing here superposes them. The descriptors above are
            deterministic functions of each structure and do compare; a
            difference between them is a difference in the molecules drawn and{' '}
            <strong className="font-semibold">
              not a difference in potency, selectivity or safety
            </strong>
            , none of which this project measures.
          </p>
        </>
      ) : null}
    </section>
  )
}

/**
 * What the model said about this pair, against what the assay said.
 *
 * `knownLabel` is a measured activity label, so a pair where the higher-ranked
 * compound is the inactive one is the model being wrong in a way a reader can
 * check. That is worth a sentence of its own rather than two numbers in a
 * table.
 */
function Disagreement({
  left,
  right,
}: {
  left: ScoredCompound
  right: ScoredCompound
}) {
  const { higher, lower, scorable, disagrees } = ordering(left, right)

  return (
    <p className="m-0 text-[11px] leading-relaxed text-ink-2">
      The model put{' '}
      <span className="font-mono text-ink-1">{higher.sourceId}</span> at rank{' '}
      <span className="qdt-num">{higher.rank}</span> and{' '}
      <span className="font-mono text-ink-1">{lower.sourceId}</span> at rank{' '}
      <span className="qdt-num">{lower.rank}</span>. The assay calls them{' '}
      {labelWord(higher.knownLabel)} and {labelWord(lower.knownLabel)}.
      {disagrees ? (
        <>
          {' '}
          <strong className="font-semibold text-warning">
            That ordering is wrong
          </strong>
          : it ranks a measured inactive above a measured active. Whatever the
          structures below have in common is not what separates them.
        </>
      ) : scorable ? (
        <> The ordering is consistent with the labels.</>
      ) : (
        <> One of them has no recorded label, so the ordering cannot be scored.</>
      )}
    </p>
  )
}

/** One molecule of the pair: viewer, composition, and its ranking facts. */
function Side({
  molecule,
  compound,
  side,
  probeId,
}: {
  molecule: Molecule
  compound: ScoredCompound
  side: string
  probeId: string
}) {
  const [selected, setSelected] = useState<number | null>(null)

  return (
    <div className="flex min-w-0 flex-col gap-2">
      <div className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1">
        <h4 className="m-0 font-mono text-[12px] text-ink-1">
          {compound.sourceId}
        </h4>
        <p className="m-0 text-[10px] text-ink-3">
          rank <span className="qdt-num">{compound.rank}</span> ·{' '}
          {labelWord(compound.knownLabel)}
        </p>
      </div>

      <div className="min-h-48">
        <ViewportBoundary
          fallback={
            <p className="m-0 p-3 text-[11px] leading-relaxed text-ink-2">
              This browser could not create a WebGL context, so this structure
              cannot be drawn. The composition and descriptors come from the
              same record and are unaffected.
            </p>
          }
        >
          <Suspense fallback={<Skeleton className="h-48" />}>
            <MoleculeViewer
              molecule={molecule}
              selected={selected}
              onSelect={setSelected}
              //: Never spinning here. Two turntables at once is two animated
              //: WebGL contexts on an integrated-graphics target, and a moving
              //: object is the hardest thing to compare against another.
              spinning={false}
              description={describe(molecule, side)}
              probeId={probeId}
            />
          </Suspense>
        </ViewportBoundary>
      </div>

      <div className="flex flex-col gap-2">
        <div className="flex flex-col gap-0.5">
          <span className="qdt-label text-[10px]">Margin</span>
          <QuantityValue
            quantity={compound.score}
            digits={2}
            size="sm"
            showInterval={false}
          />
        </div>
        <Composition molecule={molecule} />
        {selected === null ? null : (
          <AtomDetail molecule={molecule} index={selected} />
        )}
      </div>
    </div>
  )
}

/**
 * Both molecules' descriptors, with the difference.
 *
 * The difference is computed here, in the browser, from the two values the API
 * sent. It is therefore not a `Quantity` and carries no provenance badge of
 * its own -- rendering it as one would claim the API measured something it
 * never sent. The column header says where it comes from instead.
 */
function DescriptorDelta({ a, b }: { a: Molecule; b: Molecule }) {
  const keys = descriptorKeys(a, b)
  if (keys.length === 0) return null

  return (
    <div className="flex flex-col gap-1.5">
      <h4 className="qdt-label m-0 text-[10px] text-ink-3">
        Computed descriptors
      </h4>

      <div className="overflow-x-auto">
        <table className="w-full border-collapse text-left">
          <caption className="sr-only">
            Descriptors of {a.cid} and {b.cid} with the difference between them,
            computed in the browser from the two recorded values.
          </caption>
          <thead>
            <tr className="border-b border-hairline">
              <th scope="col" className="qdt-label px-1 py-1 text-[10px] font-medium">
                Descriptor
              </th>
              <th scope="col" className="qdt-label px-1 py-1 text-[10px] font-medium">
                {a.cid}
              </th>
              <th scope="col" className="qdt-label px-1 py-1 text-[10px] font-medium">
                {b.cid}
              </th>
              <th scope="col" className="qdt-label px-1 py-1 text-[10px] font-medium">
                Difference
              </th>
            </tr>
          </thead>
          <tbody>
            {keys.map((key) => {
              const { left, right, value } = delta(a, b, key)

              return (
                <tr key={key} className="border-b border-hairline/50">
                  <th
                    scope="row"
                    className="px-1 py-1 text-[11px] font-normal text-ink-2"
                  >
                    {descriptorLabel(key)}
                  </th>
                  <td className="px-1 py-1">
                    {left ? (
                      <QuantityValue
                        quantity={left}
                        digits={2}
                        size="sm"
                        showInterval={false}
                      />
                    ) : (
                      <span className="text-[11px] text-ink-3">not recorded</span>
                    )}
                  </td>
                  <td className="px-1 py-1">
                    {right ? (
                      <QuantityValue
                        quantity={right}
                        digits={2}
                        size="sm"
                        showInterval={false}
                      />
                    ) : (
                      <span className="text-[11px] text-ink-3">not recorded</span>
                    )}
                  </td>
                  <td className="px-1 py-1">
                    {value === null ? (
                      <span className="text-[11px] text-ink-3">—</span>
                    ) : (
                      <span className="qdt-num text-[11px]">
                        {value > 0 ? '+' : ''}
                        {value.toFixed(2)}
                      </span>
                    )}
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>

      <p className="m-0 text-[10px] leading-relaxed text-ink-3">
        The difference column is computed in this browser as the right value
        minus the left, and carries no provenance badge because the API did not
        send it. Both source values do.
      </p>
    </div>
  )
}
