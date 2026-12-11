import { cn } from 'cn'
import { MaximizeIcon } from 'lucide-react'
import { lazy, Suspense, useState } from 'react'

import { catalog } from '@/shared/i18n'

import { paragraphs, type QuestionImage as Image } from './questions'

const ImageViewer = lazy(() => import('./ImageViewer'))

const t = catalog({
	uz: { zoom: 'Rasmni kattalashtirish' },
	ru: { zoom: 'Увеличить картинку' },
})

export function Prompt({
	text,
	className,
}: {
	text: string | null
	className?: string
}) {
	if (!text) return null
	return (
		<div className={cn('font-serif font-semibold', className)}>
			{paragraphs(text).map((line, index) => (
				<p key={index} className='mt-3 first:mt-0'>
					{line}
				</p>
			))}
		</div>
	)
}

export function QuestionImage({ image }: { image: Image | null }) {
	const [open, setOpen] = useState(false)
	const [loaded, setLoaded] = useState(false)
	if (!image) return null
	const ratio = image.width / image.height
	return (
		<>
			<button
				type='button'
				aria-label={t('zoom')}
				onClick={() => setOpen(true)}
				className={cn(
					'relative mx-auto block overflow-hidden rounded-2xl',
					loaded ? 'bg-white' : 'bg-muted motion-safe:animate-pulse',
				)}
				style={{
					aspectRatio: `${image.width} / ${image.height}`,
					width: `min(100%, ${image.width}px, calc(60dvh * ${ratio}))`,
				}}
			>
				<img
					src={image.url}
					alt=''
					width={image.width}
					height={image.height}
					onLoad={() => setLoaded(true)}
					className='size-full'
				/>
				<span className='absolute right-2 bottom-2 flex size-9 items-center justify-center rounded-full bg-black/55 text-white'>
					<MaximizeIcon className='size-4.5' />
				</span>
			</button>
			{open && (
				<Suspense>
					<ImageViewer image={image} onClose={() => setOpen(false)} />
				</Suspense>
			)}
		</>
	)
}
