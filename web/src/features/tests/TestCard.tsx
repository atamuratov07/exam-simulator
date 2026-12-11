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
			className='relative flex overflow-hidden rounded-3xl bg-booklet text-on-booklet shadow-[inset_0_-4px_0_var(--color-booklet-edge)] transition-[translate,box-shadow] active:translate-y-0.5 active:shadow-[inset_0_-2px_0_var(--color-booklet-edge)]'
		>
			<span
				aria-hidden='true'
				className='absolute inset-y-0 start-0 w-3.5 bg-booklet-spine shadow-[inset_-1.5px_0_0_var(--booklet-edge),inset_0_-4px_0_var(--booklet-edge)]'
			/>
			<div className='flex min-w-0 flex-1 items-center gap-2 py-4 ps-7 pe-3'>
				<div className='flex min-w-0 flex-1 flex-col gap-2'>
					<div className='flex flex-col gap-1' lang={test.language}>
						<span className='text-xl font-extrabold text-pretty'>
							{test.title}
						</span>
						{test.source && (
							<span className='text-sm font-semibold text-pretty text-on-booklet/80'>
								{test.source}
							</span>
						)}
					</div>
					{(test.language !== language() || score) && (
						<div className='flex flex-wrap items-center gap-x-3 gap-y-1.5 text-sm font-semibold'>
							{test.language !== language() && (
								<span className='rounded-md bg-on-booklet/15 px-2 py-0.5'>
									{CONTENT_LANGUAGES[test.language]}
								</span>
							)}
							{score && (
								<span className='text-on-booklet/80'>
									{t('last')}{' '}
									<span className='font-extrabold text-on-booklet tabular-nums'>
										{score}
									</span>
								</span>
							)}
						</div>
					)}
				</div>
				<ChevronRightIcon className='size-5 shrink-0 text-on-booklet/80' />
			</div>
		</Link>
	)
}
