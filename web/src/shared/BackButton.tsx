import { useRouter } from '@tanstack/react-router'
import { ChevronLeftIcon } from 'lucide-react'

import { catalog } from '@/shared/i18n'
import { goBack } from '@/shared/navigation'
import { hasTelegramBackButton } from '@/shared/telegram'
import { Button } from '@/shared/ui/button'

const t = catalog({ uz: { back: 'Orqaga' }, ru: { back: 'Назад' } })

export function BackButton() {
	const router = useRouter()
	if (hasTelegramBackButton()) return null
	return (
		<Button
			variant='secondary'
			size='icon'
			aria-label={t('back')}
			onClick={() => goBack(router)}
		>
			<ChevronLeftIcon />
		</Button>
	)
}
