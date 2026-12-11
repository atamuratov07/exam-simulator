import { haptic } from '@/shared/telegram'

import type { Answers, Question } from './questions'

export type Answering = {
	answers: Answers
	answer: (unit: string, value: string | null, wait?: number) => void
	flush: (unit: string) => void
	crossed: (key: string) => string[]
	toggleCross: (key: string, letter: string) => void
	flagged: (slug: string) => boolean
	toggleFlag: (slug: string) => void
}

export function pick(
	question: Extract<Question, { kind: 'single_choice' }>,
	letter: string,
	on: Answering,
): void {
	haptic.select()
	if (on.crossed(question.unit).includes(letter))
		on.toggleCross(question.unit, letter)
	on.answer(question.unit, letter)
}
