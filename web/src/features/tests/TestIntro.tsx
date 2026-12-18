import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
	Link,
	useNavigate,
	useParams,
	useRouteContext,
} from '@tanstack/react-router'
import { toast } from 'sonner'

import { ApiError, client, data } from '@/shared/api'
import { BackButton } from '@/shared/BackButton'
import { catalog, language } from '@/shared/i18n'
import { PageLoading, Spinner } from '@/shared/Loading'
import { formatDuration } from '@/shared/time'
import { Button } from '@/shared/ui/button'

import { ChannelGate } from './ChannelGate'
import { CONTENT_LANGUAGES } from './languages'
import { useTests } from './useTests'

const t = catalog({
	uz: {
		note: "Ilovani yopsangiz ham vaqt to'xtamaydi.",
		start: 'Boshlash',
		startFailed: "Boshlab bo'lmadi. Qayta urinib ko'ring.",
		notFound: "Bunday test yo'q.",
		home: 'Bosh sahifa',
		questions: { other: '{count} ta savol' },
		check: "A'zo bo'ldim",
		notJoined: "Siz hali a'zo bo'lmagansiz.",
	},
	ru: {
		note: 'Время идёт, даже если закрыть приложение.',
		start: 'Начать',
		startFailed: 'Не получилось начать. Попробуйте ещё раз.',
		notFound: 'Такого теста нет.',
		home: 'На главную',
		questions: {
			one: '{count} вопрос',
			few: '{count} вопроса',
			many: '{count} вопросов',
			other: '{count} вопроса',
		},
		check: 'Проверить подписку',
		notJoined: 'Вы ещё не подписались.',
	},
})

export function TestIntro() {
	const { testId } = useParams({ from: '/tests/$testId' })
	const tests = useTests()
	const queryClient = useQueryClient()
	const navigate = useNavigate()
	const name = useRouteContext({
		from: '/tests/$testId',
		select: context => context.me.first_name,
	})
	const channels = tests.data?.find(test => test.id === testId)?.channels ?? []
	// Only shows the gate; starting checks again. A failed check shows Start, as the server lets the student in then.
	const gate = useQuery({
		queryKey: ['gate', testId],
		queryFn: () =>
			data(
				client.GET('/api/tests/{test_id}/channels', {
					params: { path: { test_id: testId } },
				}),
			),
		enabled: channels.length > 0,
		retry: false,
	})
	const missing = gate.data?.missing ?? []
	const check = useMutation({
		mutationFn: () => gate.refetch(),
		onSuccess: result => {
			if (result.data?.missing.length) toast.error(t('notJoined'))
		},
	})
	const start = useMutation({
		mutationFn: () =>
			data(
				client.POST('/api/tests/{test_id}/attempts', {
					params: { path: { test_id: testId } },
				}),
			),
		onSuccess: attempt => {
			queryClient.setQueryData(['attempt', attempt.attempt.id], attempt)
			void queryClient.invalidateQueries({ queryKey: ['attempts'] })
			// Back from the exam leads home, not to a page that would start it again.
			void navigate({
				to: '/attempts/$attemptId',
				params: { attemptId: attempt.attempt.id },
				replace: true,
			})
		},
		onError: error => {
			// The student left a channel since the page checked.
			if (error instanceof ApiError && error.code === 'channels_required')
				void gate.refetch()
			else toast.error(t('startFailed'))
		},
	})

	if (!tests.data) return <PageLoading />
	const test = tests.data.find(test => test.id === testId)
	if (!test)
		return (
			<main className='flex min-h-dvh flex-col items-center justify-center gap-6 px-6 text-center'>
				<p className='text-lg'>{t('notFound')}</p>
				<Button
					variant='outline'
					nativeButton={false}
					render={<Link to='/' />}
				>
					{t('home')}
				</Button>
			</main>
		)

	return (
		<div className='flex min-h-dvh flex-col'>
			<header className='mx-auto flex h-17 w-full max-w-lg items-center px-4 empty:h-3'>
				<BackButton />
			</header>
			<main className='mx-auto flex w-full max-w-lg flex-1 flex-col gap-6 px-4 pb-[max(1.5rem,env(safe-area-inset-bottom))] sm:flex-none sm:pt-8'>
				<section className='overflow-hidden rounded-2xl motion-safe:animate-rise bg-card text-center shadow-[inset_0_0_0_1.5px_var(--color-test-edge)]'>
					<div className='flex flex-col gap-1.5 bg-test px-6 py-5 text-on-test'>
						<p className='text-[0.8125rem] font-semibold text-balance text-on-test/85 sm:text-sm'>
							{test.exam[language()]} · {test.subject[language()]}
						</p>
						<h1
							lang={test.language}
							className='text-xl font-black tracking-tight text-balance sm:text-2xl'
						>
							{test.title}
						</h1>
					</div>
					<div className='flex flex-col items-center gap-6 px-6 pt-7 pb-9'>
						<div className='flex flex-col gap-1'>
							<p className='text-2xl font-extrabold sm:text-3xl'>
								{formatDuration(test.duration_minutes * 60)}
							</p>
							<p className='text-lg font-bold text-muted-foreground sm:text-xl'>
								{t('questions', { count: test.question_count })}
							</p>
						</div>
						<p className='text-sm font-medium text-pretty text-muted-foreground sm:text-base'>
							{t('note')}
						</p>
						{(test.source || test.language !== language()) && (
							<div
								lang={test.language}
								className='flex flex-wrap items-center justify-center gap-2 text-sm font-semibold text-muted-foreground'
							>
								{test.source}
								{test.language !== language() && (
									<span className='rounded-md bg-muted px-2 py-0.5 text-foreground'>
										{CONTENT_LANGUAGES[test.language]}
									</span>
								)}
							</div>
						)}
					</div>
				</section>
				{missing.length > 0 ? (
					<>
						<ChannelGate
							name={name}
							channels={channels}
							missing={missing}
						/>
						<Button
							size='lg'
							className='mt-auto w-full sm:mt-0'
							disabled={check.isPending}
							onClick={() => check.mutate()}
						>
							{check.isPending && <Spinner />}
							{t('check')}
						</Button>
					</>
				) : (
					<Button
						size='lg'
						className='mt-auto w-full sm:mt-0'
						disabled={start.isPending || gate.isLoading}
						onClick={() => start.mutate()}
					>
						{(start.isPending || gate.isLoading) && <Spinner />}
						{t('start')}
					</Button>
				)}
			</main>
		</div>
	)
}
