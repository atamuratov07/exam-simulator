import { useQuery } from '@tanstack/react-query'

import { ApiError, client, data, setToken } from '../../shared/api'
import type { Launch } from '../../shared/telegram'

async function logIn(launch: Launch) {
	const session = await data(
		launch.insideTelegram
			? client.POST('/api/auth/telegram', {
					body: { init_data: launch.initData, platform: launch.platform },
				})
			: client.POST('/api/auth/dev', {
					body: { platform: launch.platform },
				}),
	)
	setToken(session.token)
	return data(client.GET('/api/me'))
}

export function useSession(launch: Launch) {
	return useQuery({
		queryKey: ['session'],
		queryFn: () => logIn(launch),
		staleTime: Infinity,
		// A rejected login won't pass on a second try; a network or server error might.
		retry: (failures, error) =>
			failures < 1 && !(error instanceof ApiError && error.status < 500),
	})
}
