import { useMutation } from '@tanstack/react-query'
import { LanguagesIcon } from 'lucide-react'
import { toast } from 'sonner'

import { client, data } from '@/shared/api'
import { catalog, setLanguage, useLanguage, type Language } from '@/shared/i18n'
import { Button } from '@/shared/ui/button'
import {
	DropdownMenu,
	DropdownMenuContent,
	DropdownMenuRadioGroup,
	DropdownMenuRadioItem,
	DropdownMenuTrigger,
} from '@/shared/ui/dropdown-menu'

const t = catalog({
	uz: {
		language: 'Til',
		notSaved: "Tilni saqlab bo'lmadi. Keyingi safar yana tanlang.",
	},
	ru: {
		language: 'Язык',
		notSaved:
			'Не получилось сохранить язык. В следующий раз выберите его снова.',
	},
})

const NAMES: Record<Language, string> = { uz: "O'zbekcha", ru: 'Русский' }

function isLanguage(value: unknown): value is Language {
	return value === 'uz' || value === 'ru'
}

export function LanguageMenu() {
	const current = useLanguage()
	const save = useMutation({
		mutationFn: (language: Language) =>
			data(client.PUT('/api/me/language', { body: { language } })),
		onError: () => toast.error(t('notSaved')),
	})

	return (
		<DropdownMenu>
			<DropdownMenuTrigger
				render={
					<Button
						variant='secondary'
						size='icon'
						aria-label={t('language')}
					/>
				}
			>
				<LanguagesIcon />
			</DropdownMenuTrigger>
			<DropdownMenuContent align='end'>
				<DropdownMenuRadioGroup
					value={current}
					onValueChange={(value: unknown) => {
						if (!isLanguage(value) || value === current) return
						setLanguage(value)
						save.mutate(value)
					}}
				>
					{Object.entries(NAMES).map(([value, name]) => (
						<DropdownMenuRadioItem key={value} value={value} lang={value}>
							{name}
						</DropdownMenuRadioItem>
					))}
				</DropdownMenuRadioGroup>
			</DropdownMenuContent>
		</DropdownMenu>
	)
}
