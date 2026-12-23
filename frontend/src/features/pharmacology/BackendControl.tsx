import { RANKING_BACKENDS, type BackendId } from './schemas'

const LABEL: Record<BackendId, string> = {
  quantum: 'Quantum',
  rbf: 'RBF',
  tanimoto: 'Tanimoto',
}

/**
 * Which kernel's ranking to show.
 *
 * A segmented control rather than a select: there are three options, they are
 * the point of the panel, and the comparison is easier to make when all three
 * are visible at once. `linear` is absent because the ranking endpoint does not
 * serve it — it is a benchmark-only control.
 */
export function BackendControl({
  backend,
  onChange,
}: {
  backend: BackendId
  onChange: (next: BackendId) => void
}) {
  return (
    <div
      role="radiogroup"
      aria-label="Ranking kernel"
      className="inline-flex rounded-sm border border-hairline p-0.5"
    >
      {RANKING_BACKENDS.map((id) => {
        const active = id === backend
        return (
          <button
            key={id}
            type="button"
            role="radio"
            aria-checked={active}
            onClick={() => onChange(id)}
            className={
              'rounded-[3px] px-2.5 py-1 text-[11px] transition-colors ' +
              'focus-visible:outline-2 focus-visible:outline-offset-1 ' +
              'focus-visible:outline-accent ' +
              (active
                ? 'bg-surface-2 text-ink-1'
                : 'text-ink-3 hover:text-ink-2')
            }
          >
            {LABEL[id]}
          </button>
        )
      })}
    </div>
  )
}
