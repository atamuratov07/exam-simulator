import { cn } from 'cn'

export type Cell = {
	number: number
	base: string
	over: string
	fill: number
	flagged?: boolean
	alert?: boolean
}

export function Grid({
	cells,
	current,
	onPick,
}: {
	cells: Cell[]
	current?: (number: number) => boolean
	onPick: (number: number) => void
}) {
	return (
		<div className='flex flex-wrap justify-center gap-2'>
			{cells.map(cell => (
				<button
					key={cell.number}
					type='button'
					aria-current={current?.(cell.number) || undefined}
					onClick={() => onPick(cell.number)}
					className={cn(
						'relative flex size-11 items-center justify-center rounded-xl font-bold tabular-nums transition-colors',
						cell.base,
						current?.(cell.number) &&
							'ring-[2.5px] ring-foreground ring-offset-2 ring-offset-card',
					)}
				>
					{cell.number}
					{cell.fill > 0 && (
						<span
							aria-hidden='true'
							className={cn(
								'absolute inset-0 flex items-center justify-center rounded-xl',
								cell.over,
							)}
							style={{
								clipPath: `inset(${(1 - cell.fill) * 100}% 0 0 0)`,
							}}
						>
							{cell.number}
						</span>
					)}
					{cell.flagged && (
						<span className='absolute top-[calc(var(--radius-xl)*0.29)] right-[calc(var(--radius-xl)*0.29)] size-3 translate-x-1/2 -translate-y-1/2 rounded-full bg-flag ring-2 ring-card' />
					)}
					{cell.alert && (
						<span className='absolute bottom-1 left-1/2 h-1 w-4 -translate-x-1/2 rounded-full bg-wrong ring-2 ring-card' />
					)}
				</button>
			))}
		</div>
	)
}
