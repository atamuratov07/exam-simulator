import type { useRouter } from '@tanstack/react-router'

export function goBack(router: ReturnType<typeof useRouter>): void {
	// After a reload the history before it isn't ours, so go home instead.
	if (router.history.canGoBack()) router.history.back()
	else void router.navigate({ to: '/', replace: true })
}
