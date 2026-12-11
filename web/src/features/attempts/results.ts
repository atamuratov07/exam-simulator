import type { components } from '@/api/schema'

import type { Cell } from './Grid'
import { unitsOf, type Question } from './questions'

export type Review = components['schemas']['ReviewOut']
export type Result = components['schemas']['Result']

export function resultsByUnit(review: Review): Map<string, Result> {
	return new Map(review.results.map(result => [result.unit, result]))
}

export function correctShare(
	question: Question,
	results: Map<string, Result>,
): number {
	const units = unitsOf(question)
	return units.filter(unit => results.get(unit)?.correct).length / units.length
}

export function resultCell(
	question: Question,
	number: number,
	results: Map<string, Result>,
): Cell {
	const answered = unitsOf(question).some(
		unit => results.get(unit)?.value != null,
	)
	if (!answered)
		return {
			number,
			base: 'border-2 border-dashed border-foreground/35',
			over: '',
			fill: 0,
		}
	return {
		number,
		base: 'bg-wrong/15 text-wrong',
		over: 'bg-[color-mix(in_oklab,var(--correct)_18%,var(--card))] text-correct',
		fill: correctShare(question, results),
	}
}
