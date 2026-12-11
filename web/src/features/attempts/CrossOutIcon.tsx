export function CrossOutIcon({ letter }: { letter: string }) {
	return (
		<svg viewBox='0 0 28 28' className='size-7' aria-hidden='true'>
			<circle
				cx='14'
				cy='14'
				r='10'
				fill='none'
				stroke='currentColor'
				strokeWidth='1.75'
			/>
			<text
				x='14'
				y='14'
				textAnchor='middle'
				dominantBaseline='central'
				fontSize='12'
				fontWeight='600'
				fill='currentColor'
			>
				{letter}
			</text>
			<line
				x1='1.5'
				y1='14'
				x2='26.5'
				y2='14'
				stroke='currentColor'
				strokeWidth='2'
				strokeLinecap='round'
			/>
		</svg>
	)
}
