import { Link, useNavigate, useParams } from '@tanstack/react-router'
import { cn } from 'cn'
import { ChevronRightIcon, RotateCcwIcon } from 'lucide-react'
import { useEffect, useState } from 'react'

import { GradeScore } from '@/features/grades/GradeScore'
import { gradeNote, gradeRows } from '@/features/grades/summary'
import { useGrade, type Grade } from '@/features/grades/useGrade'
import { BackButton } from '@/shared/BackButton'
import { catalog, language } from '@/shared/i18n'
import { formatDuration } from '@/shared/time'
import { PageLoading, Spinner } from '@/shared/Loading'
import { Button } from '@/shared/ui/button'

import { Grid } from './Grid'
import { dropNotes } from './notes'
import { unitsOf } from './questions'
import { resultCell, resultsByUnit, type Review } from './results'
import { justSubmitted, useReview, type SubmittedAttempt } from './useAttempts'

const t = catalog({
	uz: {
		correct: "To'g'ri javoblar",
		time: 'Vaqt',
		topics: 'Mavzular',
		timeUp: 'Vaqt tugadi',
		reviewMistakes: "Xatolarni ko'rish",
		reviewAll: "Javoblarni ko'rish",
		again: 'Qayta yechish',
		loadFailed: "Yuklab bo'lmadi.",
		retry: 'Qayta urinish',
	},
	ru: {
		correct: 'Верных ответов',
		time: 'Время',
		topics: 'Темы',
		timeUp: 'Время вышло',
		reviewMistakes: 'Разобрать ошибки',
		reviewAll: 'Посмотреть ответы',
		again: 'Пройти ещё раз',
		loadFailed: 'Не получилось загрузить.',
		retry: 'Повторить',
	},
})

type Method = SubmittedAttempt['test']['scoring']['method']
type ScoreProps = {
	attempt: SubmittedAttempt
	shown: number
	celebrate: boolean
}

const SCORES: Record<
	Method,
	{
		Ring: (props: ScoreProps) => React.ReactNode
		text: (attempt: SubmittedAttempt) => string
	}
> = {
	per_item: {
		Ring: ({ attempt, shown, celebrate }) => (
			<Ring share={attempt.score / attempt.max_score} celebrate={celebrate}>
				<p className='flex items-baseline font-black tracking-tight'>
					<span className='text-6xl'>{shown}</span>
					<span className='text-2xl text-muted-foreground'>
						/{attempt.max_score}
					</span>
				</p>
			</Ring>
		),
		text: attempt => `${attempt.score}/${attempt.max_score}`,
	},
}

function Ring({
	share,
	celebrate,
	children,
}: {
	share: number
	celebrate: boolean
	children: React.ReactNode
}) {
	return (
		<div className='relative mx-auto size-52'>
			<svg viewBox='0 0 100 100' className='size-full -rotate-90'>
				<circle
					cx='50'
					cy='50'
					r='45'
					fill='none'
					strokeWidth='8'
					className='stroke-muted'
				/>
				<circle
					cx='50'
					cy='50'
					r='45'
					fill='none'
					strokeWidth='8'
					strokeLinecap='round'
					pathLength={1}
					strokeDasharray={1}
					strokeDashoffset={1 - share}
					className={cn(
						'stroke-answer',
						share === 0 && 'hidden',
						celebrate && 'motion-safe:animate-[ring-fill_900ms_ease-out]',
					)}
				/>
			</svg>
			<div className='absolute inset-0 flex items-center justify-center'>
				{children}
			</div>
			{celebrate && <Burst />}
		</div>
	)
}

const PARTICLES = Array.from({ length: 24 }, (_, i) => {
	const angle = (i / 24) * 2 * Math.PI
	const distance = 130 + (i % 4) * 22
	return {
		x: Math.round(Math.cos(angle) * distance),
		y: Math.round(Math.sin(angle) * distance),
		rotate: (i % 5) * 70,
		color: ['bg-answer', 'bg-flag', 'bg-correct'][i % 3],
		round: i % 2 === 0,
	}
})

function Burst() {
	return (
		<div
			aria-hidden='true'
			className='pointer-events-none absolute inset-0 motion-reduce:hidden'
		>
			{PARTICLES.map((particle, i) => (
				<span
					key={i}
					className={cn(
						'absolute top-1/2 left-1/2 -mt-2 -ml-1.5 h-4 w-3 animate-[burst_1.4s_cubic-bezier(0.2,0.7,0.3,1)_0.4s_both]',
						particle.color,
						particle.round ? 'rounded-full' : 'rounded-[2px]',
					)}
					style={
						{
							'--x': `${particle.x}px`,
							'--y': `${particle.y}px`,
							'--r': `${particle.rotate}deg`,
						} as React.CSSProperties
					}
				/>
			))}
		</div>
	)
}

export function ResultsScreen() {
	const { attemptId } = useParams({ from: '/attempts/$attemptId/results' })
	const review = useReview(attemptId)
	const grade = useGrade(attemptId)
	const [celebrate] = useState(() => justSubmitted.has(attemptId))

	useEffect(() => {
		justSubmitted.delete(attemptId)
		dropNotes(attemptId)
	}, [attemptId])

	if (review.isError)
		return (
			<main className='flex min-h-dvh flex-col items-center justify-center gap-6 px-6 text-center'>
				<p className='text-lg font-semibold'>{t('loadFailed')}</p>
				<Button
					variant='outline'
					disabled={review.isFetching}
					onClick={() => void review.refetch()}
				>
					{review.isFetching && <Spinner />}
					{t('retry')}
				</Button>
			</main>
		)
	if (!review.data || grade.isPending) return <PageLoading />
	return (
		<Results review={review.data} grade={grade.data} celebrate={celebrate} />
	)
}

function Results({
	review,
	grade,
	celebrate,
}: {
	review: Review
	grade: Grade | undefined
	celebrate: boolean
}) {
	const { attempt, questions } = review
	const results = resultsByUnit(review)
	const navigate = useNavigate()
	const shown = useCountUp(attempt.score, celebrate)
	const score = SCORES[attempt.test.scoring.method]
	const timeUp = attempt.submitted_at >= attempt.deadline_at
	const mistakes = review.results.some(result => !result.correct)
	const graded = grade?.state === 'graded' ? grade : null
	const rows: [string, string][] = [
		...(graded
			? [[t('correct'), score.text(attempt)] as [string, string]]
			: []),
		[t(timeUp ? 'timeUp' : 'time'), formatDuration(attempt.seconds)],
		...gradeRows(grade),
	]
	const note = gradeNote(grade)

	const topics = new Map<string, { correct: number; total: number }>()
	for (const question of questions)
		for (const unit of unitsOf(question)) {
			const topic = topics.get(question.topic) ?? { correct: 0, total: 0 }
			topic.total += 1
			if (results.get(unit)?.correct) topic.correct += 1
			topics.set(question.topic, topic)
		}
	const weakestFirst = [...topics].sort(
		([, a], [, b]) =>
			a.correct / a.total - b.correct / b.total || b.total - a.total,
	)

	return (
		<div className='min-h-dvh pb-[max(2rem,env(safe-area-inset-bottom))]'>
			<header className='mx-auto flex h-17 max-w-xl items-center gap-3 px-4 lg:max-w-5xl'>
				<BackButton />
				<p
					lang={attempt.test.language}
					className='min-w-0 truncate font-bold text-muted-foreground'
				>
					{attempt.test.title}
				</p>
			</header>
			<main className='mx-auto grid max-w-xl gap-4 px-4 lg:max-w-5xl lg:grid-cols-[24rem_1fr] lg:items-start'>
				<section className='flex flex-col gap-4.5 rounded-3xl bg-card p-5'>
					<div
						className={cn(
							graded ? undefined : 'self-center pt-1',
							celebrate &&
								'animate-in duration-700 ease-out fade-in zoom-in-75 motion-reduce:animate-none',
						)}
					>
						{graded ? (
							<GradeScore grade={graded} />
						) : (
							<score.Ring
								attempt={attempt}
								shown={shown}
								celebrate={celebrate}
							/>
						)}
					</div>
					<dl className='flex flex-col divide-y'>
						{rows.map(([label, value]) => (
							<div
								key={label}
								className='flex flex-wrap items-baseline justify-between gap-x-3 px-0.5 py-2.75'
							>
								<dt className='font-semibold text-muted-foreground'>
									{label}
								</dt>
								<dd className='ml-auto text-right text-[1.0625rem] font-extrabold'>
									{value}
								</dd>
							</div>
						))}
					</dl>
					{note && (
						<p className='-mt-1.5 px-0.5 font-semibold text-muted-foreground'>
							{note}
						</p>
					)}
					<div className='flex w-full flex-col gap-2.5'>
						<Button
							size='lg'
							variant={mistakes ? 'default' : 'outline'}
							nativeButton={false}
							render={
								<Link
									to='/attempts/$attemptId/review'
									params={{ attemptId: attempt.id }}
									search={{ mistakes: mistakes || undefined }}
								/>
							}
						>
							{t(mistakes ? 'reviewMistakes' : 'reviewAll')}
						</Button>
						{attempt.test_id !== null && (
							<Button
								size='lg'
								variant='outline'
								nativeButton={false}
								render={
									<Link
										to='/tests/$testId'
										params={{ testId: attempt.test_id }}
									/>
								}
							>
								<RotateCcwIcon />
								{t('again')}
							</Button>
						)}
					</div>
				</section>
				<div className='flex flex-col gap-4'>
					<div className='rounded-3xl bg-card p-4'>
						<Grid
							cells={questions.map((question, i) =>
								resultCell(question, i + 1, results),
							)}
							onPick={number =>
								void navigate({
									to: '/attempts/$attemptId/review',
									params: { attemptId: attempt.id },
									search: { q: number },
								})
							}
						/>
					</div>
					<section className='flex flex-col gap-3'>
						<h2 className='px-1 text-xl font-extrabold'>{t('topics')}</h2>
						<ul className='flex flex-col divide-y rounded-3xl bg-card px-2 py-1'>
							{weakestFirst.map(([slug, { correct, total }]) => (
								<li key={slug}>
									<Link
										to='/attempts/$attemptId/review'
										params={{ attemptId: attempt.id }}
										search={{ topic: slug }}
										className='flex items-center gap-3 rounded-2xl px-3 py-3.5 transition-colors hover:bg-background active:bg-background'
									>
										<div className='flex flex-1 flex-col gap-2'>
											<div className='flex items-baseline justify-between gap-3'>
												<span className='font-bold'>
													{review.topics[slug]?.[language()] ??
														slug}
												</span>
												<span className='font-semibold text-muted-foreground tabular-nums'>
													{correct}/{total}
												</span>
											</div>
											<div className='h-2 overflow-hidden rounded-full bg-muted'>
												<div
													className='h-full rounded-full bg-correct'
													style={{
														width: `${(correct / total) * 100}%`,
													}}
												/>
											</div>
										</div>
										<ChevronRightIcon className='size-5 shrink-0 text-muted-foreground' />
									</Link>
								</li>
							))}
						</ul>
					</section>
				</div>
			</main>
		</div>
	)
}

function useCountUp(target: number, run: boolean): number {
	const [animate] = useState(
		() => run && !matchMedia('(prefers-reduced-motion: reduce)').matches,
	)
	const [value, setValue] = useState(0)
	useEffect(() => {
		if (!animate) return
		const start = performance.now()
		let frame = requestAnimationFrame(function step(now) {
			const progress = Math.min(1, (now - start) / 900)
			setValue(Math.round(target * (1 - (1 - progress) ** 3)))
			if (progress < 1) frame = requestAnimationFrame(step)
		})
		return () => cancelAnimationFrame(frame)
	}, [target, animate])
	return animate ? value : target
}
