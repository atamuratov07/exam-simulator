import { InfoIcon } from 'lucide-react'

import { catalog } from '@/shared/i18n'
import { Popover, PopoverContent, PopoverTrigger } from '@/shared/ui/popover'

import type { Graded } from './useGrade'

const t = catalog({
	uz: {
		approx: 'taxminiy ball',
		info: "Ball shu testni yechgan o'quvchilarning javoblariga qarab hisoblangan va imtihonda farq qilishi mumkin. Yechganlar ko'paygani sari aniqroq bo'ladi.",
		need: { other: '{grade} uchun {count} ball kerak' },
	},
	ru: {
		approx: 'приблизительно',
		info: 'Балл посчитан по ответам учеников, решивших этот тест, и на экзамене может отличаться. Чем больше решивших, тем он точнее.',
		need: {
			one: 'Для {grade} нужно {count} балл',
			few: 'Для {grade} нужно {count} балла',
			many: 'Для {grade} нужно {count} баллов',
			other: 'Для {grade} нужно {count} балла',
		},
	},
})

export function GradeScore({ grade }: { grade: Graded }) {
	// Uzbek and Russian both write a decimal comma; browsers often lack Uzbek number data.
	const [whole, fraction] = grade.score.toFixed(2).split('.')

	return (
		<div className='flex flex-col gap-2 rounded-2xl bg-answer-soft px-4.5 pt-4.5 pb-4'>
			<div className='flex items-center justify-between gap-3'>
				<p className='leading-[0.9] font-black tracking-[-0.045em] whitespace-nowrap'>
					<span className='text-[3.75rem] min-[360px]:text-[4.5rem]'>
						{whole}
					</span>
					<span className='text-[2.125rem] min-[360px]:text-[2.5rem]'>
						,{fraction}
					</span>
				</p>
				{grade.grade !== null && (
					<span className='flex h-15 min-w-15 items-center justify-center rounded-[1.25rem] bg-answer px-3 text-[2.125rem] font-black min-[360px]:h-18 min-[360px]:min-w-18 min-[360px]:text-[2.5rem] tracking-[-0.03em] text-on-answer'>
						{grade.grade}
					</span>
				)}
			</div>
			<Popover>
				<PopoverTrigger className='-my-2.5 -ml-2 flex min-h-11 items-center gap-1.5 self-start rounded-xl px-2 text-[0.9375rem] font-bold text-muted-foreground transition-colors hover:bg-card/60 active:bg-card/60 aria-expanded:bg-card/60'>
					{t('approx')}
					<InfoIcon className='size-[1.2rem]' />
				</PopoverTrigger>
				<PopoverContent className='leading-relaxed font-medium'>
					{t('info')}
				</PopoverContent>
			</Popover>
			{grade.grade === null && (
				<p className='font-bold'>
					{t('need', {
						grade: grade.lowest.grade,
						count: grade.lowest.score,
					})}
				</p>
			)}
		</div>
	)
}
