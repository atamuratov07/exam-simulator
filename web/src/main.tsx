import '@fontsource-variable/onest'
import '@fontsource-variable/source-serif-4'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'

import { App } from './App'
import './index.css'
import { language, setLanguage } from './shared/i18n'
import { startTelegram } from './shared/telegram'

const launch = startTelegram()
setLanguage(launch.languageCode)
document.documentElement.lang = language()

createRoot(document.getElementById('root')!).render(
	<StrictMode>
		<QueryClientProvider client={new QueryClient()}>
			<App launch={launch} />
		</QueryClientProvider>
	</StrictMode>,
)
