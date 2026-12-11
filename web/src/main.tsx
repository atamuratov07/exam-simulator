import '@fontsource-variable/onest'
import '@fontsource-variable/source-serif-4'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'

import { App } from './App'
import './index.css'
import { detectLanguage, setLanguage } from './shared/i18n'
import { startTelegram } from './shared/telegram'

const launch = startTelegram()
setLanguage(detectLanguage(launch.languageCode))

createRoot(document.getElementById('root')!).render(
	<StrictMode>
		<QueryClientProvider client={new QueryClient()}>
			<App launch={launch} />
		</QueryClientProvider>
	</StrictMode>,
)
