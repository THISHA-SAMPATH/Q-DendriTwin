import { Check, Minus } from 'lucide-react'

import { asPercent } from '@/types/quantity'

import type { Analysis } from './schemas'

/**
 * The Boolean rules, each marked with whether it actually fired.
 *
 * The engine returns its highest-ranked rule when nothing fires, so a list
 * without this distinction would present a default as the reason for a result.
 * The benign fixture is exactly that case: a confident classification with no
 * rule behind it.
 *
 * The capped fidelity is shown with the rules rather than in a footnote,
 * because 0.44 means these four-literal rules reproduce fewer than half the
 * network's decisions. Rules that explain a minority of cases, presented as
 * "the explanation", would be the explainability equivalent of a fabricated
 * result.
 */
export function RuleList({ analysis }: { analysis: Analysis }) {
  const { rules, anyRuleFired, cohort } = analysis

  if (rules.length === 0) return null

  return (
    <div className="flex flex-col gap-2">
      {!anyRuleFired ? (
        <p
          role="status"
          className="m-0 rounded-sm border border-hairline bg-surface-2 p-2 text-[11px] leading-relaxed text-ink-2"
        >
          <strong className="font-semibold text-ink-1">No rule fires for this case.</strong>{' '}
          The rule below is the model&rsquo;s highest-ranked one, shown as context. It is
          not the reason for this result, and nothing here explains why the
          network decided what it did.
        </p>
      ) : null}

      <ul className="m-0 flex list-none flex-col gap-1.5 p-0">
        {rules.map((rule) => (
          <li
            key={rule.expression}
            data-testid="rule"
            className="flex gap-2 rounded-sm border border-hairline p-2"
          >
            <span
              className={
                'mt-0.5 shrink-0 ' + (rule.fired ? 'text-good' : 'text-ink-3')
              }
              title={rule.fired ? 'Fires for this case' : 'Does not fire for this case'}
            >
              {rule.fired ? (
                <Check aria-hidden className="size-3" />
              ) : (
                <Minus aria-hidden className="size-3" />
              )}
            </span>
            <div className="min-w-0 flex-1">
              <code className="block break-words font-mono text-[11px] leading-relaxed text-ink-1">
                {rule.expression}
              </code>
              <p className="m-0 mt-1 text-[10px] text-ink-3">
                <span className={rule.fired ? 'text-good' : 'text-ink-3'}>
                  {rule.fired ? 'fires' : 'does not fire'}
                </span>
                {' · '}support {asPercent(rule.support, 0)}
                {' · '}agreement with the network {asPercent(rule.fidelity, 0)}
              </p>
            </div>
          </li>
        ))}
      </ul>

      <p className="m-0 text-[11px] leading-relaxed text-ink-3">
        Across held-out data these four-literal rules reproduce{' '}
        <span className="qdt-num text-ink-2">{asPercent(cohort.ruleFidelityCapped, 0)}</span>{' '}
        of the network&rsquo;s decisions. They are a readable approximation, not
        the model.
      </p>
    </div>
  )
}
