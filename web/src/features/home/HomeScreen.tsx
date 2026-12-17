import { Link } from '@tanstack/react-router'
import { HistoryIcon, PlayIcon, Trash2Icon } from 'lucide-react'
import { useEffect, useState } from 'react'
import { toast } from 'sonner'

import { LanguageMenu } from '@/features/auth/LanguageMenu'
import { keepNotesOf } from '@/features/attempts/notes'
import { scoreText } from '@/features/attempts/score'
import {
	useAttempts,
	useDiscard,
	type OpenAttempt,
	type SubmittedAttempt,
} from '@/features/attempts/useAttempts'
import { catalog, language } from '@/shared/i18n'
import { Spinner } from '@/shared/Loading'
import { formatClock, useSecondsLeft } from '@/shared/time'
import {
	AlertDialog,
	AlertDialogAction,
	AlertDialogCancel,
	AlertDialogContent,
	AlertDialogDescription,
	AlertDialogFooter,
	AlertDialogHeader,
	AlertDialogTitle,
} from '@/shared/ui/alert-dialog'
import { Button } from '@/shared/ui/button'

import { TestCard } from '@/features/tests/TestCard'
import { useTests, type TestSummary } from '@/features/tests/useTests'

const t = catalog({
	uz: {
		history: 'Natijalar',
		tests: 'Testlar',
		timeLeft: '{time} qoldi',
		continue: 'Davom etish',
		discard: "O'chirish",
		discardTitle: "Urinish o'chirilsinmi?",
		discardText: "Javoblaringiz o'chadi va natija saqlanmaydi.",
		keep: 'Qoldirish',
		discardFailed: "O'chirib bo'lmadi. Qayta urinib ko'ring.",
		noTests: "Hozircha testlar yo'q.",
		loadFailed: "Yuklab bo'lmadi.",
		retry: 'Qayta urinish',
		loading: 'Yuklanmoqda',
	},
	ru: {
		history: 'Результаты',
		tests: 'Тесты',
		timeLeft: 'Осталось {time}',
		continue: 'Продолжить',
		discard: 'Удалить',
		discardTitle: 'Удалить попытку?',
		discardText: 'Ответы удалятся, и результат не сохранится.',
		keep: 'Оставить',
		discardFailed: 'Не получилось удалить. Попробуйте ещё раз.',
		noTests: 'Тестов пока нет.',
		loadFailed: 'Не получилось загрузить.',
		retry: 'Повторить',
		loading: 'Загрузка',
	},
})

const score = (attempt?: SubmittedAttempt) => attempt && scoreText(attempt)

type Group = { key: string; heading: string; tests: TestSummary[] }

function groupBySubject(tests: TestSummary[]): Group[] {
	const groups = new Map<string, Group>()
	for (const test of tests) {
		const key = `${test.exam.uz} ${test.subject.uz}`
		const group = groups.get(key) ?? {
			key,
			heading: `${test.exam[language()]} · ${test.subject[language()]}`,
			tests: [],
		}
		group.tests.push(test)
		groups.set(key, group)
	}
	return [...groups.values()]
}

export function HomeScreen() {
	const tests = useTests()
	const attempts = useAttempts()

	useEffect(() => {
		if (attempts.data)
			keepNotesOf(
				attempts.data.attempts
					.filter(a => a.state === 'open')
					.map(a => a.id),
			)
	}, [attempts.data])

	if (tests.isError || attempts.isError)
		return (
			<Screen>
				<div className='flex flex-col items-center gap-4 py-16 text-center'>
					<p>{t('loadFailed')}</p>
					<Button
						variant='outline'
						disabled={tests.isFetching || attempts.isFetching}
						onClick={() => {
							void tests.refetch()
							void attempts.refetch()
						}}
					>
						{(tests.isFetching || attempts.isFetching) && <Spinner />}
						{t('retry')}
					</Button>
				</div>
			</Screen>
		)
	if (!tests.data || !attempts.data)
		return (
			<Screen>
				<div
					role='status'
					className='grid animate-appear gap-3 sm:grid-cols-2'
				>
					{[0, 1, 2].map(i => (
						<div
							key={i}
							className='h-24 rounded-3xl bg-muted motion-safe:animate-pulse'
						/>
					))}
					<span className='sr-only'>{t('loading')}</span>
				</div>
			</Screen>
		)

	const open = attempts.data.attempts.filter(
		(attempt): attempt is OpenAttempt => attempt.state === 'open',
	)
	const openTests = new Set(open.map(attempt => attempt.test_id))
	const lastResult = new Map<number, SubmittedAttempt>()
	for (const attempt of attempts.data.attempts)
		if (attempt.state === 'submitted' && attempt.test_id !== null)
			if (!lastResult.has(attempt.test_id))
				lastResult.set(attempt.test_id, attempt)
	const groups = groupBySubject(
		tests.data.filter(test => !openTests.has(test.id)),
	)
	return (
		<Screen>
			{open.length > 0 && (
				<div className='grid gap-3 sm:grid-cols-2'>
					{open.map((attempt, i) => (
						<div
							key={attempt.id}
							className='grid motion-safe:animate-rise'
							style={{ '--i': i } as React.CSSProperties}
						>
							<InProgress attempt={attempt} now={attempts.data.now} />
						</div>
					))}
				</div>
			)}
			{groups.map(group => (
				<section key={group.key} className='flex flex-col gap-3'>
					<h2 className='px-1 font-extrabold text-balance sm:text-lg'>
						{group.heading}
					</h2>
					<div className='grid gap-3 sm:grid-cols-2'>
						{group.tests.map((test, i) => (
							<div
								key={test.id}
								className='grid motion-safe:animate-rise'
								style={
									{ '--i': open.length + i } as React.CSSProperties
								}
							>
								<TestCard
									test={test}
									score={score(lastResult.get(test.id))}
								/>
							</div>
						))}
					</div>
				</section>
			))}
			{tests.data.length === 0 && (
				<p className='py-16 text-center font-semibold text-muted-foreground'>
					{t('noTests')}
				</p>
			)}
		</Screen>
	)
}

function Screen({ children }: { children: React.ReactNode }) {
	return (
		<main className='mx-auto flex max-w-xl flex-col gap-6 px-4 pt-5 pb-[max(2rem,env(safe-area-inset-bottom))] sm:max-w-4xl'>
			<header className='flex items-center justify-between gap-3 ps-1'>
				<h1 className='text-2xl font-black tracking-tight'>{t('tests')}</h1>
				<div className='flex gap-2'>
					<Button
						variant='secondary'
						size='icon'
						aria-label={t('history')}
						nativeButton={false}
						render={<Link to='/history' />}
					>
						<HistoryIcon />
					</Button>
					<LanguageMenu />
				</div>
			</header>
			{children}
		</main>
	)
}

function InProgress({ attempt, now }: { attempt: OpenAttempt; now: string }) {
	const attempts = useAttempts()
	const discard = useDiscard()
	const [confirming, setConfirming] = useState(false)
	const left = useSecondsLeft(attempt.deadline_at, now)

	// Past the deadline the server submits it when the list is read again.
	if (left === 0 && !attempts.isFetching) void attempts.refetch()

	return (
		<div className='flex flex-col gap-4 rounded-3xl bg-card p-5'>
			<div className='flex flex-col gap-1'>
				<span
					lang={attempt.test.language}
					className='text-lg font-extrabold'
				>
					{attempt.test.title}
				</span>
				<span className='font-semibold text-muted-foreground tabular-nums'>
					{t('timeLeft', { time: formatClock(left) })}
				</span>
			</div>
			<div className='flex gap-2.5'>
				<Button
					className='flex-1 px-4'
					nativeButton={false}
					render={
						<Link
							to='/attempts/$attemptId'
							params={{ attemptId: attempt.id }}
						/>
					}
				>
					<PlayIcon />
					{t('continue')}
				</Button>
				<Button
					variant='destructive-outline'
					className='px-4'
					disabled={discard.isPending}
					onClick={() => setConfirming(true)}
				>
					{discard.isPending ? <Spinner /> : <Trash2Icon />}
					{t('discard')}
				</Button>
			</div>
			<AlertDialog open={confirming} onOpenChange={setConfirming}>
				<AlertDialogContent>
					<AlertDialogHeader>
						<AlertDialogTitle>{t('discardTitle')}</AlertDialogTitle>
						<AlertDialogDescription>
							{t('discardText')}
						</AlertDialogDescription>
					</AlertDialogHeader>
					<AlertDialogFooter>
						<AlertDialogCancel>{t('keep')}</AlertDialogCancel>
						<AlertDialogAction
							variant='destructive'
							onClick={() => {
								setConfirming(false)
								discard.mutate(attempt.id, {
									onError: () => toast.error(t('discardFailed')),
								})
							}}
						>
							<Trash2Icon />
							{t('discard')}
						</AlertDialogAction>
					</AlertDialogFooter>
				</AlertDialogContent>
			</AlertDialog>
		</div>
	)
}
