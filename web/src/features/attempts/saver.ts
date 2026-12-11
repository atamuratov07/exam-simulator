import { useEffect, useState, useSyncExternalStore } from 'react'

import { ApiError, client, data } from '@/shared/api'

const MAX_DELAY = 10_000

export class Saver {
	private latest = new Map<string, string | null>()
	private sending = new Set<string>()
	private timers = new Map<string, number>()
	private delay = 1000
	private listeners = new Set<() => void>()
	private stopped = false
	failed: ReadonlySet<string> = new Set()

	private attemptId: number
	private onFailure: () => void
	private onFatal: (error: ApiError) => void

	constructor(
		attemptId: number,
		onFailure: () => void,
		onFatal: (error: ApiError) => void,
	) {
		this.attemptId = attemptId
		this.onFailure = onFailure
		this.onFatal = onFatal
	}

	save(unit: string, value: string | null, wait = 0): void {
		this.latest.set(unit, value)
		this.schedule(unit, wait)
	}

	flush(unit: string): void {
		if (this.timers.has(unit)) this.schedule(unit, 0)
	}

	flushAll(): void {
		for (const unit of [...this.timers.keys()]) this.schedule(unit, 0)
	}

	async settled(): Promise<void> {
		this.flushAll()
		while (!this.stopped && (this.latest.size > 0 || this.sending.size > 0))
			await new Promise<void>(resolve => {
				const done = () => {
					this.listeners.delete(done)
					resolve()
				}
				this.listeners.add(done)
			})
	}

	stop(): void {
		this.stopped = true
		for (const timer of this.timers.values()) clearTimeout(timer)
		this.notify()
	}

	subscribe = (listener: () => void) => {
		this.listeners.add(listener)
		return () => void this.listeners.delete(listener)
	}

	private schedule(unit: string, wait: number): void {
		clearTimeout(this.timers.get(unit))
		this.timers.delete(unit)
		if (wait === 0) void this.send(unit)
		else
			this.timers.set(
				unit,
				window.setTimeout(() => {
					this.timers.delete(unit)
					void this.send(unit)
				}, wait),
			)
	}

	private async send(unit: string): Promise<void> {
		if (this.stopped || this.sending.has(unit) || !this.latest.has(unit))
			return
		const value = this.latest.get(unit)!
		this.sending.add(unit)
		try {
			await data(
				client.PUT('/api/attempts/{attempt_id}/answers', {
					params: { path: { attempt_id: this.attemptId } },
					body: { unit, value },
				}),
			)
			if (this.latest.get(unit) === value) this.latest.delete(unit)
			this.setFailed(unit, false)
			this.delay = 1000
		} catch (error) {
			if (
				error instanceof ApiError &&
				error.status !== 429 &&
				error.status < 500
			) {
				this.latest.delete(unit)
				this.setFailed(unit, false)
				if (error.code !== 'bad_answer') this.stop()
				this.onFatal(error)
			} else {
				this.setFailed(unit, true)
				this.onFailure()
				this.schedule(unit, this.delay)
				this.delay = Math.min(this.delay * 2, MAX_DELAY)
			}
		} finally {
			this.sending.delete(unit)
			if (this.latest.has(unit) && !this.timers.has(unit))
				void this.send(unit)
			this.notify()
		}
	}

	private setFailed(unit: string, failed: boolean): void {
		const next = new Set(this.failed)
		if (failed) next.add(unit)
		else next.delete(unit)
		this.failed = next
	}

	private notify(): void {
		for (const listener of [...this.listeners]) listener()
	}
}

export function useSaver(
	attemptId: number,
	onFailure: () => void,
	onFatal: (error: ApiError) => void,
): Saver {
	const [saver] = useState(() => new Saver(attemptId, onFailure, onFatal))
	useEffect(() => () => saver.flushAll(), [saver])
	return saver
}

export function useFailedUnits(saver: Saver): ReadonlySet<string> {
	return useSyncExternalStore(saver.subscribe, () => saver.failed)
}
