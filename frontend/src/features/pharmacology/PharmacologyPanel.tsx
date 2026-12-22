import { FlaskConical } from 'lucide-react'

import { EmptyState } from '@/components/ui/EmptyState'
import { Panel } from '@/components/ui/Panel'

export function PharmacologyPanel() {
  return (
    <Panel
      label="Molecular Screening"
      hint="Quantum kernel vs classical controls"
    >
      <EmptyState
        icon={FlaskConical}
        title="No screening run"
        body={
          <>
            Candidates are ranked on BACE-1 inhibition by a quantum kernel and
            by three classical controls on identical folds, each with a
            confidence interval. Measured over eight splits, the quantum kernel
            lost every paired comparison — no advantage is claimed, and at six
            qubits the circuits are exactly classically simulable. A ranking is
            not efficacy.
          </>
        }
        pending="Awaiting panel wiring — results are served at /api/screening"
      />
    </Panel>
  )
}
