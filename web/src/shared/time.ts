import { useEffect, useState } from 'react'

import { catalog } from '@/shared/i18n'

const t = catalog({
	uz: {
		hours: { other: '{count} soat' },
		minutes: { other: '{count} daqiqa' },
		seconds: { other: '{count} soniya' },
		hoursMinutes: '{hours} {minutes}',
	},
	ru: {
		hours: {
			one: '{count} час',
			few: '{count} часа',
			many: '{count} часов',
			other: '{count} часа',
		},
		minutes: {
			one: '{count} минута',
			few: '{count} минуты',
			many: '{count} минут',
			other: '{count} минуты',
		},
		seconds: {
			one: '{count} секунда',
			few: '{count} секунды',
			many: '{count} секунд',
			other: '{count} секунды',
		},
		hoursMinutes: '{hours} {minutes}',
	},
})

// Seconds left until the deadline, counted from the server's `now` on the monotonic
// performance.now(), because the phone's own clock may be wrong.
export function useSecondsLeft(deadline: string, serverNow: string): number {
	const total = (Date.parse(deadline) - Date.parse(serverNow)) / 1000
	const [left, setLeft] = useState(() => Math.max(0, Math.ceil(total)))
	const [counted, setCounted] = useState(serverNow)
	if (counted !== serverNow) {
		setCounted(serverNow)
		setLeft(Math.max(0, Math.ceil(total)))
	}
	useEffect(() => {
		const start = performance.now()
		const timer = setInterval(() => {
			const passed = (performance.now() - start) / 1000
			setLeft(Math.max(0, Math.ceil(total - passed)))
		}, 250)
		return () => clearInterval(timer)
	}, [total])
	return left
}

export function formatClock(seconds: number): string {
	const h = Math.floor(seconds / 3600)
	const m = Math.floor((seconds % 3600) / 60)
	const s = String(seconds % 60).padStart(2, '0')
	return h > 0 ? `${h}:${String(m).padStart(2, '0')}:${s}` : `${m}:${s}`
}

const UZBEK_MONTHS = [
	'yanvar',
	'fevral',
	'mart',
	'aprel',
	'may',
	'iyun',
	'iyul',
	'avgust',
	'sentabr',
	'oktabr',
	'noyabr',
	'dekabr',
]

export function formatDay(moment: string, locale: string): string {
	const date = new Date(moment)
	if (locale === 'uz') {
		// Browsers often lack Uzbek month names and print "M12 11" instead.
		const parts = new Intl.DateTimeFormat('en', {
			timeZone: 'Asia/Tashkent',
			day: 'numeric',
			month: 'numeric',
		}).formatToParts(date)
		const part = (type: string) =>
			Number(parts.find(p => p.type === type)?.value)
		return `${part('day')}-${UZBEK_MONTHS[part('month') - 1]}`
	}
	return new Intl.DateTimeFormat(locale, {
		timeZone: 'Asia/Tashkent',
		day: 'numeric',
		month: 'long',
	}).format(date)
}

export function formatDuration(seconds: number): string {
	const h = Math.floor(seconds / 3600)
	const m = Math.floor((seconds % 3600) / 60)
	if (h > 0 && m > 0)
		return t('hoursMinutes', {
			hours: t('hours', { count: h }),
			minutes: t('minutes', { count: m }),
		})
	if (h > 0) return t('hours', { count: h })
	if (m > 0) return t('minutes', { count: m })
	return t('seconds', { count: seconds })
}
