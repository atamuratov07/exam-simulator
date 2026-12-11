import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import type { components } from '@/api/schema'
import { client, data } from '@/shared/api'

export type OpenAttempt = components['schemas']['OpenAttempt']
export type SubmittedAttempt = components['schemas']['SubmittedAttempt']

export function useAttempts() {
	return useQuery({
		queryKey: ['attempts'],
		queryFn: () => data(client.GET('/api/attempts')),
	})
}

export type AttemptOut = components['schemas']['AttemptOut']

export function useAttempt(attemptId: number) {
	return useQuery({
		queryKey: ['attempt', attemptId],
		queryFn: () =>
			data(
				client.GET('/api/attempts/{attempt_id}', {
					params: { path: { attempt_id: attemptId } },
				}),
			),
		// A suspended WebView may stop the clock, so coming back reloads the deadline.
		refetchOnWindowFocus: 'always',
	})
}

export function useReview(attemptId: number) {
	return useQuery({
		queryKey: ['review', attemptId],
		queryFn: () =>
			data(
				client.GET('/api/attempts/{attempt_id}/review', {
					params: { path: { attempt_id: attemptId } },
				}),
			),
		staleTime: Infinity,
	})
}

// Results celebrate once, when the student arrives from submitting, never after a reload.
export const justSubmitted = new Set<number>()

export function useDiscard() {
	const queryClient = useQueryClient()
	return useMutation({
		mutationFn: (attemptId: number) =>
			data(
				client.DELETE('/api/attempts/{attempt_id}', {
					params: { path: { attempt_id: attemptId } },
				}),
			),
		onSettled: () =>
			queryClient.invalidateQueries({ queryKey: ['attempts'] }),
	})
}
