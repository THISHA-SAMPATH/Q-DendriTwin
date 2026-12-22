import { Box } from 'lucide-react'

import { EmptyState } from '@/components/ui/EmptyState'
import { Panel } from '@/components/ui/Panel'
import { RENDER_BUDGET } from '@/design/tokens'

export function TwinPanel() {
  return (
    <Panel
      label="Bio-Digital Twin"
      hint={`Pseudo-volume · ≤ ${RENDER_BUDGET.maxTriangles.toLocaleString('en-GB')} triangles`}
    >
      <EmptyState
        icon={Box}
        title="No geometry to render"
        body={
          <>
            A segmented lesion mask becomes an extruded pseudo-volume and a
            decimated mesh. The geometry is <strong>illustrative</strong>, not
            anatomy: a single 2D ultrasound slice does not establish
            three-dimensional structure, and any stiffness overlay is{' '}
            <strong>synthetic</strong>, since B-mode carries no elastography.
          </>
        }
        pending="Awaiting Milestone 6 — 3D bio-digital twin"
      />
    </Panel>
  )
}
