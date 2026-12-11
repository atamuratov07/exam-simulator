import { ChevronLeftIcon, ChevronRightIcon, ChevronUpIcon } from 'lucide-react'
import { useState } from 'react'

import { catalog } from '@/shared/i18n'
import { Button } from '@/shared/ui/button'
import { Drawer, DrawerContent, DrawerTitle } from '@/shared/ui/drawer'

const t = catalog({
	uz: { previous: 'Oldingi', next: 'Keyingi', all: 'Savollar' },
	ru: { previous: 'Назад', next: 'Дальше', all: 'Вопросы' },
})

export function NavBar({
	position,
	onPrevious,
	onNext,
	nextLabel,
	children,
}: {
	position: string
	onPrevious?: () => void
	onNext?: () => void
	nextLabel?: string
	children: (close: () => void) => React.ReactNode
}) {
	const [open, setOpen] = useState(false)
	return (
		<nav className='sticky bottom-0 z-10 border-t bg-background'>
			<div className='mx-auto flex max-w-3xl items-center gap-2.5 px-4 pt-3 pb-[max(0.75rem,env(safe-area-inset-bottom))] lg:max-w-6xl lg:px-6'>
				<Button
					size='icon'
					className='size-12'
					aria-label={t('previous')}
					disabled={!onPrevious}
					onClick={onPrevious}
				>
					<ChevronLeftIcon />
				</Button>
				<Drawer open={open} onOpenChange={setOpen} showSwipeHandle>
					<Button
						variant='outline'
						className='h-12 flex-1 flex-col gap-0.5 pb-1 tabular-nums lg:hidden'
						onClick={() => setOpen(true)}
					>
						<ChevronUpIcon className='size-4 text-muted-foreground' />
						<span className='leading-none'>{position}</span>
					</Button>
					<DrawerContent className='mx-auto max-w-[35rem] rounded-t-3xl bg-card'>
						<DrawerTitle className='sr-only'>{t('all')}</DrawerTitle>
						<div className='overflow-y-auto px-4 pt-3 pb-[max(1rem,env(safe-area-inset-bottom))]'>
							{children(() => setOpen(false))}
						</div>
					</DrawerContent>
				</Drawer>
				<p className='hidden flex-1 text-center text-lg font-bold tabular-nums lg:block'>
					{position}
				</p>
				<Button
					size='icon'
					className='size-12'
					aria-label={nextLabel ?? t('next')}
					disabled={!onNext}
					onClick={onNext}
				>
					<ChevronRightIcon />
				</Button>
			</div>
		</nav>
	)
}
