import { catalog } from '@/shared/i18n'

import type { Grade } from './useGrade'

const t = catalog({
	uz: {
		betterLabel: 'Ishtirokchilarning',
		betterValue: '{percent}% idan yuqori',
		forScore: {
			other: "Ballni hisoblash uchun testni yana {count} nafar o'quvchi yechishi kerak",
		},
		forRank: {
			other: "Natijani hisoblash uchun testni yana {count} nafar o'quvchi yechishi kerak",
		},
		retake: 'Faqat birinchi urinish baholanadi',
		changed: "Test o'zgargan, bu urinish baholanmaydi",
	},
	ru: {
		betterLabel: 'Выше, чем у',
		betterValue: '{percent}% участников',
		forScore: {
			one: 'Чтобы посчитать балл, тест должен решить ещё {count} ученик',
			few: 'Чтобы посчитать балл, тест должны решить ещё {count} ученика',
			many: 'Чтобы посчитать балл, тест должны решить ещё {count} учеников',
			other: 'Чтобы посчитать балл, тест должны решить ещё {count} ученика',
		},
		forRank: {
			one: 'Чтобы посчитать результат, тест должен решить ещё {count} ученик',
			few: 'Чтобы посчитать результат, тест должны решить ещё {count} ученика',
			many: 'Чтобы посчитать результат, тест должны решить ещё {count} учеников',
			other: 'Чтобы посчитать результат, тест должны решить ещё {count} ученика',
		},
		retake: 'Оценивается только первая попытка',
		changed: 'Тест изменился, эта попытка не оценивается',
	},
})

export function gradeRows(grade: Grade | undefined): [string, string][] {
	if (grade?.state !== 'compared' && grade?.state !== 'graded') return []
	return [[t('betterLabel'), t('betterValue', { percent: grade.better_than })]]
}

export function gradeNote(grade: Grade | undefined): string | null {
	switch (grade?.state) {
		case 'none':
			return t(grade.reason === 'retake' ? 'retake' : 'changed')
		case 'waiting':
			return t('forRank', { count: grade.needed })
		case 'compared':
			return grade.needed ? t('forScore', { count: grade.needed }) : null
		default:
			return null
	}
}
