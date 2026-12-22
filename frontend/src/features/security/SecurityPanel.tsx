import { Shield } from 'lucide-react'

import { EmptyState } from '@/components/ui/EmptyState'
import { Panel } from '@/components/ui/Panel'
import { StatusPill } from '@/components/ui/StatusPill'

export function SecurityPanel() {
  return (
    <Panel
      label="Security"
      hint="Simulated decoy-state BB84 · federated clients"
      actions={<StatusPill status="unknown">No session</StatusPill>}
    >
      <EmptyState
        icon={Shield}
        title="No federated round in progress"
        body={
          <>
            This panel will show QBER with its threshold band, decoy-state
            statistics, the estimated secure key rate and per-client status.
            Rounds abort when the estimated key rate is non-positive. Every value
            here will be labelled <strong>simulated</strong>: there is no quantum
            channel and no real cryptographic security.
          </>
        }
        pending="Awaiting Milestone 4 — Federated learning and simulated QKD"
      />
    </Panel>
  )
}
