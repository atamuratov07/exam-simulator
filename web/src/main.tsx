import '@fontsource-variable/onest'
import '@fontsource-variable/source-serif-4'
import * as Sentry from '@sentry/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'

import { App } from './App'
import './index.css'
import { detectLanguage, setLanguage } from './shared/i18n'
import { startTelegram } from './shared/telegram'

if (import.meta.env.VITE_SENTRY_DSN) {
	Sentry.init({
		dsn: import.meta.env.VITE_SENTRY_DSN,
		release: import.meta.env.VITE_RELEASE || undefined,
		environment: import.meta.env.MODE,
		// The page's URL carries Telegram's signed login data in its hash.
		dataCollection: {
			userInfo: false,
			cookies: false,
			httpHeaders: { request: { allow: ['User-Agent'] } },
			httpBodies: [],
			urlQueryParams: false,
		},
	})
}

const launch = startTelegram()
Sentry.setTags({
	platform: launch.platform,
	telegram: launch.insideTelegram ? launch.version : undefined,
})
setLanguage(detectLanguage(launch.languageCode))

createRoot(document.getElementById('root')!, {
	onUncaughtError: Sentry.reactErrorHandler(),
	onCaughtError: Sentry.reactErrorHandler(),
	onRecoverableError: Sentry.reactErrorHandler(),
}).render(
	<StrictMode>
		<QueryClientProvider client={new QueryClient()}>
			<App launch={launch} />
		</QueryClientProvider>
	</StrictMode>,
)
