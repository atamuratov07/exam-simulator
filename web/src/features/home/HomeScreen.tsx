import { catalog } from '../../shared/i18n'

const t = catalog({
	uz: { greeting: 'Salom, {name}' },
	ru: { greeting: 'Привет, {name}' },
})

export function HomeScreen({ firstName }: { firstName: string }) {
	return (
		<main className='px-5 pt-8'>
			<h1 className='text-3xl font-semibold'>
				{t('greeting', { name: firstName })}
			</h1>
		</main>
	)
}
