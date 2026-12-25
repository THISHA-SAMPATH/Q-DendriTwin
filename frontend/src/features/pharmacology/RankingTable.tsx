import { Check, Minus, X } from 'lucide-react'
import { useId } from 'react'

import { QuantityValue } from '@/components/provenance/QuantityValue'

import { StructureButton } from './StructureView'

import type { Screening } from './schemas'
import { useScrollable } from '@/lib/useScrollable'

/**
 * The ranked candidates, with the answer beside each one.
 *
 * These are held-out *assayed* compounds, not unknowns, so every row carries a
 * measured label and the ranking can be checked rather than taken on trust. That
 * is the whole reason this panel shows a `Known` column: a screening list the
 * reader cannot score is a list they have to believe.
 *
 * Hits are marked with an icon AND a word, never colour alone — the project's
 * status colours are reserved and always ship with a label.
 */
function Verdict({ label }: { label: number | null | undefined }) {
  if (label === null || label === undefined) {
    return (
      <span className="inline-flex items-center gap-1 text-[11px] text-ink-3">
        <Minus aria-hidden className="size-3" />
        unknown
      </span>
    )
  }
  const hit = label === 1
  return (
    <span
      className={
        'inline-flex items-center gap-1 text-[11px] ' +
        (hit ? 'text-good' : 'text-ink-3')
      }
    >
      {hit ? (
        <Check aria-hidden className="size-3" />
      ) : (
        <X aria-hidden className="size-3" />
      )}
      {hit ? 'active' : 'inactive'}
    </span>
  )
}

export function RankingTable({
  screening,
  selected,
  compared = null,
  onSelect,
}: {
  screening: Screening
  /** The compound whose structure is open, if any. */
  selected: string | null
  /** The other half of an open comparison, if there is one. */
  compared?: string | null
  onSelect: (cid: string) => void
}) {
  const table = useScrollable<HTMLDivElement>('Ranked candidates table')
  const skipTargetId = `${useId()}-after-ranking`
  const hits = screening.compounds.filter((c) => c.knownLabel === 1).length
  const shown = screening.compounds.length

  // What picking at random would have produced. Derived from the enrichment the
  // API sent rather than assumed, so the comparison stays correct if the
  // candidate set ever stops being near-balanced: enrichment is the top-K hit
  // rate divided by the base rate, so the base rate falls out of it.
  const enrichment = screening.enrichmentAtK?.value
  const expectedByChance =
    enrichment && enrichment > 0 ? Math.round(hits / enrichment) : null

  return (
    <div className="space-y-2">
      <p data-testid="ranking-summary" className="text-[11px] leading-relaxed text-ink-2">
        <span className="font-mono text-ink-1">
          {hits}/{shown}
        </span>{' '}
        of the top {shown} are known actives
        {screening.enrichmentAtK ? (
          <>
            , which is{' '}
            <span className="font-mono text-ink-1">
              {(screening.enrichmentAtK.value ?? 0).toFixed(2)}×
            </span>{' '}
            the rate among all {screening.nCandidates.value} candidates
            {expectedByChance === null ? null : (
              <>
                {' '}
                — picking {shown} at random would have returned about{' '}
                <span className="font-mono text-ink-1">{expectedByChance}</span>
              </>
            )}
          </>
        ) : null}
        .
      </p>

      {/* Every row's compound id is a button, so this table is 25 tab stops
          between the summary above it and anything below. A keyboard user who
          does not want a structure has to press Tab 25 times to leave, which
          is the kind of thing that is invisible to everyone who navigates by
          pointer. Hidden until focused, so it costs the pointer reader
          nothing; the first Tab into the table offers the way out.

          Revealed on `:focus` rather than `:focus-visible`. The link is
          visually hidden and has no pointer target, so the only way to focus it
          is the keyboard and the two are equivalent in practice -- but
          `:focus-visible` does not match programmatic focus, which makes the
          behaviour untestable without driving real key events. The focus ring
          itself still comes from the global `:focus-visible` rule. */}
      <a
        href={`#${skipTargetId}`}
        className="qdt-label sr-only rounded-sm bg-surface-2 px-2 py-1 text-[10px] text-ink-1 focus:not-sr-only focus:inline-block"
      >
        Skip the {shown} ranked candidates
      </a>

      <div
        ref={table.ref}
        {...table.props}
        className="max-h-64 overflow-auto"
      >
        <table className="w-full border-collapse text-left">
          <caption className="sr-only">
            The {shown} highest-ranked candidates for {screening.target} under the{' '}
            {screening.backend} kernel, each with its measured activity label.
          </caption>
          <thead className="sticky top-0 bg-surface-1">
            <tr className="border-b border-hairline">
              {['#', 'Compound', 'Margin', 'Known'].map((heading) => (
                <th
                  key={heading}
                  scope="col"
                  className="qdt-label px-1 py-1 text-[10px] font-medium"
                >
                  {heading}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {screening.compounds.map((compound) => (
              <tr key={compound.sourceId} className="border-b border-hairline/50">
                <th
                  scope="row"
                  className="px-1 py-1 font-mono text-[11px] font-normal text-ink-3"
                >
                  {compound.rank}
                </th>
                {/* The id is the control that opens the structure: it is
                    the thing a reader is already looking at when they want to
                    see the molecule, so it needs no separate column of
                    buttons. The SMILES stays as the row's tooltip. */}
                <td className="px-1 py-1" title={compound.smiles}>
                  <StructureButton
                    cid={compound.sourceId}
                    /* Both halves of a comparison read as selected: the pair
                       is the selection, and showing only one of them would
                       make the other look unrelated to what is on screen. */
                    active={
                      selected === compound.sourceId ||
                      compared === compound.sourceId
                    }
                    onSelect={() => onSelect(compound.sourceId)}
                  />
                </td>
                <td className="px-1 py-1">
                  <QuantityValue
                    quantity={compound.score}
                    digits={2}
                    size="sm"
                    showInterval={false}
                  />
                </td>
                <td className="px-1 py-1">
                  <Verdict label={compound.knownLabel} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Where the skip link lands. `tabIndex={-1}` so focus can be moved here
          programmatically by the browser following the fragment, without
          adding yet another stop to the sequence this link exists to shorten. */}
      <div id={skipTargetId} tabIndex={-1} className="sr-only">
        End of the ranked candidates.
      </div>
    </div>
  )
}
