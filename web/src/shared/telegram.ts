import {
	init,
	isTMA,
	miniApp,
	mockTelegramEnv,
	retrieveLaunchParams,
	retrieveRawInitData,
	themeParams,
	viewport,
} from '@tma.js/sdk'

export type Launch =
	| {
			insideTelegram: true
			initData: string
			platform: string
			languageCode?: string
	  }
	| { insideTelegram: false; platform: 'browser'; languageCode?: string }

// The mock keeps its launch parameters in sessionStorage, so after a reload isTMA() is
// true in a plain browser too. This flag remembers that the tab was mocked.
const MOCKED = 'telegram-env-mocked'

export function startTelegram(): Launch {
	const insideTelegram = isTMA() && sessionStorage.getItem(MOCKED) === null
	if (!insideTelegram) {
		sessionStorage.setItem(MOCKED, '1')
		mockTelegramEnv({
			launchParams: {
				tgWebAppPlatform: 'web',
				tgWebAppVersion: '8.0',
				tgWebAppThemeParams: {},
			},
		})
	}

	init()
	miniApp.mount.ifAvailable()
	themeParams.mount.ifAvailable()
	themeParams.bindCssVars.ifAvailable()

	if (!insideTelegram) {
		return {
			insideTelegram,
			platform: 'browser',
			languageCode: navigator.language,
		}
	}

	// Only expand: viewport.mount() waits for an answer from the client and can hold up
	// the start, and the page's height comes from CSS (100dvh) instead.
	viewport.expand.ifAvailable()
	miniApp.ready.ifAvailable()

	const params = retrieveLaunchParams()
	return {
		insideTelegram,
		initData: retrieveRawInitData() ?? '',
		platform: params.tgWebAppPlatform,
		languageCode: params.tgWebAppData?.user?.language_code,
	}
}
