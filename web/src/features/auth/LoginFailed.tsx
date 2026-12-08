import { catalog } from '../../shared/i18n'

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

export function LoginFailed({ onRetry }: { onRetry: () => void }) {
	return (
		<main className='flex min-h-dvh flex-col items-center justify-center gap-6 px-6 text-center'>
			<p className='text-lg'>{t('message')}</p>
			<button
				type='button'
				onClick={onRetry}
				className='rounded-xl bg-button px-6 py-3 font-medium text-button-text shadow-sm transition active:scale-95 active:opacity-80'
			>
				{t('retry')}
			</button>
		</main>
	)
}
