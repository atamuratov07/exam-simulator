import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Link, useNavigate, useParams } from '@tanstack/react-router'
import { toast } from 'sonner'

import { client, data } from '@/shared/api'
import { BackButton } from '@/shared/BackButton'
import { catalog, language } from '@/shared/i18n'
import { PageLoading, Spinner } from '@/shared/Loading'
import { formatDuration } from '@/shared/time'
import { Button } from '@/shared/ui/button'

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
	},
})

export function TestIntro() {
	const { testId } = useParams({ from: '/tests/$testId' })
	const tests = useTests()
	const queryClient = useQueryClient()
	const navigate = useNavigate()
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
		onError: () => toast.error(t('startFailed')),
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
				<section className='relative flex overflow-hidden rounded-3xl bg-booklet text-on-booklet shadow-[inset_0_-4px_0_var(--color-booklet-edge)]'>
					<span
						aria-hidden='true'
						className='absolute inset-y-0 start-0 w-3.5 bg-booklet-spine shadow-[inset_-1.5px_0_0_var(--booklet-edge),inset_0_-4px_0_var(--booklet-edge)]'
					/>
					<div className='flex flex-1 flex-col items-center gap-7 px-8 pt-10 pb-11 text-center'>
						<div
							className='flex flex-col items-center gap-2'
							lang={test.language}
						>
							<h1 className='text-3xl font-black tracking-tight text-balance'>
								{test.title}
							</h1>
							{test.source && (
								<p className='font-semibold text-on-booklet/80'>
									{test.source}
								</p>
							)}
							{test.language !== language() && (
								<span className='rounded-md bg-on-booklet/15 px-2 py-0.5 text-sm font-semibold'>
									{CONTENT_LANGUAGES[test.language]}
								</span>
							)}
						</div>
						<span
							aria-hidden='true'
							className='h-0.5 w-16 rounded-full bg-on-booklet/25'
						/>
						<div className='flex flex-col gap-1'>
							<p className='text-3xl font-extrabold'>
								{formatDuration(test.duration_minutes * 60)}
							</p>
							<p className='text-xl font-bold text-on-booklet/75'>
								{t('questions', { count: test.question_count })}
							</p>
						</div>
						<p className='font-medium text-pretty text-on-booklet/75'>
							{t('note')}
						</p>
					</div>
				</section>
				<Button
					size='lg'
					className='mt-auto w-full sm:mt-0'
					disabled={start.isPending}
					onClick={() => start.mutate()}
				>
					{start.isPending && <Spinner />}
					{t('start')}
				</Button>
			</main>
		</div>
	)
}
