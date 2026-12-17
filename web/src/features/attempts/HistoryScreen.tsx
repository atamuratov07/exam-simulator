import { Link } from '@tanstack/react-router'
import { ChevronRightIcon } from 'lucide-react'

import { BackButton } from '@/shared/BackButton'
import { catalog, language } from '@/shared/i18n'
import { PageLoading } from '@/shared/Loading'
import { formatDay } from '@/shared/time'

import { scoreText } from './score'
import { useAttempts, type SubmittedAttempt } from './useAttempts'

const t = catalog({
	uz: { title: 'Natijalar', empty: "Hali natijalar yo'q." },
	ru: { title: 'Результаты', empty: 'Результатов пока нет.' },
})

export function HistoryScreen() {
	const attempts = useAttempts()
	const submitted = (attempts.data?.attempts ?? []).filter(
		(attempt): attempt is SubmittedAttempt => attempt.state === 'submitted',
	)
	return (
		<main className='mx-auto flex max-w-xl flex-col gap-5 px-4 pt-3 pb-[max(2rem,env(safe-area-inset-bottom))]'>
			<header className='flex h-14 items-center gap-3'>
				<BackButton />
				<h1 className='text-2xl font-black tracking-tight'>{t('title')}</h1>
			</header>
			{attempts.isPending && <PageLoading className='min-h-0 py-16' />}
			{attempts.data && submitted.length === 0 && (
				<p className='py-16 text-center font-semibold text-muted-foreground'>
					{t('empty')}
				</p>
			)}
			{submitted.length > 0 && (
				<ul className='flex flex-col gap-3'>
					{submitted.map((attempt, i) => (
						<li
							key={attempt.id}
							className='motion-safe:animate-rise'
							style={{ '--i': i } as React.CSSProperties}
						>
							<Link
								to='/attempts/$attemptId/results'
								params={{ attemptId: attempt.id }}
								className='flex min-h-19 items-center gap-3 rounded-3xl bg-card px-5 py-4 transition-[translate,background-color] hover:bg-[color-mix(in_oklab,var(--card),var(--foreground)_3%)] active:translate-y-px'
							>
								<div className='flex min-w-0 flex-1 flex-col gap-1'>
									<span
										lang={attempt.test.language}
										className='font-bold sm:text-lg'
									>
										{attempt.test.title}
									</span>
									<span className='text-sm font-semibold text-muted-foreground'>
										{formatDay(attempt.submitted_at, language())}
									</span>
								</div>
								<span className='text-lg font-extrabold tabular-nums'>
									{scoreText(attempt)}
								</span>
								<ChevronRightIcon className='size-5 shrink-0 text-muted-foreground' />
							</Link>
						</li>
					))}
				</ul>
			)}
		</main>
	)
}
