import { useQuery } from '@tanstack/react-query'
import { ArrowRightIcon, CheckIcon } from 'lucide-react'

import { client, data } from '@/shared/api'
import { catalog } from '@/shared/i18n'
import { openInTelegram } from '@/shared/telegram'

const t = catalog({
	uz: {
		ask: {
			one: "{name}, testlar hamma uchun bepul qolishi uchun shu kanalga qo'shilib qo'ying.",
			other: "{name}, testlar hamma uchun bepul qolishi uchun shu kanallarga qo'shilib qo'ying.",
		},
		join: "Qo'shilish",
		joined: "A'zosiz",
	},
	ru: {
		ask: {
			one: '{name}, чтобы тесты оставались бесплатными для всех, пожалуйста, подпишитесь на этот канал.',
			other: '{name}, чтобы тесты оставались бесплатными для всех, пожалуйста, подпишитесь на эти каналы.',
		},
		join: 'Подписаться',
		joined: 'Вы подписаны',
	},
})

export function ChannelGate({
	name,
	channels,
	missing,
}: {
	name: string
	channels: string[]
	missing: string[]
}) {
	return (
		<section className='flex flex-col gap-3 motion-safe:animate-rise'>
			<p className='text-center font-semibold text-pretty'>
				{t('ask', { name, count: missing.length })}
			</p>
			{channels.map(channel => (
				<ChannelRow
					key={channel}
					channel={channel}
					joined={!missing.includes(channel)}
				/>
			))}
		</section>
	)
}

function ChannelRow({ channel, joined }: { channel: string; joined: boolean }) {
	const info = useQuery({
		queryKey: ['channel', channel],
		queryFn: () =>
			data(
				client.GET('/api/channels/{channel}', {
					params: { path: { channel } },
				}),
			),
		staleTime: 60 * 60 * 1000,
		retry: false,
	})
	const title = info.data?.title

	return (
		<button
			type='button'
			onClick={() => openInTelegram(`https://t.me/${channel.slice(1)}`)}
			className='flex w-full items-center gap-3 rounded-2xl border-2 border-border bg-card px-3 py-2.5 text-start outline-none transition-transform focus-visible:ring-3 focus-visible:ring-ring/40 active:translate-y-px'
		>
			<span className='relative grid size-11 shrink-0 place-items-center overflow-hidden rounded-full bg-channel text-lg font-bold text-on-channel'>
				{channel.charAt(1).toUpperCase()}
				{info.data?.photo && (
					<img
						src={info.data.photo}
						alt=''
						className='absolute inset-0 size-full object-cover motion-safe:animate-in motion-safe:fade-in motion-safe:duration-300'
					/>
				)}
			</span>
			<span className='flex min-w-0 flex-1 flex-col leading-tight'>
				<span className='truncate font-bold'>{title ?? channel}</span>
				{title && (
					<span className='truncate text-sm text-muted-foreground'>
						{channel}
					</span>
				)}
			</span>
			{joined ? (
				<span className='grid size-8 shrink-0 place-items-center rounded-full bg-muted text-muted-foreground'>
					<CheckIcon className='size-4.5' aria-label={t('joined')} />
				</span>
			) : (
				<span className='grid h-8 min-w-8 shrink-0 place-items-center rounded-full bg-channel px-2 text-sm font-bold text-on-channel min-[360px]:px-3.5'>
					<span className='hidden min-[360px]:inline'>{t('join')}</span>
					<ArrowRightIcon
						className='size-4.5 min-[360px]:hidden'
						aria-label={t('join')}
					/>
				</span>
			)}
		</button>
	)
}
