import { cn } from 'cn'
import { TimerIcon, TimerOffIcon } from 'lucide-react'

import { catalog } from '@/shared/i18n'
import { formatClock } from '@/shared/time'
import { Button } from '@/shared/ui/button'

const t = catalog({
	uz: { show: "Vaqtni ko'rsatish", hide: 'Vaqtni yashirish' },
	ru: { show: 'Показать время', hide: 'Скрыть время' },
})

export const WARNING_SECONDS = 300

export function Timer({
	left,
	hidden,
	onToggle,
}: {
	left: number
	hidden: boolean
	onToggle: () => void
}) {
	const warning = left <= WARNING_SECONDS
	const shown = !hidden || warning
	return (
		<Button
			variant='ghost'
			aria-label={t(shown ? 'hide' : 'show')}
			onClick={onToggle}
			className={cn(
				'h-11 gap-1.5 rounded-xl px-3 font-extrabold tabular-nums sm:text-lg',
				warning && 'text-wrong motion-safe:animate-beat',
			)}
		>
			{shown ? <TimerIcon /> : <TimerOffIcon />}
			{shown && formatClock(left)}
		</Button>
	)
}
