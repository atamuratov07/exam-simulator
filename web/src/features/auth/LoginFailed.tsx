import { catalog } from '@/shared/i18n'
import { Spinner } from '@/shared/Loading'
import { Button } from '@/shared/ui/button'

const t = catalog({
	uz: {
		message: "Kirib bo'lmadi. Birozdan keyin qayta urinib ko'ring.",
		retry: 'Qayta urinish',
	},
	ru: {
		message: 'Не получилось войти. Попробуйте ещё раз чуть позже.',
		retry: 'Повторить',
	},
})

export function LoginFailed({
	retrying,
	onRetry,
}: {
	retrying: boolean
	onRetry: () => void
}) {
	return (
		<main className='flex min-h-dvh flex-col items-center justify-center gap-6 px-6 text-center'>
			<p className='text-lg'>{t('message')}</p>
			<Button size='lg' disabled={retrying} onClick={onRetry}>
				{retrying && <Spinner />}
				{t('retry')}
			</Button>
		</main>
	)
}
