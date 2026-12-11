import { cn } from 'cn'
import { BookmarkIcon, Undo2Icon, XIcon } from 'lucide-react'
import { useState } from 'react'

import { catalog } from '@/shared/i18n'
import { haptic } from '@/shared/telegram'
import { Button } from '@/shared/ui/button'

import { CrossOutIcon } from './CrossOutIcon'
import { Prompt, QuestionImage } from './QuestionContent'
import { pick, type Answering } from './answer'
import { letters, type Question } from './questions'

const t = catalog({
	uz: {
		crossOut: '{letter} variantini chiqarib tashlash',
		restore: '{letter} variantini qaytarish',
		clear: 'Javobni olib tashlash',
		flag: 'Belgilash',
		answerPlaceholder: 'Javob',
	},
	ru: {
		crossOut: 'Вычеркнуть вариант {letter}',
		restore: 'Вернуть вариант {letter}',
		clear: 'Убрать ответ',
		flag: 'Отметить',
		answerPlaceholder: 'Ответ',
	},
})

type Of<K extends Question['kind']> = Extract<Question, { kind: K }>
type ScreenProps<K extends Question['kind']> = {
	questions: Of<K>[]
	first: number
	on: Answering
}

const SCREENS: {
	[K in Question['kind']]: (props: ScreenProps<K>) => React.ReactNode
} = {
	single_choice: ({ questions: [question], on }) => (
		<SingleChoice question={question} on={on} />
	),
	matching: MatchingGroup,
	written: ({ questions: [question], on }) => (
		<Written question={question} on={on} />
	),
}

export function AnswerScreen({
	questions,
	first,
	on,
}: {
	questions: Question[]
	first: number
	on: Answering
}) {
	const Screen = SCREENS[questions[0].kind] as (
		props: ScreenProps<Question['kind']>,
	) => React.ReactNode
	return <Screen questions={questions as never} first={first} on={on} />
}

export function FlagButton({ slug, on }: { slug: string; on: Answering }) {
	const flagged = on.flagged(slug)
	return (
		<Button
			variant='ghost'
			size='icon'
			aria-label={t('flag')}
			aria-pressed={flagged}
			onClick={() => on.toggleFlag(slug)}
			className={cn('shrink-0', flagged && 'text-flag')}
		>
			<BookmarkIcon className={cn('size-6', flagged && 'fill-current')} />
		</Button>
	)
}

function SingleChoice({
	question,
	on,
}: {
	question: Of<'single_choice'>
	on: Answering
}) {
	const chosen = on.answers[question.unit]
	const crossed = on.crossed(question.unit)
	return (
		<div className='flex flex-col gap-6'>
			<QuestionImage image={question.image} />
			<Prompt
				text={question.prompt}
				className='text-lg leading-relaxed sm:text-xl'
			/>
			<div className='flex flex-col gap-3'>
				{letters(question).map((letter, index) => (
					<OptionRow
						key={letter}
						letter={letter}
						text={question.options?.[index]}
						selected={chosen === letter}
						crossed={crossed.includes(letter)}
						onSelect={() => pick(question, letter, on)}
						onClear={() => on.answer(question.unit, null)}
						onCross={() => on.toggleCross(question.unit, letter)}
					/>
				))}
			</div>
		</div>
	)
}

function OptionRow({
	letter,
	text,
	selected,
	crossed,
	onSelect,
	onClear,
	onCross,
}: {
	letter: string
	text?: string
	selected: boolean
	crossed: boolean
	onSelect: () => void
	onClear: () => void
	onCross: () => void
}) {
	return (
		<div
			className={cn(
				'flex min-h-15 items-stretch rounded-2xl border-2 bg-card shadow-[0_3px_0_var(--edge)] transition-[translate,border-color,background-color,box-shadow] [--edge:var(--border)] active:translate-y-0.5 active:shadow-[0_1px_0_var(--edge)]',
				selected && 'border-answer bg-answer-soft [--edge:var(--answer)]',
				crossed && '[--edge:transparent]',
			)}
		>
			<button
				type='button'
				aria-pressed={selected}
				onClick={onSelect}
				className={cn(
					'relative flex flex-1 items-center gap-3.5 py-3 ps-3 text-start',
					crossed &&
						'after:absolute after:inset-x-2 after:top-1/2 after:h-0.5 after:rounded-full after:bg-foreground/70',
				)}
			>
				<Letter letter={letter} selected={selected} crossed={crossed} />
				{text && (
					<span
						className={cn(
							'font-serif text-[1.0625rem] sm:text-lg',
							crossed && 'opacity-45',
						)}
					>
						{text}
					</span>
				)}
			</button>
			<button
				type='button'
				onClick={selected ? onClear : onCross}
				aria-label={t(
					selected ? 'clear' : crossed ? 'restore' : 'crossOut',
					{ letter },
				)}
				className='flex w-13 shrink-0 items-center justify-center text-muted-foreground hover:text-foreground'
			>
				{selected ? (
					<XIcon className='size-5' />
				) : crossed ? (
					<Undo2Icon className='size-5' />
				) : (
					<CrossOutIcon letter={letter} />
				)}
			</button>
		</div>
	)
}

function Letter({
	letter,
	selected,
	crossed = false,
	className,
}: {
	letter: string
	selected: boolean
	crossed?: boolean
	className?: string
}) {
	return (
		<span
			className={cn(
				'flex size-9 shrink-0 items-center justify-center rounded-full border-2 border-answer font-bold text-answer transition-colors',
				selected && 'bg-answer text-on-answer',
				crossed && 'opacity-45',
				className,
			)}
		>
			{letter}
		</span>
	)
}

function MatchingGroup({ questions, first, on }: ScreenProps<'matching'>) {
	const group = questions[0]
	const crossed = on.crossed(group.group)
	return (
		<div className='flex flex-col gap-6'>
			<QuestionImage image={group.image} />
			<Prompt
				text={group.intro}
				className='text-lg leading-relaxed sm:text-xl'
			/>
			{group.options && (
				<div className='flex flex-col divide-y overflow-hidden rounded-2xl border-2 bg-card'>
					{group.options.map((option, index) => {
						const letter = letters(group)[index]
						const isCrossed = crossed.includes(letter)
						return (
							<div
								key={letter}
								className={cn(
									'relative flex min-h-13 items-center gap-3 ps-4',
									isCrossed &&
										'after:absolute after:start-3 after:end-14 after:top-1/2 after:h-0.5 after:rounded-full after:bg-foreground/70',
								)}
							>
								<span
									className={cn(
										'w-5 shrink-0 font-bold text-answer',
										isCrossed && 'opacity-45',
									)}
								>
									{letter}
								</span>
								<span
									className={cn(
										'flex-1 py-2.5 font-serif text-[1.0625rem] sm:text-lg',
										isCrossed && 'opacity-45',
									)}
								>
									{option}
								</span>
								<button
									type='button'
									onClick={() => on.toggleCross(group.group, letter)}
									aria-label={t(isCrossed ? 'restore' : 'crossOut', {
										letter,
									})}
									className='flex h-13 w-13 shrink-0 items-center justify-center text-muted-foreground hover:text-foreground'
								>
									{isCrossed ? (
										<Undo2Icon className='size-5' />
									) : (
										<CrossOutIcon letter={letter} />
									)}
								</button>
							</div>
						)
					})}
				</div>
			)}
			{questions.map((question, index) => {
				const chosen = on.answers[question.unit]
				return (
					<section key={question.unit} className='flex flex-col gap-3'>
						<div className='flex items-start gap-2'>
							<span className='pt-2 text-lg font-extrabold tabular-nums'>
								{first + index}.
							</span>
							<Prompt
								text={question.prompt}
								className='flex-1 pt-2 text-lg'
							/>
							<FlagButton slug={question.slug} on={on} />
						</div>
						<div className='flex items-center gap-2'>
							{letters(question).map(letter => (
								<button
									key={letter}
									type='button'
									aria-pressed={chosen === letter}
									onClick={() => {
										haptic.select()
										on.answer(question.unit, letter)
									}}
									className='rounded-full p-0.5'
								>
									<Letter
										letter={letter}
										selected={chosen === letter}
										crossed={
											chosen !== letter && crossed.includes(letter)
										}
										className={cn(
											'size-11',
											chosen !== letter && 'bg-card',
										)}
									/>
								</button>
							))}
							{chosen && (
								<Button
									variant='ghost'
									size='icon'
									className='ms-auto text-muted-foreground'
									aria-label={t('clear')}
									onClick={() => on.answer(question.unit, null)}
								>
									<XIcon />
								</Button>
							)}
						</div>
					</section>
				)
			})}
		</div>
	)
}

function Written({ question, on }: { question: Of<'written'>; on: Answering }) {
	return (
		<div className='flex flex-col gap-6'>
			<QuestionImage image={question.image} />
			<Prompt
				text={question.prompt}
				className='text-lg leading-relaxed sm:text-xl'
			/>
			<div className='flex flex-col gap-5'>
				{question.parts.map(part => (
					<PartInput
						key={part.unit}
						part={part}
						single={question.parts.length === 1}
						on={on}
					/>
				))}
			</div>
		</div>
	)
}

function PartInput({
	part,
	single,
	on,
}: {
	part: Of<'written'>['parts'][number]
	single: boolean
	on: Answering
}) {
	const [value, setValue] = useState(on.answers[part.unit] ?? '')
	return (
		<label className='flex flex-col gap-2.5'>
			{(!single || part.prompt) && (
				<span className='flex gap-2 text-lg'>
					{!single && (
						<span className='font-extrabold'>{part.label})</span>
					)}
					<Prompt text={part.prompt} />
				</span>
			)}
			<input
				value={value}
				onChange={event => {
					setValue(event.target.value)
					on.answer(part.unit, event.target.value.trim() || null, 800)
				}}
				onBlur={() => on.flush(part.unit)}
				onKeyDown={event =>
					event.key === 'Enter' && event.currentTarget.blur()
				}
				placeholder={t('answerPlaceholder')}
				autoComplete='off'
				autoCorrect='off'
				autoCapitalize='off'
				spellCheck={false}
				enterKeyHint='done'
				className='h-14 rounded-2xl border-2 bg-card px-4 text-lg font-semibold outline-none placeholder:font-normal placeholder:text-muted-foreground focus:border-answer'
			/>
		</label>
	)
}
