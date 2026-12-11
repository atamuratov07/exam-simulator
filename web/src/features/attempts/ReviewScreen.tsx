import { useNavigate, useParams, useSearch } from '@tanstack/react-router'
import { cn } from 'cn'
import { CheckIcon, XIcon } from 'lucide-react'
import { useLayoutEffect } from 'react'

import { BackButton } from '@/shared/BackButton'
import { catalog, language } from '@/shared/i18n'
import { PageLoading, Spinner } from '@/shared/Loading'
import { Button } from '@/shared/ui/button'

import { Grid } from './Grid'
import { useKeys } from './keys'
import { NavBar } from './NavBar'
import { Prompt, QuestionImage } from './QuestionContent'
import { buildScreens, letters, type Question } from './questions'
import {
	correctShare,
	resultCell,
	resultsByUnit,
	type Result,
	type Review,
} from './results'
import { SwipeScreens } from './SwipeScreens'
import { useReview } from './useAttempts'

const t = catalog({
	uz: {
		all: 'Hammasi',
		mistakes: 'Xatolar',
		noMistakes: "Xato yo'q.",
		loadFailed: "Yuklab bo'lmadi.",
		retry: 'Qayta urinish',
		allTopics: "Hamma mavzularni ko'rsatish",
		noAnswer: 'Javob berilmagan',
		yours: 'Sizning javobingiz',
		expected: "To'g'ri javob",
		solution: 'Yechim',
	},
	ru: {
		all: 'Все',
		mistakes: 'Ошибки',
		noMistakes: 'Ошибок нет.',
		loadFailed: 'Не получилось загрузить.',
		retry: 'Повторить',
		allTopics: 'Показать все темы',
		noAnswer: 'Нет ответа',
		yours: 'Ваш ответ',
		expected: 'Правильный ответ',
		solution: 'Решение',
	},
})

type Search = { q?: number; mistakes?: true; topic?: string }

export function ReviewScreen() {
	const { attemptId } = useParams({ from: '/attempts/$attemptId/review' })
	const review = useReview(attemptId)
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
	if (!review.data) return <PageLoading />
	return <ReviewBody review={review.data} />
}

function ReviewBody({ review }: { review: Review }) {
	const search = useSearch({ from: '/attempts/$attemptId/review' })
	const { q, mistakes = false, topic } = search
	const navigate = useNavigate({ from: '/attempts/$attemptId/review' })
	const results = resultsByUnit(review)
	const questions = review.questions
	const wrong = (question: Question) => correctShare(question, results) < 1
	const screens = buildScreens(questions).filter(
		screen =>
			(!mistakes || screen.questions.some(wrong)) &&
			(!topic ||
				screen.questions.some(question => question.topic === topic)),
	)
	const index = Math.max(
		0,
		q === undefined ? 0 : screens.findLastIndex(screen => screen.first <= q),
	)
	const screen = screens.at(index)
	const next = screens.at(index + 1)

	useLayoutEffect(() => {
		window.scrollTo(0, 0)
	}, [index, mistakes, topic])

	const go = (change: Search) =>
		void navigate({ search: { ...search, ...change }, replace: true })
	const shows = (number: number) =>
		screens.some(
			screen =>
				number >= screen.first &&
				number < screen.first + screen.questions.length,
		)

	const move = {
		previous:
			index > 0 ? () => go({ q: screens[index - 1].first }) : undefined,
		next: next ? () => go({ q: next.first }) : undefined,
	}
	useKeys(move)

	const last = screen && screen.first + screen.questions.length - 1
	const cells = questions.map((question, i) =>
		resultCell(question, i + 1, results),
	)
	const pickCell = (number: number) =>
		go(
			shows(number)
				? { q: number }
				: { q: number, mistakes: undefined, topic: undefined },
		)

	return (
		<div className='flex min-h-dvh flex-col'>
			<header className='sticky top-0 z-10 border-b bg-background'>
				<div className='mx-auto grid h-15 max-w-3xl grid-cols-[1fr_auto_1fr] items-center gap-3 px-4 lg:max-w-6xl lg:px-6'>
					<div>
						<BackButton />
					</div>
					<div className='flex rounded-full bg-muted p-[3px]'>
						{([false, true] as const).map(value => (
							<button
								key={String(value)}
								type='button'
								aria-pressed={mistakes === value}
								onClick={() =>
									go({
										mistakes: value || undefined,
										q: screen?.first,
									})
								}
								className={cn(
									"relative h-8 rounded-full px-4 font-bold transition-colors after:absolute after:inset-x-0 after:-inset-y-1.5 after:content-['']",
									mistakes === value
										? 'bg-primary text-primary-foreground'
										: 'text-muted-foreground hover:text-foreground',
								)}
							>
								{t(value ? 'mistakes' : 'all')}
							</button>
						))}
					</div>
				</div>
			</header>
			<div className='mx-auto flex w-full max-w-6xl flex-1 gap-6 lg:px-6 lg:py-6'>
				<main
					lang={review.attempt.test.language}
					className='mx-auto w-full max-w-3xl min-w-0 flex-1 py-6 lg:rounded-3xl lg:bg-card lg:py-8'
				>
					{screen ? (
						<SwipeScreens
							key={`${mistakes}:${topic}`}
							count={screens.length}
							index={index}
							onSelect={i => go({ q: screens[i].first })}
						>
							{i => (
								<div className='flex flex-col gap-10'>
									<div className='-mb-6 flex min-h-11 items-center gap-2'>
										<p className='flex-1 text-sm font-extrabold tracking-wider text-muted-foreground uppercase'>
											{review.topics[
												screens[i].questions[0].topic
											]?.[language()] ??
												screens[i].questions[0].topic}
										</p>
										{topic && (
											<Button
												variant='secondary'
												size='icon'
												aria-label={t('allTopics')}
												onClick={() =>
													go({
														topic: undefined,
														q: screens[i].first,
													})
												}
											>
												<XIcon />
											</Button>
										)}
									</div>
									{screens[i].questions.map((question, n) => (
										<ReviewQuestion
											key={question.slug}
											question={question}
											number={
												screens[i].questions.length > 1
													? screens[i].first + n
													: null
											}
											results={results}
											showOptions={n === 0}
										/>
									))}
								</div>
							)}
						</SwipeScreens>
					) : (
						<p className='px-4 py-16 text-center text-lg font-semibold text-muted-foreground'>
							{t('noMistakes')}
						</p>
					)}
				</main>
				<aside className='hidden w-80 shrink-0 lg:block'>
					<div className='sticky top-24 rounded-3xl bg-card p-5'>
						<Grid
							cells={cells}
							current={number =>
								!!screen && number >= screen.first && number <= last!
							}
							onPick={pickCell}
						/>
					</div>
				</aside>
			</div>
			{screen && (
				<NavBar
					position={`${screen.first === last ? screen.first : `${screen.first}–${last}`} / ${questions.length}`}
					onPrevious={move.previous}
					onNext={move.next}
				>
					{close => (
						<Grid
							cells={cells}
							current={number =>
								number >= screen.first && number <= last!
							}
							onPick={number => {
								close()
								pickCell(number)
							}}
						/>
					)}
				</NavBar>
			)}
		</div>
	)
}

type Of<K extends Question['kind']> = Extract<Question, { kind: K }>
type Props<K extends Question['kind']> = {
	question: Of<K>
	number: number | null
	results: Map<string, Result>
	showOptions: boolean
}

const QUESTIONS: {
	[K in Question['kind']]: (props: Props<K>) => React.ReactNode
} = {
	single_choice: ({ question, results }) => {
		const result = results.get(question.unit)
		return (
			<div className='flex flex-col gap-6'>
				<QuestionImage image={question.image} />
				<Prompt
					text={question.prompt}
					className='text-lg leading-relaxed sm:text-xl'
				/>
				{result?.value == null && (
					<p className='font-bold text-wrong'>{t('noAnswer')}</p>
				)}
				<div className='flex flex-col gap-3'>
					{letters(question).map((letter, i) => (
						<ChoiceRow
							key={letter}
							letter={letter}
							text={question.options?.[i]}
							expected={result?.expected === letter}
							chosen={result?.value === letter}
						/>
					))}
				</div>
				<Solution text={result?.solution} />
			</div>
		)
	},
	matching: ({ question, number, results, showOptions }) => {
		const result = results.get(question.unit)
		return (
			<div className='flex flex-col gap-4'>
				{showOptions && (
					<>
						<QuestionImage image={question.image} />
						<Prompt
							text={question.intro}
							className='text-lg leading-relaxed sm:text-xl'
						/>
						{question.options && (
							<ol className='flex flex-col divide-y rounded-2xl border-2 bg-card'>
								{question.options.map((option, i) => (
									<li key={i} className='flex gap-3 px-4 py-3'>
										<span className='w-5 font-bold text-answer'>
											{letters(question)[i]}
										</span>
										<span className='font-serif text-[1.0625rem] sm:text-lg'>
											{option}
										</span>
									</li>
								))}
							</ol>
						)}
					</>
				)}
				<div className='flex gap-2'>
					{number !== null && (
						<span className='text-lg font-extrabold tabular-nums'>
							{number}.
						</span>
					)}
					<Prompt text={question.prompt} className='flex-1 text-lg' />
				</div>
				<Verdict result={result} />
				<Solution text={result?.solution} />
			</div>
		)
	},
	written: ({ question, results }) => (
		<div className='flex flex-col gap-6'>
			<QuestionImage image={question.image} />
			<Prompt
				text={question.prompt}
				className='text-lg leading-relaxed sm:text-xl'
			/>
			{question.parts.map(part => {
				const result = results.get(part.unit)
				return (
					<div key={part.unit} className='flex flex-col gap-3'>
						{(question.parts.length > 1 || part.prompt) && (
							<div className='flex gap-2 text-lg'>
								{question.parts.length > 1 && (
									<span className='font-extrabold'>{part.label})</span>
								)}
								<Prompt text={part.prompt} />
							</div>
						)}
						<Verdict result={result} />
						<Solution text={result?.solution} />
					</div>
				)
			})}
		</div>
	),
}

function ReviewQuestion(props: Props<Question['kind']>) {
	const Render = QUESTIONS[props.question.kind] as (
		props: Props<Question['kind']>,
	) => React.ReactNode
	return <Render {...props} />
}

function ChoiceRow({
	letter,
	text,
	expected,
	chosen,
}: {
	letter: string
	text?: string
	expected: boolean
	chosen: boolean
}) {
	const tone = expected ? 'correct' : chosen ? 'wrong' : null
	return (
		<div
			className={cn(
				'flex min-h-15 items-center gap-3.5 rounded-2xl border-2 bg-card px-3 py-3',
				tone === 'correct' && 'border-correct',
				tone === 'wrong' && 'border-wrong',
			)}
		>
			<span
				className={cn(
					'flex size-9 shrink-0 items-center justify-center rounded-full border-2 border-muted-foreground/40 font-bold',
					tone === 'correct' && 'border-correct bg-correct text-on-status',
					tone === 'wrong' && 'border-wrong bg-wrong text-on-status',
				)}
			>
				{letter}
			</span>
			{text && (
				<span className='flex-1 font-serif text-[1.0625rem] sm:text-lg'>
					{text}
				</span>
			)}
			{chosen && (
				<span className='ms-auto pe-1'>
					{expected ? (
						<CheckIcon className='size-6 text-correct' />
					) : (
						<XIcon className='size-6 text-wrong' />
					)}
				</span>
			)}
		</div>
	)
}

function Verdict({ result }: { result?: Result }) {
	if (!result) return null
	return (
		<dl className='flex flex-col gap-2'>
			<div
				className={cn(
					'flex min-h-14 items-center gap-3 rounded-2xl border-2 bg-card px-4 py-2.5',
					result.correct ? 'border-correct' : 'border-wrong',
				)}
			>
				<dt className='sr-only'>{t('yours')}</dt>
				<dd
					className={cn(
						'flex-1 text-lg font-semibold',
						result.value == null && 'text-wrong',
					)}
				>
					{result.value ?? t('noAnswer')}
				</dd>
				{result.correct ? (
					<CheckIcon className='size-6 text-correct' />
				) : (
					<XIcon className='size-6 text-wrong' />
				)}
			</div>
			{!result.correct && (
				<div className='flex flex-wrap gap-x-2 px-1 text-lg'>
					<dt className='text-muted-foreground'>{t('expected')}:</dt>
					<dd className='font-bold'>{result.expected}</dd>
				</div>
			)}
		</dl>
	)
}

function Solution({ text }: { text?: string | null }) {
	if (!text) return null
	return (
		<div className='flex flex-col gap-1.5 rounded-2xl bg-card px-4 py-3.5 lg:bg-muted lg:px-5 lg:py-4'>
			<p className='font-extrabold'>{t('solution')}</p>
			<Prompt
				text={text}
				className='text-[1.0625rem] leading-relaxed font-normal sm:text-lg'
			/>
		</div>
	)
}
