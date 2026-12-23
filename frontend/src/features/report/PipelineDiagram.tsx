import type { PipelineLink } from './schemas'

/**
 * The blueprint's pipeline, drawn as it actually is.
 *
 * This component exists because of what the Command Centre looks like without
 * it. Four panels sit side by side, each honest about its own results, and the
 * arrangement alone implies a chain: a frame goes in on the left and compounds
 * come out on the right. Three of the four arrows in that chain do not exist.
 *
 * So the arrows are drawn, and the ones that are not real are drawn as not
 * real — dashed, muted, and labelled with the reason. Rendering only the single
 * real arrow would be accurate and useless: a reader who has seen the blueprint
 * would assume the rest were merely undrawn.
 *
 * Status is never carried by colour alone. A severed link is dashed, is
 * captioned "no link", and states its reason in text.
 */

const MODULE_LABELS: Record<string, string> = {
  dendritic_edge_ai: 'Dendritic Edge AI',
  federated_qkd: 'Federated learning & QKD',
  molecular_screener: 'Molecular screener',
  bio_digital_twin: 'Bio-digital twin',
}

function label(name: string): string {
  return MODULE_LABELS[name] ?? name
}

function LinkRow({ link }: { link: PipelineLink }) {
  const connected = link.status === 'connected'

  return (
    <li className="grid grid-cols-[1fr_auto] items-start gap-x-4 gap-y-1 py-3 sm:grid-cols-[minmax(0,20rem)_1fr]">
      <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
        <span className="text-xs font-medium text-ink-1">{label(link.source)}</span>
        <span
          aria-hidden
          className={
            connected
              ? 'h-px w-8 shrink-0 bg-accent'
              : 'h-px w-8 shrink-0 border-t border-dashed border-ink-3 bg-transparent'
          }
        />
        <span className="text-xs font-medium text-ink-1">{label(link.target)}</span>
      </div>

      <div className="col-span-full flex flex-col gap-1 sm:col-span-1 sm:col-start-2 sm:row-start-1">
        <span
          className={`qdt-label w-fit text-[10px] ${connected ? 'text-accent' : 'text-ink-3'}`}
        >
          {connected ? 'Connected' : 'No link'}
        </span>
        <p className="text-[11px] leading-relaxed text-ink-2">{link.detail}</p>
      </div>
    </li>
  )
}

export function PipelineDiagram({
  links,
  note,
}: {
  links: PipelineLink[]
  note: string
}) {
  const real = links.filter((l) => l.status === 'connected').length

  return (
    <section aria-labelledby="pipeline-heading" className="flex flex-col gap-3">
      <div className="flex flex-col gap-1">
        <h3 id="pipeline-heading" className="qdt-label text-[11px]">
          Module links
        </h3>
        <p className="text-[11px] leading-relaxed text-ink-2">{note}</p>
      </div>

      <ul className="divide-y divide-line-1 border-y border-line-1">
        {links.map((link) => (
          <LinkRow key={`${link.source}-${link.target}`} link={link} />
        ))}
      </ul>

      <p className="text-[10px] text-ink-3">
        {real} of {links.length} links in the blueprint&rsquo;s diagram are implemented. The
        others are not unfinished wiring — each entry says what the relationship
        actually is.
      </p>
    </section>
  )
}
