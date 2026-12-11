import { RouterProvider } from '@tanstack/react-router'

import { LoginFailed } from '@/features/auth/LoginFailed'
import { useSession } from '@/features/auth/useSession'
import { useLanguage } from '@/shared/i18n'
import { PageLoading } from '@/shared/Loading'
import type { Launch } from '@/shared/telegram'

import { router } from './router'

export function App({ launch }: { launch: Launch }) {
	const session = useSession(launch)
	const language = useLanguage()

	if (session.isPending) return <PageLoading />
	if (session.isError)
		return (
			<LoginFailed
				retrying={session.isFetching}
				onRetry={() => void session.refetch()}
			/>
		)
	return (
		<RouterProvider
			key={language}
			router={router}
			context={{ me: session.data }}
		/>
	)
}
