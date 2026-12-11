import { Dialog } from '@base-ui/react/dialog'
import { ShrinkIcon, XIcon, ZoomInIcon, ZoomOutIcon } from 'lucide-react'
import { useEffect, useRef } from 'react'
import {
	TransformComponent,
	TransformWrapper,
	useControls,
} from 'react-zoom-pan-pinch'

import { catalog } from '@/shared/i18n'

import type { QuestionImage } from './questions'

const t = catalog({
	uz: {
		close: 'Yopish',
		zoomIn: 'Kattalashtirish',
		zoomOut: 'Kichiklashtirish',
		fit: "Ekranga sig'dirish",
	},
	ru: {
		close: 'Закрыть',
		zoomIn: 'Приблизить',
		zoomOut: 'Отдалить',
		fit: 'Вписать в экран',
	},
})

const control =
	'flex size-12 items-center justify-center rounded-full text-white outline-none transition-colors hover:bg-white/15 focus-visible:bg-white/25 active:bg-white/25'

export default function ImageViewer({
	image,
	onClose,
}: {
	image: QuestionImage
	onClose: () => void
}) {
	return (
		<Dialog.Root open onOpenChange={open => !open && onClose()}>
			<Dialog.Portal>
				<Dialog.Backdrop className='fixed inset-0 z-50 bg-black duration-200 data-open:animate-in data-open:fade-in-0' />
				<Dialog.Popup className='fixed inset-0 z-50 duration-200 outline-none data-open:animate-in data-open:zoom-in-95 data-open:fade-in-0'>
					<TransformWrapper
						centerOnInit
						maxScale={6}
						doubleClick={{ mode: 'toggle', step: 1.5 }}
					>
						<Viewer image={image} onClose={onClose} />
					</TransformWrapper>
					<Dialog.Close
						aria-label={t('close')}
						className={`${control} absolute top-[max(0.75rem,env(safe-area-inset-top))] right-3 bg-white/15`}
					>
						<XIcon className='size-6' />
					</Dialog.Close>
				</Dialog.Popup>
			</Dialog.Portal>
		</Dialog.Root>
	)
}

function Viewer({
	image,
	onClose,
}: {
	image: QuestionImage
	onClose: () => void
}) {
	const { zoomIn, zoomOut, resetTransform } = useControls()
	const pressed = useRef<{ x: number; y: number } | null>(null)

	useEffect(() => {
		const onKey = (event: KeyboardEvent) => {
			if (event.ctrlKey || event.metaKey || event.altKey) return
			if (event.key === '+' || event.key === '=') void zoomIn()
			else if (event.key === '-') void zoomOut()
			else if (event.key === '0') void resetTransform()
		}
		window.addEventListener('keydown', onKey)
		return () => window.removeEventListener('keydown', onKey)
	}, [zoomIn, zoomOut, resetTransform])

	return (
		<>
			<div
				className='size-full'
				onPointerDown={event => {
					pressed.current = { x: event.clientX, y: event.clientY }
				}}
				onClick={event => {
					// A tap beside the image closes it; the end of a drag doesn't.
					const start = pressed.current
					const moved =
						!start ||
						Math.hypot(event.clientX - start.x, event.clientY - start.y) >
							6
					if (!moved && !(event.target instanceof HTMLImageElement))
						onClose()
				}}
			>
				<TransformComponent
					wrapperClass='!size-full'
					contentClass='!size-full flex items-center justify-center'
				>
					<img
						src={image.url}
						alt=''
						style={{
							aspectRatio: `${image.width} / ${image.height}`,
							width: `min(100vw - 1.5rem, (100dvh - 9rem) * ${image.width / image.height})`,
						}}
					/>
				</TransformComponent>
			</div>
			<div className='absolute bottom-[max(1rem,env(safe-area-inset-bottom))] left-1/2 flex -translate-x-1/2 gap-1 rounded-full bg-white/15 p-1 backdrop-blur'>
				<button
					type='button'
					aria-label={t('zoomOut')}
					onClick={() => void zoomOut()}
					className={control}
				>
					<ZoomOutIcon className='size-6' />
				</button>
				<button
					type='button'
					aria-label={t('fit')}
					onClick={() => void resetTransform()}
					className={control}
				>
					<ShrinkIcon className='size-6' />
				</button>
				<button
					type='button'
					aria-label={t('zoomIn')}
					onClick={() => void zoomIn()}
					className={control}
				>
					<ZoomInIcon className='size-6' />
				</button>
			</div>
		</>
	)
}
