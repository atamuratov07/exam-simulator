import { useState } from 'react'

export type Notes = {
	flags: string[]
	crossed: Record<string, string[]>
	timerHidden: boolean
	warned: boolean
}

const PREFIX = 'attempt:'
const EMPTY: Notes = {
	flags: [],
	crossed: {},
	timerHidden: false,
	warned: false,
}

function read(attemptId: number): Notes {
	try {
		return {
			...EMPTY,
			...JSON.parse(localStorage.getItem(PREFIX + attemptId) ?? '{}'),
		}
	} catch {
		return EMPTY
	}
}

export function useNotes(attemptId: number) {
	const [notes, setNotes] = useState(() => read(attemptId))
	const update = (change: (notes: Notes) => Notes) =>
		setNotes(current => {
			const next = change(current)
			localStorage.setItem(PREFIX + attemptId, JSON.stringify(next))
			return next
		})
	return [notes, update] as const
}

export function dropNotes(attemptId: number): void {
	localStorage.removeItem(PREFIX + attemptId)
}

export function keepNotesOf(openIds: number[]): void {
	for (const key of Object.keys(localStorage))
		if (
			key.startsWith(PREFIX) &&
			!openIds.includes(Number(key.slice(PREFIX.length)))
		)
			localStorage.removeItem(key)
}

export function toggle<T>(list: T[], item: T): T[] {
	return list.includes(item) ? list.filter(x => x !== item) : [...list, item]
}
