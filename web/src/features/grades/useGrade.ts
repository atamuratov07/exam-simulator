import { useQuery } from '@tanstack/react-query'

import type { components } from '@/api/schema'
import { client, data } from '@/shared/api'

export type Grade = components['schemas']['Grade']
export type Graded = components['schemas']['Graded']

export function useGrade(attemptId: number) {
	return useQuery({
		queryKey: ['grade', attemptId],
		queryFn: () =>
			data(
				client.GET('/api/attempts/{attempt_id}/grade', {
					params: { path: { attempt_id: attemptId } },
				}),
			),
	})
}
