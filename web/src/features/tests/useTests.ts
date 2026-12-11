import { useQuery } from '@tanstack/react-query'

import type { components } from '@/api/schema'
import { client, data } from '@/shared/api'

export type TestSummary = components['schemas']['TestSummary']

export function useTests() {
	return useQuery({
		queryKey: ['tests'],
		queryFn: () => data(client.GET('/api/tests')),
	})
}
