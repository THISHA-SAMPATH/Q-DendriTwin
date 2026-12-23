/**
 * Data access for the diagnostics panel.
 *
 * A mutation, not a query: analysing a scan is an action the user takes with a
 * file they chose, it is not idempotent in intent, and it must never fire on
 * mount or on a window refocus.
 */

import { useMutation } from '@tanstack/react-query'

import { apiPostFile } from '@/lib/api'

import { analysisEnvelope } from './schemas'

export function useAnalyse() {
  return useMutation({
    mutationKey: ['diagnostics', 'analyse'],
    mutationFn: (file: File) =>
      apiPostFile('/api/diagnostics/analyse', analysisEnvelope, file),
  })
}
