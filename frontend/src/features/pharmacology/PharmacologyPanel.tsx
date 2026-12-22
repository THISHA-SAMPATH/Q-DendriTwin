import { FlaskConical } from 'lucide-react'

import { EmptyState } from '@/components/ui/EmptyState'
import { Panel } from '@/components/ui/Panel'

export function PharmacologyPanel() {
  return (
    <Panel
      label="Molecular Screening"
      hint="Quantum kernel vs classical RBF"
    >
      <EmptyState
        icon={FlaskConical}
        title="No screening run"
        body={
          <>
            Candidates will be ranked with both a quantum kernel and a classical
            RBF kernel on identical folds, each reported with a confidence
            interval. No quantum advantage is claimed: at 6–8 qubits the circuits
            are exactly classically simulable. A ranking is not efficacy.
          </>
        }
        pending="Awaiting Milestone 5 — prediction task not yet chosen"
      />
    </Panel>
  )
}
