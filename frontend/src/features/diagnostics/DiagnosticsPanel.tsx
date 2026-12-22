import { ScanLine } from 'lucide-react'

import { EmptyState } from '@/components/ui/EmptyState'
import { Panel } from '@/components/ui/Panel'

export function DiagnosticsPanel() {
  return (
    <Panel label="Diagnostics" hint="Segmentation · classification · rules">
      <EmptyState
        icon={ScanLine}
        title="No scan loaded"
        body={
          <>
            Upload an ultrasound image to produce a lesion mask, a classification
            and the extracted Boolean decision rules. Inference runs on CPU via
            ONNX Runtime.
          </>
        }
        pending="Awaiting Milestone 3 — Dendritic Edge AI"
      />
    </Panel>
  )
}
