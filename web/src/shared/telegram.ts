import {
	backButton,
	closingBehavior,
	hapticFeedback,
	init,
	isTMA,
	miniApp,
	mockTelegramEnv,
	openTelegramLink,
	retrieveLaunchParams,
	retrieveRawInitData,
	swipeBehavior,
	themeParams,
	viewport,
} from '@tma.js/sdk'
import type { ThemeParamsType } from '@tma.js/sdk'
import { useSyncExternalStore } from 'react'

export type Launch =
	| {
			insideTelegram: true
			initData: string
			platform: string
			version: string
			languageCode?: string
	  }
	| { insideTelegram: false; platform: 'browser'; languageCode?: string }

// The mock keeps its launch parameters in sessionStorage, so after a reload isTMA() is
// true in a plain browser too. This flag remembers that the tab was mocked.
const MOCKED = 'telegram-env-mocked'

// The app has its own palette; Telegram's theme only decides between light and dark.
const LIGHT: ThemeParamsType = { bg_color: '#ffffff', text_color: '#000000' }
const DARK: ThemeParamsType = { bg_color: '#000000', text_color: '#ffffff' }

let insideTelegram = false

export function startTelegram(): Launch {
	insideTelegram = isTMA() && sessionStorage.getItem(MOCKED) === null
	if (!insideTelegram) {
		sessionStorage.setItem(MOCKED, '1')
		const dark = matchMedia('(prefers-color-scheme: dark)').matches
		mockTelegramEnv({
			launchParams: {
				tgWebAppPlatform: 'web',
				tgWebAppVersion: '8.0',
				tgWebAppThemeParams: dark ? DARK : LIGHT,
			},
		})
	}

	init()
	miniApp.mount.ifAvailable()
	themeParams.mount.ifAvailable()
	backButton.mount.ifAvailable()
	swipeBehavior.mount.ifAvailable()
	closingBehavior.mount.ifAvailable()
	followDarkTheme()

	if (!insideTelegram) {
		return {
			insideTelegram: false,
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
		insideTelegram: true,
		initData: retrieveRawInitData() ?? '',
		platform: params.tgWebAppPlatform,
		version: params.tgWebAppVersion,
		languageCode: params.tgWebAppData?.user?.language_code,
	}
}

function followDarkTheme(): void {
	const apply = () => {
		document.documentElement.classList.toggle('dark', themeParams.isDark())
		const background = getComputedStyle(document.documentElement)
			.getPropertyValue('--background')
			.trim()
		miniApp.setHeaderColor.ifAvailable(background)
		miniApp.setBgColor.ifAvailable(background)
		miniApp.setBottomBarColor.ifAvailable(background)
	}
	apply()
	themeParams.isDark.sub(apply)
}

export function useDarkTheme(): boolean {
	return useSyncExternalStore(
		onChange => themeParams.isDark.sub(onChange),
		() => themeParams.isDark(),
	)
}

export function hasTelegramBackButton(): boolean {
	return insideTelegram
}

export function showBackButton(visible: boolean): void {
	if (visible) backButton.show.ifAvailable()
	else backButton.hide.ifAvailable()
}

export function onBackButton(listener: () => void): () => void {
	const subscribed = backButton.onClick.ifAvailable(listener)
	return subscribed.ok ? subscribed.data : () => {}
}

export function openInTelegram(url: string): void {
	if (insideTelegram) openTelegramLink.ifAvailable(url)
	else window.open(url, '_blank', 'noopener')
}

export function guardExam(on: boolean): void {
	if (on) {
		swipeBehavior.disableVertical.ifAvailable()
		closingBehavior.enableConfirmation.ifAvailable()
	} else {
		swipeBehavior.enableVertical.ifAvailable()
		closingBehavior.disableConfirmation.ifAvailable()
	}
}

export const haptic = {
	select: () => void hapticFeedback.selectionChanged.ifAvailable(),
	warning: () =>
		void hapticFeedback.notificationOccurred.ifAvailable('warning'),
	success: () =>
		void hapticFeedback.notificationOccurred.ifAvailable('success'),
}
