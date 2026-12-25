/**
 * The structure of one selected compound.
 *
 * This is the most persuasive thing Module 3 draws and the least evidential,
 * so the section is built around saying what it is. A rendered molecule beside
 * a protein target and a ranking reads as a discovery; what it actually is, is
 * a similarity score and a computed shape. The note below the viewer is not
 * boilerplate — it is the only thing standing between the picture and that
 * misreading.
 */

import { ViewportBoundary } from '@/components/ViewportBoundary'
import { Columns2, Pause, Play, X } from 'lucide-react'
import { lazy, Suspense, useState } from 'react'

import { QuantityValue } from '@/components/provenance/QuantityValue'
import { Button } from '@/components/ui/Button'
import { Problem } from '@/components/ui/Problem'
import { SectionHeading } from '@/components/ui/SectionHeading'
import { Skeleton } from '@/components/ui/Skeleton'

import {
  descriptorLabel,
  elementCounts,
  elementStyle,
  isKnownElement,
  neighbours,
} from './molecule'
import { useMolecule } from './queries'
import type { Molecule } from './schemas'

// Three.js and the viewer are a large chunk, and a reader who never opens a
// structure should not download them. Same treatment as the twin's viewer.
const MoleculeViewer = lazy(() =>
  import('./MoleculeViewer').then((m) => ({ default: m.MoleculeViewer })),
)

const BOND_NAMES: Record<number, string> = {
  1: 'single',
  2: 'double',
  3: 'triple',
  4: 'aromatic',
}

function describe(molecule: Molecule): string {
  const counts = elementCounts(molecule.elements)
    .map(([symbol, n]) => `${n} ${symbol}`)
    .join(', ')
  return (
    `Ball-and-stick drawing of ${molecule.cid}, formula ${molecule.formula}. ` +
    `${molecule.elements.length} heavy atoms (${counts}) and ` +
    `${molecule.bonds.length} bonds. The coordinates are a computed conformer, ` +
    `not a measured structure, and hydrogens are not drawn.`
  )
}

export function StructureView({
  cid,
  picking,
  onCompare,
  onClear,
}: {
  cid: string
  /** True while the reader is choosing the second compound of a pair. */
  picking: boolean
  onCompare: () => void
  onClear: () => void
}) {
  const structure = useMolecule(cid)
  const [selected, setSelected] = useState<number | null>(null)
  const [spinning, setSpinning] = useState(false)

  const molecule = structure.data?.data

  return (
    <section className="flex flex-col gap-2" aria-label={`Structure of ${cid}`}>
      <div className="flex items-center justify-between gap-2">
        <SectionHeading>{`Structure · ${cid}`}</SectionHeading>
        <div className="flex items-center gap-1">
          <Button
            size="sm"
            variant={spinning ? 'secondary' : 'ghost'}
            aria-pressed={spinning}
            title={spinning ? 'Stop the turntable' : 'Turn the molecule slowly'}
            onClick={() => setSpinning((on) => !on)}
          >
            {spinning ? <Pause aria-hidden size={13} /> : <Play aria-hidden size={13} />}
            {spinning ? 'Stop' : 'Rotate'}
          </Button>
          {/* Compare lives here rather than on every table row. A control
              per row would add 25 more tab stops to a table that just had a
              skip link added for having too many, and comparing is something
              a reader decides *after* opening one structure, not before. */}
          <Button
            size="sm"
            variant={picking ? 'secondary' : 'ghost'}
            aria-pressed={picking}
            onClick={onCompare}
            title={
              picking
                ? 'Stop choosing a second compound'
                : 'Compare this compound with another'
            }
          >
            <Columns2 aria-hidden size={13} />
            {picking ? 'Choosing…' : 'Compare'}
          </Button>
          <Button size="sm" variant="ghost" onClick={onClear} title="Close the structure">
            <X aria-hidden size={13} />
            Close
          </Button>
        </div>
      </div>

      {/* Said in the panel, not only in the button's label: a reader who
          pressed Compare needs to know the next click is the one that
          chooses, and the table is some distance above this section. */}
      {picking ? (
        <p
          className="m-0 rounded-sm border border-accent/40 bg-surface-2 px-2 py-1.5 text-[11px] leading-relaxed text-ink-2"
          role="status"
        >
          Choose a second compound from the ranked candidates above to compare
          it with <span className="font-mono text-ink-1">{cid}</span>.
        </p>
      ) : null}

      {structure.isPending ? <Skeleton className="h-56" /> : null}

      {structure.isError ? (
        <Problem error={structure.error} />
      ) : null}

      {molecule ? (
        <>
          <div className="flex flex-col gap-3 lg:flex-row">
            <div className="min-h-56 flex-1">
<ViewportBoundary
                fallback={
              <p className="m-0 p-4 text-[11px] leading-relaxed text-ink-2">
                This browser could not create a WebGL context, so the structure cannot
                be drawn. The composition, bonds and descriptors below come
                from the same record and are unaffected.
              </p>
                }
              >
              <Suspense fallback={<Skeleton className="h-56" />}>
                <MoleculeViewer
                  molecule={molecule}
                  selected={selected}
                  onSelect={setSelected}
                  spinning={spinning}
                  description={describe(molecule)}
                />
              </Suspense>
              </ViewportBoundary>
            </div>

            <div className="flex w-full shrink-0 flex-col gap-2 lg:w-56">
              <Composition molecule={molecule} />
              {selected === null ? null : (
                <AtomDetail molecule={molecule} index={selected} />
              )}
            </div>
          </div>

          <Descriptors molecule={molecule} />

          <p className="m-0 text-[10px] leading-relaxed text-ink-3">
            {molecule.note}
          </p>

          <p className="m-0 text-[10px] leading-relaxed text-ink-3">
            {molecule.method}, via RDKit {molecule.rdkitVersion}.{' '}
            {molecule.mmffConverged
              ? 'The relaxation converged.'
              : 'The relaxation did not converge within its iteration budget, so this geometry is less relaxed than the others.'}{' '}
            Hydrogens are omitted, as is conventional for ball-and-stick; the
            heavy-atom skeleton is complete.
          </p>
        </>
      ) : null}
    </section>
  )
}

export function Composition({ molecule }: { molecule: Molecule }) {
  const counts = elementCounts(molecule.elements)
  const unknown = counts.filter(([symbol]) => !isKnownElement(symbol))

  return (
    <div className="flex flex-col gap-1.5 rounded-sm border border-grid bg-surface-2 px-2.5 py-2">
      <h4 className="m-0 font-mono text-[12px] text-ink-1">{molecule.formula}</h4>
      <p className="m-0 text-[10px] text-ink-3">
        {molecule.elements.length} heavy atoms · {molecule.bonds.length} bonds
      </p>
      <ul className="m-0 flex list-none flex-wrap gap-x-2.5 gap-y-1 p-0">
        {counts.map(([symbol, n]) => (
          <li key={symbol} className="flex items-center gap-1 text-[11px] text-ink-2">
            <span
              aria-hidden
              className="inline-block size-2 rounded-full"
              style={{ background: elementStyle(symbol).color }}
            />
            {symbol}
            <span className="tabular-nums text-ink-3">{n}</span>
          </li>
        ))}
      </ul>
      {unknown.length > 0 ? (
        <p className="m-0 text-[10px] text-warning">
          Drawn in a fallback colour: {unknown.map(([s]) => s).join(', ')}.
        </p>
      ) : null}
    </div>
  )
}

export function AtomDetail({ molecule, index }: { molecule: Molecule; index: number }) {
  const symbol = molecule.elements[index]
  const position = molecule.positions[index]
  if (symbol === undefined || position === undefined) return null

  const bonded = neighbours(molecule.bonds, index)

  return (
    <div className="flex flex-col gap-1 rounded-sm border border-grid bg-surface-2 px-2.5 py-2">
      <h4 className="m-0 text-[11px] font-medium tracking-wide text-ink-1 uppercase">
        Atom {index + 1} · {symbol}
      </h4>
      <p className="m-0 font-mono text-[10px] tabular-nums text-ink-2">
        {position.map((v) => v.toFixed(2)).join(', ')} Å
      </p>
      <p className="m-0 text-[10px] text-ink-3">
        {bonded.length === 0
          ? 'No bonds recorded.'
          : `Bonded to ${bonded
              .map((n) => `${molecule.elements[n.index] ?? '?'}${n.index + 1} (${BOND_NAMES[n.order] ?? 'order ' + n.order})`)
              .join(', ')}.`}
      </p>
      <p className="m-0 text-[10px] text-ink-3">
        Coordinates are from the computed conformer, so they locate this atom in
        this drawing and nowhere else.
      </p>
    </div>
  )
}

function Descriptors({ molecule }: { molecule: Molecule }) {
  const entries = Object.entries(molecule.descriptors)
  if (entries.length === 0) return null

  return (
    <div className="flex flex-col gap-1.5">
      <h4 className="qdt-label m-0 text-[10px] text-ink-3">
        Computed descriptors
      </h4>
      <dl className="m-0 grid grid-cols-2 gap-x-4 gap-y-1.5 sm:grid-cols-3 lg:grid-cols-6">
        {entries.map(([name, quantity]) => (
          <div key={name} className="flex flex-col gap-0.5">
            <dt className="m-0 text-[10px] text-ink-3">
              {descriptorLabel(name)}
            </dt>
            <dd className="m-0">
              <QuantityValue quantity={quantity} digits={2} size="sm" showInterval={false} />
            </dd>
          </div>
        ))}
      </dl>
      <p className="m-0 text-[10px] leading-relaxed text-ink-3">
        Deterministic functions of the structure, computed by RDKit. They
        describe the molecule drawn and say nothing about whether it binds
        anything or does anything in a patient.
      </p>
    </div>
  )
}

/** A compound id that opens its structure. Exported for the ranking table. */
export function StructureButton({
  cid,
  active,
  onSelect,
}: {
  cid: string
  active: boolean
  onSelect: () => void
}) {
  return (
    <button
      type="button"
      onClick={onSelect}
      aria-pressed={active}
      title={`Show the recorded structure of ${cid}`}
      className={`rounded-xs px-1 font-mono text-[11px] underline decoration-dotted underline-offset-2 transition-colors hover:text-accent ${
        active ? 'text-accent' : 'text-ink-2'
      }`}
    >
      {cid}
    </button>
  )
}
