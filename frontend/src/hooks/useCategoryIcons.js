import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '../api'
import { useAuth } from '../auth'

const KEY = ['category-icons']

// The user's own category icons, as a lookup by name (case-insensitive). One request is
// shared by every badge on the page.
export function useCategoryIcons() {
  const { token } = useAuth() ?? {}
  const { data } = useQuery({
    queryKey: KEY,
    queryFn: () => api.categoryIcons(token),
    enabled: Boolean(token),
    staleTime: 5 * 60_000,
    select: (icons) => new Map(Object.entries(icons).map(([name, icon]) => [name.toLowerCase(), icon])),
  })
  return (name) => data?.get(String(name ?? '').toLowerCase()) ?? null
}

export function useSetCategoryIcon() {
  const { token } = useAuth()
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ name, icon }) => api.setCategoryIcon(token, name, icon),
    // Show the new icon at once; put the old one back if saving fails.
    onMutate: async ({ name, icon }) => {
      await queryClient.cancelQueries({ queryKey: KEY })
      const before = queryClient.getQueryData(KEY)
      queryClient.setQueryData(KEY, (icons = {}) => {
        const next = Object.fromEntries(Object.entries(icons).filter(([k]) => k.toLowerCase() !== name.toLowerCase()))
        return icon ? { ...next, [name]: icon } : next
      })
      return { before }
    },
    onError: (_error, _vars, context) => queryClient.setQueryData(KEY, context?.before),
    onSettled: () => queryClient.invalidateQueries({ queryKey: KEY }),
  })
}
