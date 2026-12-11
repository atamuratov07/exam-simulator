import { setUser } from '@sentry/react'
import { useQuery } from '@tanstack/react-query'

import type { components } from '@/api/schema'
import { ApiError, client, data, setToken } from '@/shared/api'
import { setLanguage } from '@/shared/i18n'
import type { Launch } from '@/shared/telegram'

export type Me = components['schemas']['MeOut']

async function logIn(launch: Launch): Promise<Me> {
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
	const me = await data(client.GET('/api/me'))
	setUser({ id: me.id })
	if (me.language !== null) setLanguage(me.language)
	return me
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
