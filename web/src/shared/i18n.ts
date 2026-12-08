export type Language = 'uz' | 'ru'

type Params = Record<string, string | number>

let current: Language = 'uz'

export function setLanguage(languageCode: string | undefined): void {
	current = languageCode?.toLowerCase().startsWith('ru') ? 'ru' : 'uz'
}

export function language(): Language {
	return current
}

// A feature passes both catalogs; typing `ru` as `typeof uz` makes a missing key a type error.
export function catalog<K extends string>(strings: {
	uz: Record<K, string>
	ru: Record<K, string>
}) {
	return (key: K, params: Params = {}): string =>
		strings[current][key].replace(/\{(\w+)\}/g, (match, name: string) =>
			name in params ? String(params[name]) : match,
		)
}
