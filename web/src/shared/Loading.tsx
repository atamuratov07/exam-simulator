import { cn } from 'cn'
import { LoaderCircleIcon } from 'lucide-react'

import { catalog } from '@/shared/i18n'

const t = catalog({
	uz: { loading: 'Yuklanmoqda' },
	ru: { loading: 'Загрузка' },
})

export function Spinner({ className }: { className?: string }) {
	return (
		<LoaderCircleIcon
			aria-hidden='true'
			className={cn('motion-safe:animate-spin', className)}
		/>
	)
}

export function PageLoading({ className }: { className?: string }) {
	return (
		<div
			role='status'
			className={cn(
				'flex min-h-dvh animate-appear items-center justify-center',
				className,
			)}
		>
			<Spinner className='size-8 text-muted-foreground' />
			<span className='sr-only'>{t('loading')}</span>
		</div>
	)
}
