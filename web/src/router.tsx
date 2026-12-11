import {
	createRootRouteWithContext,
	createRoute,
	createRouter,
	lazyRouteComponent,
} from '@tanstack/react-router'

import type { Me } from '@/features/auth/useSession'
import { HomeScreen } from '@/features/home/HomeScreen'
import { PageLoading } from '@/shared/Loading'

import { RootLayout } from './RootLayout'

const rootRoute = createRootRouteWithContext<{ me: Me }>()({
	component: RootLayout,
})

const id = {
	parse: (raw: string) => Number(raw),
	stringify: (value: number) => String(value),
}

const homeRoute = createRoute({
	getParentRoute: () => rootRoute,
	path: '/',
	component: HomeScreen,
})

const testRoute = createRoute({
	getParentRoute: () => rootRoute,
	path: '/tests/$testId',
	params: {
		parse: ({ testId }) => ({ testId: id.parse(testId) }),
		stringify: ({ testId }) => ({ testId: id.stringify(testId) }),
	},
	component: lazyRouteComponent(
		() => import('@/features/tests/TestIntro'),
		'TestIntro',
	),
})

const attemptParams = {
	parse: ({ attemptId }: { attemptId: string }) => ({
		attemptId: id.parse(attemptId),
	}),
	stringify: ({ attemptId }: { attemptId: number }) => ({
		attemptId: id.stringify(attemptId),
	}),
}

const examRoute = createRoute({
	getParentRoute: () => rootRoute,
	path: '/attempts/$attemptId',
	params: attemptParams,
	validateSearch: (
		search: Record<string, unknown>,
	): { q?: number; check?: true } => ({
		q: Number(search.q) || undefined,
		check: search.check === true || undefined,
	}),
	component: lazyRouteComponent(
		() => import('@/features/attempts/ExamScreen'),
		'ExamScreen',
	),
})

const resultsRoute = createRoute({
	getParentRoute: () => rootRoute,
	path: '/attempts/$attemptId/results',
	params: attemptParams,
	component: lazyRouteComponent(
		() => import('@/features/attempts/ResultsScreen'),
		'ResultsScreen',
	),
})

const reviewRoute = createRoute({
	getParentRoute: () => rootRoute,
	path: '/attempts/$attemptId/review',
	params: attemptParams,
	validateSearch: (
		search: Record<string, unknown>,
	): { q?: number; mistakes?: true; topic?: string } => ({
		q: Number(search.q) || undefined,
		mistakes: search.mistakes === true || undefined,
		topic: typeof search.topic === 'string' ? search.topic : undefined,
	}),
	component: lazyRouteComponent(
		() => import('@/features/attempts/ReviewScreen'),
		'ReviewScreen',
	),
})

const historyRoute = createRoute({
	getParentRoute: () => rootRoute,
	path: '/history',
	component: lazyRouteComponent(
		() => import('@/features/attempts/HistoryScreen'),
		'HistoryScreen',
	),
})

export const router = createRouter({
	routeTree: rootRoute.addChildren([
		homeRoute,
		testRoute,
		examRoute,
		resultsRoute,
		reviewRoute,
		historyRoute,
	]),
	context: { me: undefined! },
	defaultPendingComponent: PageLoading,
})

declare module '@tanstack/react-router' {
	interface Register {
		router: typeof router
	}
}
