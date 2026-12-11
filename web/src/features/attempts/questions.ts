import type { components } from '@/api/schema'

export type Question = components['schemas']['QuestionOut']
export type QuestionImage = components['schemas']['ImageOut']
export type Answers = Record<string, string>

export type Screen = { first: number; questions: Question[] }

export function buildScreens(questions: Question[]): Screen[] {
	const screens: Screen[] = []
	questions.forEach((question, index) => {
		const last = screens.at(-1)?.questions.at(-1)
		if (
			question.kind === 'matching' &&
			last?.kind === 'matching' &&
			last.group === question.group
		)
			screens.at(-1)!.questions.push(question)
		else screens.push({ first: index + 1, questions: [question] })
	})
	return screens
}

export function unitsOf(question: Question): string[] {
	return question.kind === 'written'
		? question.parts.map(part => part.unit)
		: [question.unit]
}

export function share(
	question: Question,
	has: (unit: string) => boolean,
): number {
	const units = unitsOf(question)
	return units.filter(has).length / units.length
}

export function letters(question: {
	options: string[] | null
	option_count: number
}) {
	return Array.from(
		{ length: question.options?.length ?? question.option_count },
		(_, i) => String.fromCharCode(65 + i),
	)
}

export function paragraphs(text: string): string[] {
	return text.split('\n').filter(line => line.trim() !== '')
}
