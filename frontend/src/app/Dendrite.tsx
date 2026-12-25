/**
 * The hero figure: one dendritic neuron, drawn as the model actually computes.
 *
 * This is a DIAGRAM, not a measurement, and it is captioned as one. It shows
 * the arrangement the platform is named for and that `backend/app/dendritic/`
 * implements: synapses gate, each branch takes the product of its own synapses
 * (a soft AND), and the soma sums the branches (a soft OR) and thresholds.
 *
 * The animation carries that meaning rather than decorating it. A branch only
 * conducts once all four of its synapses are lit, which is what a product of
 * gated inputs does -- one closed synapse takes the whole branch to zero. The
 * soma fires after the branches, never before.
 *
 * It is also the one animated thing on the page. `pathLength="100"` normalises
 * every branch so a single dash length drives all three from CSS.
 */

const BRANCHES = [
  { x: 70, synapses: [22, 54, 86, 118], delay: '0s' },
  { x: 210, synapses: [162, 194, 226, 258], delay: '0.18s' },
  { x: 350, synapses: [302, 334, 366, 398], delay: '0.36s' },
]

const SOMA = { x: 210, y: 64 }
const BRANCH_Y = 236
const SYNAPSE_Y = 392

export function Dendrite() {
  return (
    <svg
      className="dendrite"
      viewBox="0 0 420 440"
      role="img"
      aria-label={
        'A diagram of one dendritic neuron. Twelve synapses feed three ' +
        'branches, four each. Each branch takes the product of its own four ' +
        'synapses, so it conducts only when all four are open. The soma sums ' +
        'the three branches and thresholds the result.'
      }
    >
      {BRANCHES.map((branch) => (
        <g key={branch.x}>
          {/* Synapse to branch node: static, thin. These are the inputs. */}
          {branch.synapses.map((x) => (
            <path
              key={x}
              d={`M ${x} ${SYNAPSE_Y} C ${x} ${SYNAPSE_Y - 44}, ${branch.x} ${BRANCH_Y + 46}, ${branch.x} ${BRANCH_Y}`}
              fill="none"
              stroke="#a7b7ba"
              strokeWidth="1.25"
            />
          ))}

          {/* Branch to soma: charges once the synapses are lit. */}
          <path
            pathLength="100"
            className="branch-charge"
            style={{ ['--len' as string]: '100', animationDelay: branch.delay }}
            d={`M ${branch.x} ${BRANCH_Y} C ${branch.x} ${BRANCH_Y - 70}, ${SOMA.x} ${SOMA.y + 92}, ${SOMA.x} ${SOMA.y + 26}`}
            fill="none"
            stroke="#0f4c5c"
            strokeWidth="2.25"
            strokeLinecap="round"
          />

          {/* The branch node itself. */}
          <circle cx={branch.x} cy={BRANCH_Y} r="7" fill="#0f4c5c" />

          {branch.synapses.map((x, index) => (
            <circle
              key={x}
              className="synapse-pulse"
              style={{ animationDelay: `${index * 0.07 + Number.parseFloat(branch.delay)}s` }}
              cx={x}
              cy={SYNAPSE_Y}
              r="5"
              fill="#0f4c5c"
            />
          ))}
        </g>
      ))}

      {/* The soma. Fires last. */}
      <circle cx={SOMA.x} cy={SOMA.y} r="27" fill="none" stroke="#0f4c5c" strokeWidth="1.5" />
      <circle className="soma-fire" cx={SOMA.x} cy={SOMA.y} r="19" fill="#0f4c5c" />
    </svg>
  )
}
