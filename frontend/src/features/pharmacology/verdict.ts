import { ARMS, type Benchmark } from './schemas'

export interface ArmVerdict {
  /** How many training sizes the quantum arm was beaten at, by every control. */
  lostAt: number
  /** How many training sizes the benchmark covers. */
  sizes: number
  /** Shortfall against the best control at the smallest training set. */
  gapAtSmallest: number
  smallest: number
  /** Shortfall against the best control at the largest training set. */
  gapAtLargest: number
  largest: number
}

/**
 * What the served means say about the arm under test.
 *
 * A direct read of the numbers the API returned — a comparison of values, not a
 * re-derivation of statistics. The paired t statistics behind the claim live in
 * `experiments/results/m5_kernels.json` and `docs/EXPERIMENTS.md`; this panel
 * does not restate them, because a figure the API has not sent is a figure the
 * panel must not invent.
 *
 * It reports the gap at each END of the training ladder rather than the single
 * worst gap, which is a deliberate correction: the worst shortfall against the
 * best control actually falls at 100 training compounds, not at 50, so a panel
 * claiming "worst at the smallest set" would have been wrong on this very data.
 * What the measurement does support is that the deficit *shrinks* as data grows
 * — the opposite of the small-data advantage the blueprint expected — and the
 * two endpoints of the ladder are the honest way to show it.
 */
export function armVerdict(benchmark: Benchmark): ArmVerdict {
  const controls = ARMS.filter((arm) => arm.id !== 'quantum').map((arm) => arm.id)

  const gapAt = (nTrain: number): number => {
    const point = benchmark.points.find((p) => p.nTrain === nTrain)
    const quantum = point?.arms.find((a) => a.arm === 'quantum')?.meanRocAuc.value
    if (point === undefined || quantum === undefined || quantum === null) return 0
    const scores = controls
      .map((id) => point.arms.find((a) => a.arm === id)?.meanRocAuc.value)
      .filter((v): v is number => v !== undefined && v !== null)
    return scores.length === 0 ? 0 : Math.max(...scores) - quantum
  }

  let lostAt = 0
  for (const point of benchmark.points) {
    const quantum = point.arms.find((a) => a.arm === 'quantum')?.meanRocAuc.value
    if (quantum === undefined || quantum === null) continue
    const scores = controls
      .map((id) => point.arms.find((a) => a.arm === id)?.meanRocAuc.value)
      .filter((v): v is number => v !== undefined && v !== null)
    if (scores.length > 0 && scores.every((score) => score > quantum)) lostAt += 1
  }

  const sizes = benchmark.points.map((p) => p.nTrain)
  const smallest = sizes.length > 0 ? Math.min(...sizes) : 0
  const largest = sizes.length > 0 ? Math.max(...sizes) : 0

  return {
    lostAt,
    sizes: benchmark.points.length,
    gapAtSmallest: gapAt(smallest),
    smallest,
    gapAtLargest: gapAt(largest),
    largest,
  }
}
