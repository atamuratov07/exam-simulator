import { useSyncExternalStore } from 'react'

export type Language = 'uz' | 'ru'

type Params = Record<string, string | number>

let current: Language = 'uz'
const listeners = new Set<() => void>()

export function detectLanguage(languageCode: string | undefined): Language {
	return languageCode?.toLowerCase().startsWith('ru') ? 'ru' : 'uz'
}

export function setLanguage(value: Language): void {
	current = value
	document.documentElement.lang = value
	for (const listener of listeners) listener()
}

export function language(): Language {
	return current
}

export function useLanguage(): Language {
	return useSyncExternalStore(onChange => {
		listeners.add(onChange)
		return () => listeners.delete(onChange)
	}, language)
}

// `other` is the only plural form every language has.
type Plural = { other: string } & Partial<Record<Intl.LDMLPluralRule, string>>

export function catalog<K extends string>(strings: {
	uz: Record<K, string | Plural>
	ru: Record<K, string | Plural>
}) {
	return (key: K, params: Params = {}): string => {
		const message = strings[current][key]
		const text =
			typeof message === 'string'
				? message
				: (message[
						new Intl.PluralRules(current).select(Number(params.count))
					] ?? message.other)
		return text.replace(/\{(\w+)\}/g, (match, name: string) =>
			name in params ? String(params[name]) : match,
		)
	}
}
