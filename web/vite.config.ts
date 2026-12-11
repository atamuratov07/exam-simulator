import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import path from 'node:path'
import { defineConfig, loadEnv } from 'vite'

export default defineConfig(({ mode }) => {
	// The repo's root .env, shared with the backend. Only read here, never sent to the browser.
	const env = loadEnv(mode, '..', '')

	return {
		plugins: [react(), tailwindcss()],
		resolve: { alias: { '@': path.resolve(import.meta.dirname, 'src') } },
		server: {
			allowedHosts: env.TUNNEL_HOST ? [env.TUNNEL_HOST] : [],
			proxy: {
				'/api': 'http://localhost:8000',
				'/media': 'http://localhost:8000',
			},
		},
	}
})
