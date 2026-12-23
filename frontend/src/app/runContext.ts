import { createContext, useContext } from 'react'

import type { RunMeta } from '@/types/provenance'

/**
 * The context object and its hook, kept apart from the provider component.
 *
 * Same reason as `components/ui/buttonVariants.ts`: a module that exports both
 * a component and a non-component breaks React Fast Refresh, so the provider
 * lives in RunProvider.tsx and everything non-component lives here.
 */
export interface RunContextValue {
  run: RunMeta | null
  publishRun: (run: RunMeta) => void
}

export const RunContext = createContext<RunContextValue | null>(null)

export function useRun(): RunContextValue {
  const value = useContext(RunContext)
  if (!value) throw new Error('useRun must be used inside a RunProvider')
  return value
}
