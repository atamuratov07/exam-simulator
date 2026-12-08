import createClient from 'openapi-fetch'

import type { paths } from '../api/schema'

export class ApiError extends Error {
	readonly status: number
	readonly code: string

	constructor(status: number, code: string, message: string) {
		super(message)
		this.status = status
		this.code = code
	}
}

// In memory only: the app logs in again at every launch.
let token: string | null = null

export function setToken(value: string): void {
	token = value
}

export const client = createClient<paths>()

client.use({
	onRequest({ request }) {
		if (token) request.headers.set('Authorization', `Bearer ${token}`)
		return request
	},
})

// The schema documents only FastAPI's default error shape, so the body is read as untyped.
export async function data<T>(
	call: Promise<{ data?: T; error?: unknown; response: Response }>,
): Promise<T> {
	const { data, error, response } = await call
	if (error === undefined) return data as T
	const body = (error ?? {}) as { code?: unknown; message?: unknown }
	throw new ApiError(
		response.status,
		typeof body.code === 'string' ? body.code : 'unknown_error',
		typeof body.message === 'string' ? body.message : response.statusText,
	)
}
