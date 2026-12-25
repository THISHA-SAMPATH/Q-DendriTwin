import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { lazy, Suspense } from 'react'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'

import { Skeleton } from '@/components/ui/Skeleton'
import { Landing } from '@/app/Landing'

// The overview page is the entry point and is almost entirely text, while the
// instrument pulls in three.js and ECharts. Loading them eagerly would make a
// reader download the whole workspace to read a page about it -- on the 3.69 GB
// machine this project is built for, over whatever connection they have. The
// instrument is split out so the overview route carries none of it.
const CommandCentre = lazy(() =>
  import('@/app/CommandCentre').then((m) => ({ default: m.CommandCentre })),
)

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
          {/* The overview page is the entry point; the instrument has its own
              route so a reader arrives at what the project is before they
              arrive at a dashboard they have no frame for. */}
          <Route path="/" element={<Landing />} />
          <Route
            path="/command"
            element={
              <Suspense fallback={<Skeleton className="m-4 h-64" />}>
                <CommandCentre />
              </Suspense>
            }
          />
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
