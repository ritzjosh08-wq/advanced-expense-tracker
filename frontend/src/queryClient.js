import { QueryClient } from '@tanstack/react-query'

// Cached data shows at once and refreshes in the background (stale-while-revalidate);
// identical requests made at the same time are sent once.
export const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 30_000,
      gcTime: 10 * 60_000,
      refetchOnWindowFocus: true,
      // Retry network hiccups once, but never "not signed in" or validation errors.
      retry: (count, error) => count < 1 && !(error?.status >= 400 && error?.status < 500),
    },
  },
})
