import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { execSync } from 'node:child_process'
import path from 'node:path'
import { defineConfig, loadEnv } from 'vite'

export default defineConfig(({ mode }) => {
	// The repo's root .env, shared with the backend. Only its VITE_ variables reach the browser.
	const env = loadEnv(mode, '..', '')

	return {
		envDir: '..',
		define: { 'import.meta.env.VITE_RELEASE': JSON.stringify(release(env)) },
		plugins: [react(), tailwindcss()],
		resolve: { alias: { '@': path.resolve(import.meta.dirname, 'src') } },
		server: {
			allowedHosts: env.TUNNEL_HOST ? [env.TUNNEL_HOST] : [],
			proxy: {
				'/api': 'http://localhost:8000',
				'/media': 'http://localhost:8000',
				'/telegram': 'http://localhost:8000',
			},
		},
	}
})

// The same release as the backend's Sentry reports: SENTRY_RELEASE, or the git commit.
function release(env: Record<string, string>): string {
	if (env.SENTRY_RELEASE) return env.SENTRY_RELEASE
	try {
		return execSync('git rev-parse HEAD', { encoding: 'utf8' }).trim()
	} catch {
		return ''
	}
}
