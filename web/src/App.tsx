import { LoginFailed } from './features/auth/LoginFailed'
import { useSession } from './features/auth/useSession'
import { HomeScreen } from './features/home/HomeScreen'
import type { Launch } from './shared/telegram'

export function App({ launch }: { launch: Launch }) {
	const session = useSession(launch)

	if (session.isPending) return null
	if (session.isError)
		return <LoginFailed onRetry={() => void session.refetch()} />
	return <HomeScreen firstName={session.data.first_name} />
}
