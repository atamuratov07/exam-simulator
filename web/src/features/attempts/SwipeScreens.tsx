import { cn } from 'cn'
import { useEffect, useEffectEvent, useLayoutEffect, useRef } from 'react'

const EDGE = 24
const SHIFT = 0.3
const MS = 220
const EASE = 'cubic-bezier(0.2, 0.7, 0.3, 1)'

const still = () => matchMedia('(prefers-reduced-motion: reduce)').matches
const clamp = (value: number) => Math.min(1, Math.max(0, value))

export function SwipeScreens({
	count,
	index,
	onSelect,
	children,
}: {
	count: number
	index: number
	onSelect: (index: number) => void
	children: (index: number) => React.ReactNode
}) {
	const root = useRef<HTMLDivElement>(null)
	const slides = useRef(new Map<number, HTMLDivElement>())
	const shown = useRef(index)
	const handoff = useRef<Keyframe | null>(null)

	useLayoutEffect(() => {
		const before = shown.current
		shown.current = index
		for (const slide of slides.current.values())
			slide.removeAttribute('style')
		const from = handoff.current
		handoff.current = null
		if (still() || (!from && Math.abs(index - before) !== 1)) return
		const side = index > before ? 1 : -1
		slides.current.get(index)?.animate(
			[
				from ?? {
					opacity: 0,
					transform: `translateX(${side * SHIFT * 100}%)`,
				},
				{ opacity: 1, transform: 'none' },
			],
			{ duration: MS, easing: EASE },
		)
	}, [index])

	const select = useEffectEvent((next: number) => onSelect(next))

	useEffect(() => {
		const element = root.current
		if (!element) return
		let drag: {
			x: number
			y: number
			dx: number
			horizontal?: boolean
			lastX: number
			lastTime: number
			speed: number
		} | null = null

		// Neighbours are fixed layers placed where the content starts with the
		// page scrolled to the top, which is where the screen lands once chosen.
		const lift = () => {
			const box = element.getBoundingClientRect()
			const top = box.top + window.scrollY
			for (const [i, slide] of slides.current) {
				if (i === shown.current) continue
				slide.style.top = `${top}px`
				slide.style.left = `${box.left}px`
				slide.style.width = `${box.width}px`
			}
		}

		const place = (dx: number, animate = false) => {
			const width = element.clientWidth
			const current = slides.current.get(shown.current)
			const target = slides.current.get(shown.current + (dx < 0 ? 1 : -1))
			const share = Math.min(1, Math.abs(dx) / width)
			const transition = animate
				? `transform ${MS}ms ${EASE}, opacity ${MS}ms ${EASE}`
				: 'none'
			for (const slide of slides.current.values()) {
				slide.style.transition = transition
				if (slide !== current && slide !== target) slide.style.opacity = '0'
			}
			if (current) {
				current.style.transform = `translateX(${dx * 0.25}px)`
				current.style.opacity = target
					? String(clamp(1 - share / 0.35))
					: ''
			}
			if (target) {
				const shift = (dx < 0 ? 1 : -1) * (1 - share) * SHIFT * width
				target.style.visibility = 'visible'
				target.style.transform = `translateX(${shift}px)`
				// Clip to the column, which a fixed layer doesn't do by itself.
				target.style.clipPath = `inset(0 ${Math.max(0, shift)}px 0 ${Math.max(0, -shift)}px)`
				target.style.opacity = String(clamp((share - 0.3) / 0.5))
			}
		}

		const start = (event: TouchEvent) => {
			const touch = event.touches[0]
			const ignored =
				event.touches.length > 1 ||
				// Swipes from the screen's edge belong to the system's back gesture.
				touch.clientX < EDGE ||
				touch.clientX > window.innerWidth - EDGE ||
				(event.target instanceof Element &&
					event.target.closest('input, textarea, select'))
			drag = ignored
				? null
				: {
						x: touch.clientX,
						y: touch.clientY,
						dx: 0,
						lastX: touch.clientX,
						lastTime: event.timeStamp,
						speed: 0,
					}
		}

		const move = (event: TouchEvent) => {
			if (!drag) return
			const touch = event.touches[0]
			const dx = touch.clientX - drag.x
			const dy = touch.clientY - drag.y
			if (drag.horizontal === undefined) {
				if (Math.max(Math.abs(dx), Math.abs(dy)) < 10) return
				drag.horizontal = Math.abs(dx) > Math.abs(dy) * 1.2
				if (!drag.horizontal) {
					drag = null
					return
				}
				lift()
			}
			const elapsed = event.timeStamp - drag.lastTime
			if (elapsed > 0) drag.speed = (touch.clientX - drag.lastX) / elapsed
			drag.lastX = touch.clientX
			drag.lastTime = event.timeStamp
			drag.dx = dx
			place(dx)
		}

		const end = () => {
			if (!drag?.horizontal) {
				drag = null
				return
			}
			const { dx, speed } = drag
			drag = null
			element.addEventListener('click', swallow, {
				capture: true,
				once: true,
			})
			setTimeout(
				() => element.removeEventListener('click', swallow, true),
				400,
			)
			const next = shown.current + (dx < 0 ? 1 : -1)
			const flung =
				Math.abs(speed) > 0.4 && Math.sign(speed) === Math.sign(dx)
			const target = slides.current.get(next)
			if (
				target &&
				(Math.abs(dx) > element.clientWidth * 0.3 ||
					(flung && Math.abs(dx) > 30))
			) {
				handoff.current = {
					opacity: target.style.opacity,
					transform: target.style.transform,
				}
				select(next)
				return
			}
			place(0, true)
			setTimeout(() => {
				if (drag) return
				for (const [i, slide] of slides.current)
					if (i !== shown.current) slide.removeAttribute('style')
			}, MS)
		}

		element.addEventListener('touchstart', start, { passive: true })
		element.addEventListener('touchmove', move, { passive: true })
		element.addEventListener('touchend', end)
		element.addEventListener('touchcancel', end)
		return () => {
			element.removeEventListener('touchstart', start)
			element.removeEventListener('touchmove', move)
			element.removeEventListener('touchend', end)
			element.removeEventListener('touchcancel', end)
		}
	}, [])

	return (
		<div ref={root} className='touch-pan-y touch-pinch-zoom overflow-x-clip'>
			{[index - 1, index, index + 1]
				.filter(i => i >= 0 && i < count)
				.map(i => (
					<div
						key={i}
						ref={slide => {
							if (!slide) return
							slides.current.set(i, slide)
							return () => {
								slides.current.delete(i)
							}
						}}
						aria-hidden={i !== index || undefined}
						inert={i !== index}
						className={cn(
							'px-4 lg:px-8',
							i !== index &&
								'pointer-events-none invisible fixed top-0 left-0 w-full opacity-0',
						)}
					>
						{children(i)}
					</div>
				))}
		</div>
	)
}

function swallow(event: Event) {
	event.stopPropagation()
	event.preventDefault()
}
