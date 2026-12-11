import { useQueryClient } from '@tanstack/react-query'
import {
	Navigate,
	useNavigate,
	useParams,
	useSearch,
} from '@tanstack/react-router'
import { ChevronLeftIcon } from 'lucide-react'
import {
	useEffect,
	useEffectEvent,
	useLayoutEffect,
	useRef,
	useState,
} from 'react'
import { toast } from 'sonner'

import { ApiError, client, data } from '@/shared/api'
import { catalog } from '@/shared/i18n'
import { guardExam, haptic } from '@/shared/telegram'
import { useSecondsLeft } from '@/shared/time'
import { BackButton } from '@/shared/BackButton'
import { PageLoading, Spinner } from '@/shared/Loading'
import { Button } from '@/shared/ui/button'

import { pick, type Answering } from './answer'
import { AnswerScreen, FlagButton } from './Answering'
import { Grid, type Cell } from './Grid'
import { NavBar } from './NavBar'
import { toggle, useNotes } from './notes'
import { useKeys } from './keys'
import {
	buildScreens,
	letters,
	share,
	unitsOf,
	type Answers,
} from './questions'
import { useFailedUnits, useSaver } from './saver'
import { SwipeScreens } from './SwipeScreens'
import { Timer, WARNING_SECONDS } from './Timer'
import { justSubmitted, useAttempt, type AttemptOut } from './useAttempts'

const t = catalog({
	uz: {
		finish: 'Yakunlash',
		keys: '← → savollar · 1–6 javob · F belgilash',
		checkTitle: 'Javoblarni tekshiring',
		unanswered: 'javobsiz',
		flagged: 'belgilangan',
		allAnswered: 'Hamma savollarga javob berdingiz.',
		notSavedYet: "Ba'zi javoblar hali saqlanmadi. Internetni tekshiring.",
		final: "Topshirgandan keyin javoblarni o'zgartirib bo'lmaydi.",
		back: 'Savollarga',
		submit: 'Topshirish',
		submitFailed: "Topshirib bo'lmadi. Qayta urinib ko'ring.",
		notSaved: "Javob saqlanmadi. Qayta urinib ko'ramiz.",
		gone: "Bu urinish endi yo'q.",
		fiveMinutes: '5 daqiqa qoldi',
		loadFailed: "Yuklab bo'lmadi.",
		retry: 'Qayta urinish',
	},
	ru: {
		finish: 'Завершить',
		keys: '← → вопросы · 1–6 ответ · F отметить',
		checkTitle: 'Проверьте ответы',
		unanswered: 'без ответа',
		flagged: 'с отметкой',
		allAnswered: 'Вы ответили на все вопросы.',
		notSavedYet: 'Некоторые ответы ещё не сохранились. Проверьте интернет.',
		final: 'После отправки ответы изменить нельзя.',
		back: 'К вопросам',
		submit: 'Сдать',
		submitFailed: 'Не получилось сдать. Попробуйте ещё раз.',
		notSaved: 'Ответ не сохранился. Пробуем ещё раз.',
		gone: 'Этой попытки больше нет.',
		fiveMinutes: 'Осталось 5 минут',
		loadFailed: 'Не получилось загрузить.',
		retry: 'Повторить',
	},
})

export function ExamScreen() {
	const { attemptId } = useParams({ from: '/attempts/$attemptId' })
	const attempt = useAttempt(attemptId)

	if (attempt.isError && !attempt.data)
		return (
			<main className='flex min-h-dvh flex-col items-center justify-center gap-6 px-6 text-center'>
				<p className='text-lg'>{t('loadFailed')}</p>
				<Button
					variant='outline'
					disabled={attempt.isFetching}
					onClick={() => void attempt.refetch()}
				>
					{attempt.isFetching && <Spinner />}
					{t('retry')}
				</Button>
			</main>
		)
	if (!attempt.data) return <PageLoading />
	if (attempt.data.attempt.state === 'submitted')
		return (
			<Navigate
				to='/attempts/$attemptId/results'
				params={{ attemptId }}
				replace
			/>
		)
	return <Exam key={attemptId} out={attempt.data} />
}

function Exam({ out }: { out: AttemptOut }) {
	const attemptId = out.attempt.id
	const { q = 1, check = false } = useSearch({ from: '/attempts/$attemptId' })
	const navigate = useNavigate({ from: '/attempts/$attemptId' })
	const queryClient = useQueryClient()
	const [answers, setAnswers] = useState<Answers>(out.answers)
	const [notes, updateNotes] = useNotes(attemptId)
	const [submitting, setSubmitting] = useState(false)
	const submitted = useRef(false)

	const toResults = () => {
		justSubmitted.add(attemptId)
		queryClient.removeQueries({ queryKey: ['attempt', attemptId] })
		void queryClient.invalidateQueries({ queryKey: ['attempts'] })
		void navigate({
			to: '/attempts/$attemptId/results',
			params: { attemptId },
			replace: true,
		})
	}
	const saver = useSaver(
		attemptId,
		() => toast.error(t('notSaved'), { id: 'save' }),
		error => {
			if (error.code === 'attempt_submitted') toResults()
			else if (error.code === 'attempt_not_found') {
				toast.error(t('gone'))
				void navigate({ to: '/', replace: true })
			} else toast.error(t('notSaved'), { id: 'save' })
		},
	)
	const failed = useFailedUnits(saver)

	const left = useSecondsLeft(out.attempt.deadline_at, out.now)

	async function submit(auto: boolean) {
		if (submitted.current) return
		submitted.current = true
		setSubmitting(true)
		await saver.settled()
		try {
			await data(
				client.POST('/api/attempts/{attempt_id}/submit', {
					params: { path: { attempt_id: attemptId } },
				}),
			)
		} catch (error) {
			if (!(
				error instanceof ApiError && error.code === 'attempt_submitted'
			)) {
				submitted.current = false
				setSubmitting(false)
				if (auto) setTimeout(() => void submit(true), 3000)
				else toast.error(t('submitFailed'))
				return
			}
		}
		saver.stop()
		haptic.success()
		toResults()
	}

	useEffect(() => {
		guardExam(true)
		return () => guardExam(false)
	}, [])
	const timeUp = left === 0
	const warn = left > 0 && left <= WARNING_SECONDS && !notes.warned
	const onTimeUp = useEffectEvent(() => void submit(true))
	const onWarn = useEffectEvent(() => {
		haptic.warning()
		toast(t('fiveMinutes'))
		updateNotes(notes => ({ ...notes, warned: true }))
	})
	useEffect(() => {
		if (timeUp) onTimeUp()
	}, [timeUp])
	useEffect(() => {
		if (warn) onWarn()
	}, [warn])

	const questions = out.questions
	const screens = buildScreens(questions)
	const index = Math.max(
		0,
		screens.findLastIndex(screen => screen.first <= q),
	)
	const screen = screens[index]
	const last = screen.first + screen.questions.length - 1
	const lastScreen = index === screens.length - 1

	useLayoutEffect(() => {
		window.scrollTo(0, 0)
	}, [index, check])

	const go = (number: number, toCheck = false) =>
		void navigate({
			search: { q: number, check: toCheck || undefined },
			replace: true,
		})

	const on: Answering = {
		answers,
		answer: (unit, value, wait) => {
			setAnswers(current => {
				const { [unit]: _, ...rest } = current
				return value === null ? rest : { ...rest, [unit]: value }
			})
			saver.save(unit, value, wait)
		},
		flush: unit => saver.flush(unit),
		crossed: key => notes.crossed[key] ?? [],
		toggleCross: (key, letter) =>
			updateNotes(notes => ({
				...notes,
				crossed: {
					...notes.crossed,
					[key]: toggle(notes.crossed[key] ?? [], letter),
				},
			})),
		flagged: slug => notes.flags.includes(slug),
		toggleFlag: slug =>
			updateNotes(notes => ({ ...notes, flags: toggle(notes.flags, slug) })),
	}

	const only = screen.questions.length === 1 ? screen.questions[0] : null
	const single = only && only.kind !== 'matching' ? only : null
	const choice = single?.kind === 'single_choice' ? single : null
	const move = check
		? {}
		: {
				previous:
					index > 0 ? () => go(screens[index - 1].first) : undefined,
				next: lastScreen
					? () => go(screen.first, true)
					: () => go(screens[index + 1].first),
			}
	useKeys(
		check
			? {}
			: {
					...move,
					flag: single ? () => on.toggleFlag(single.slug) : undefined,
					pick: choice
						? i => {
								const letter = letters(choice)[i]
								if (letter) pick(choice, letter, on)
							}
						: undefined,
				},
	)

	const cells: Cell[] = questions.map((question, i) => ({
		number: i + 1,
		base: 'bg-muted',
		over: 'bg-answer text-on-answer',
		fill: share(question, unit => unit in answers),
		flagged: notes.flags.includes(question.slug),
		alert: unitsOf(question).some(unit => failed.has(unit)),
	}))

	const timer = (
		<Timer
			left={left}
			hidden={notes.timerHidden}
			onToggle={() =>
				updateNotes(notes => ({
					...notes,
					timerHidden: !notes.timerHidden,
				}))
			}
		/>
	)

	if (check) {
		const unanswered = cells.filter(cell => cell.fill < 1).length
		const flagged = notes.flags.length
		return (
			<div className='flex min-h-dvh flex-col'>
				<TopBar timer={timer} title={out.attempt.test.title} />
				<main className='mx-auto flex w-full max-w-xl flex-1 flex-col gap-6 px-4 py-6'>
					<div className='flex flex-col items-center gap-4 text-center'>
						<h1 className='text-3xl font-black tracking-tight'>
							{t('checkTitle')}
						</h1>
						{unanswered + flagged > 0 ? (
							<dl className='flex justify-center gap-12'>
								{unanswered > 0 && (
									<Count value={unanswered} label={t('unanswered')} />
								)}
								{flagged > 0 && (
									<Count value={flagged} label={t('flagged')} />
								)}
							</dl>
						) : (
							<p className='text-lg font-semibold'>{t('allAnswered')}</p>
						)}
						<p className='text-pretty text-muted-foreground'>
							{t('final')}
						</p>
						{failed.size > 0 && (
							<p className='font-semibold text-wrong'>
								{t('notSavedYet')}
							</p>
						)}
					</div>
					<div className='rounded-3xl bg-card p-4'>
						<Grid cells={cells} onPick={number => go(number)} />
					</div>
				</main>
				<div className='sticky bottom-0 border-t bg-background'>
					<div className='mx-auto flex max-w-xl gap-2.5 px-4 pt-3 pb-[max(0.75rem,env(safe-area-inset-bottom))]'>
						<Button variant='outline' onClick={() => go(screen.first)}>
							<ChevronLeftIcon />
							{t('back')}
						</Button>
						<Button
							className='flex-1'
							disabled={submitting}
							onClick={() => void submit(false)}
						>
							{submitting && <Spinner />}
							{t('submit')}
						</Button>
					</div>
				</div>
			</div>
		)
	}

	const range =
		screen.first === last ? `${screen.first}` : `${screen.first}–${last}`
	const finish = (onDone?: () => void) => (
		<Button
			size='lg'
			className='w-full'
			onClick={() => {
				onDone?.()
				go(screen.first, true)
			}}
		>
			{t('finish')}
		</Button>
	)
	return (
		<div className='flex min-h-dvh flex-col'>
			<TopBar
				timer={timer}
				title={out.attempt.test.title}
				flag={single && <FlagButton slug={single.slug} on={on} />}
			/>
			<div className='mx-auto flex w-full max-w-6xl flex-1 gap-6 lg:px-6 lg:py-6'>
				<main
					lang={out.attempt.test.language}
					className='mx-auto w-full max-w-3xl min-w-0 flex-1 py-6 lg:rounded-3xl lg:bg-card lg:py-8'
				>
					<SwipeScreens
						count={screens.length}
						index={index}
						onSelect={i => go(screens[i].first)}
					>
						{i => (
							<AnswerScreen
								questions={screens[i].questions}
								first={screens[i].first}
								on={on}
							/>
						)}
					</SwipeScreens>
				</main>
				<aside className='hidden w-80 shrink-0 lg:block'>
					<div className='sticky top-24 flex flex-col gap-5 rounded-3xl bg-card p-5'>
						<Grid
							cells={cells}
							current={number =>
								number >= screen.first && number <= last
							}
							onPick={go}
						/>
						{finish()}
						<p className='text-center text-sm font-medium text-muted-foreground'>
							{t('keys')}
						</p>
					</div>
				</aside>
			</div>
			<NavBar
				position={`${range} / ${questions.length}`}
				onPrevious={move.previous}
				onNext={move.next}
				nextLabel={lastScreen ? t('finish') : undefined}
			>
				{close => (
					<div className='flex flex-col gap-5'>
						<Grid
							cells={cells}
							current={number =>
								number >= screen.first && number <= last
							}
							onPick={number => {
								close()
								go(number)
							}}
						/>
						{finish(close)}
					</div>
				)}
			</NavBar>
		</div>
	)
}

function TopBar({
	timer,
	title,
	flag,
}: {
	timer: React.ReactNode
	title: string
	flag?: React.ReactNode
}) {
	return (
		<header className='sticky top-0 z-10 border-b bg-background'>
			<div className='mx-auto grid h-15 max-w-3xl grid-cols-[1fr_auto_1fr] items-center gap-3 px-4 lg:max-w-6xl lg:px-6'>
				<div className='flex min-w-0 items-center gap-3'>
					<BackButton />
					<p className='hidden truncate font-bold text-muted-foreground lg:block'>
						{title}
					</p>
				</div>
				{timer}
				<div className='justify-self-end'>{flag}</div>
			</div>
		</header>
	)
}

function Count({ value, label }: { value: number; label: string }) {
	return (
		<div className='flex flex-col-reverse'>
			<dt className='font-semibold text-muted-foreground'>{label}</dt>
			<dd className='text-5xl font-black tabular-nums'>{value}</dd>
		</div>
	)
}
