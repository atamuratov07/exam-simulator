import { Link } from '@tanstack/react-router'
import { ChevronRightIcon } from 'lucide-react'

import { catalog, language } from '@/shared/i18n'

import { CONTENT_LANGUAGES } from './languages'
import type { TestSummary } from './useTests'

const t = catalog({
	uz: { last: 'Oxirgi natija' },
	ru: { last: 'Последний результат' },
})

export function TestCard({
	test,
	score,
}: {
	test: TestSummary
	score?: string
}) {
	return (
		<Link
			to='/tests/$testId'
			params={{ testId: test.id }}
			className='block min-h-12 overflow-hidden rounded-2xl bg-card shadow-[inset_0_0_0_1.5px_var(--color-test-edge),inset_0_-5px_0_var(--color-test-edge)] transition-[translate,box-shadow] active:translate-y-0.5 active:shadow-[inset_0_0_0_1.5px_var(--color-test-edge),inset_0_-3px_0_var(--color-test-edge)]'
		>
			<div className='flex items-center gap-3 bg-test py-1 ps-4.5 pe-3 text-on-test'>
				<span
					lang={test.language}
					className='min-w-0 flex-1 font-bold text-pretty sm:text-lg'
				>
					{test.title}
				</span>
				{test.language !== language() && (
					<span
						lang={test.language}
						className='rounded-md bg-on-test/15 px-1.5 text-[0.8125rem] font-semibold sm:text-sm'
					>
						{CONTENT_LANGUAGES[test.language]}
					</span>
				)}
				<ChevronRightIcon className='size-5 shrink-0 text-on-test/80' />
			</div>
			{(test.source || score) && (
				<div className='flex flex-col gap-2.5 px-4.5 pt-2.5 pb-4 text-[0.8125rem] font-semibold sm:text-sm'>
					{test.source && (
						<span
							lang={test.language}
							className='text-pretty text-muted-foreground'
						>
							{test.source}
						</span>
					)}
					{score && (
						<span className='flex justify-between gap-3 rounded-lg bg-answer-soft px-3 py-1.5 text-answer'>
							{t('last')}
							<span className='font-extrabold tabular-nums'>
								{score}
							</span>
						</span>
					)}
				</div>
			)}
		</Link>
	)
}
