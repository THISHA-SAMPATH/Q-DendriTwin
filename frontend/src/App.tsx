import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { lazy, Suspense } from 'react'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'

import { Skeleton } from '@/components/ui/Skeleton'
import { CommandCentre } from '@/app/CommandCentre'

// The design reference is the only route that renders sample values, and every
// one of them is explicitly labelled. It is loaded lazily so it never costs the
// operational route anything.
const DesignReference = lazy(() =>
  import('@/app/DesignReference').then((m) => ({ default: m.DesignReference })),
)

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      // This machine has 3.69 GB of RAM. Keep cached payloads short-lived.
      staleTime: 30_000,
      gcTime: 120_000,
      retry: 1,
      refetchOnWindowFocus: false,
    },
  },
})

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<CommandCentre />} />
          <Route
            path="/design"
            element={
              <Suspense fallback={<Skeleton className="m-4 h-64" />}>
                <DesignReference />
              </Suspense>
            }
          />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </QueryClientProvider>
  )
}
