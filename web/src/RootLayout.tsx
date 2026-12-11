import { Outlet, useLocation, useRouter } from '@tanstack/react-router'
import { useEffect } from 'react'

import { goBack } from '@/shared/navigation'
import { onBackButton, showBackButton } from '@/shared/telegram'
import { Toaster } from '@/shared/ui/sonner'

export function RootLayout() {
	const router = useRouter()
	const atHome = useLocation({ select: location => location.pathname === '/' })

	useEffect(() => showBackButton(!atHome), [atHome])
	useEffect(() => onBackButton(() => goBack(router)), [router])

	return (
		<>
			<Outlet />
			<Toaster />
		</>
	)
}
