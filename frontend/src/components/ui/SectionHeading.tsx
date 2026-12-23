/**
 * A panel's internal section label.
 *
 * An `h3` because panels sit under the page `h1` and their own `h2`, so this
 * keeps the document outline walkable; the small-caps treatment is styling, not
 * structure.
 */
export function SectionHeading({ children }: { children: string }) {
  return (
    <h3 className="qdt-label m-0 border-b border-hairline pb-1 text-[10px]">
      {children}
    </h3>
  )
}
