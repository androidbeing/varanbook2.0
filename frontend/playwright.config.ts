import { defineConfig } from '@playwright/test'

// Every flow is tested on a phone, a tablet and a computer. The server is
// played by e2e/server.ts, so no test needs a database or the network.
const sizes = {
  phone: { width: 390, height: 844 },
  tablet: { width: 768, height: 1024 },
  desktop: { width: 1280, height: 800 },
}

export default defineConfig({
  testDir: './e2e',
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  use: { baseURL: 'http://localhost:4173' },
  projects: Object.entries(sizes).map(([name, viewport]) => ({ name, use: { viewport } })),
  webServer: {
    command: 'npx vite build --outDir node_modules/.e2e && npx vite preview --outDir node_modules/.e2e --port 4173 --strictPort',
    url: 'http://localhost:4173',
    env: { VITE_API_BASE_URL: 'http://localhost:4173/api' },
    reuseExistingServer: false,
  },
})
