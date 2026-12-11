import { useEffect, useEffectEvent } from 'react'

export type Keys = {
	previous?: () => void
	next?: () => void
	pick?: (index: number) => void
	flag?: () => void
}

export function useKeys(keys: Keys): void {
	const onKey = useEffectEvent((event: KeyboardEvent) => {
		if (
			event.ctrlKey ||
			event.altKey ||
			event.metaKey ||
			event.defaultPrevented
		)
			return
		if (
			event.target instanceof Element &&
			event.target.closest('input, textarea, select, [role="dialog"]')
		)
			return
		const digit = /^(?:Digit|Numpad)([1-9])$/.exec(event.code)
		const action =
			event.key === 'ArrowLeft'
				? keys.previous
				: event.key === 'ArrowRight'
					? keys.next
					: event.code === 'KeyF'
						? keys.flag
						: digit && keys.pick
							? () => keys.pick?.(Number(digit[1]) - 1)
							: undefined
		if (!action) return
		event.preventDefault()
		action()
	})
	useEffect(() => {
		const listener = (event: KeyboardEvent) => onKey(event)
		window.addEventListener('keydown', listener)
		return () => window.removeEventListener('keydown', listener)
	}, [])
}
