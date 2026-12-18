// Takes the screenshots in docs/screenshots from the running demo panel.
//   node shots.mjs BASE_URL OUT_DIR           (BASE_URL like http://127.0.0.1:5199/admin)
// env: PANEL_USER / PANEL_PASS (login), CHROMIUM_PATH (optional browser binary), SHOTS_ONLY=a,b (subset)
import { chromium } from 'playwright-core'
import fs from 'node:fs'

const [base, outDir] = process.argv.slice(2)
if (!base || !outDir) { console.error('usage: node shots.mjs BASE_URL OUT_DIR'); process.exit(2) }
fs.mkdirSync(outDir, { recursive: true })
const user = process.env.PANEL_USER || 'admin'
const pass = process.env.PANEL_PASS || 'demo-admin-Passw0rd'
const only = (process.env.SHOTS_ONLY || '').split(',').filter(Boolean)
const want = name => only.length === 0 || only.includes(name)

// [file name, page id, extra settle time in ms, full page?]
const PAGES = [
  ['dashboard', 'dashboard', 1500, false],
  ['users', 'users', 800, false],
  ['domains', 'domains', 500, false],
  ['aliases', 'aliases', 500, false],
  ['security', 'security', 2500, true],
  ['webmail-logins', 'webmail-logins', 2500, false],
  ['ip-lists', 'ip-lists', 1500, false],
  ['admin-logins', 'admin-logins', 1500, false],
  ['system-updates', 'system-updates', 2500, false],
  ['logs', 'logs', 800, false],
  ['services', 'services', 1200, false],
  ['monitor', 'monitor', 16000, false],
  ['stats', 'stats', 1000, false],
  ['settings', 'settings', 500, false],
  ['admins', 'admins', 800, false],
]

const launch = { args: ['--no-sandbox'] }
if (process.env.CHROMIUM_PATH) launch.executablePath = process.env.CHROMIUM_PATH
const browser = await chromium.launch(launch)

async function session({ theme = 'light', lang = 'en' } = {}) {
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1, colorScheme: theme })
  await ctx.addInitScript(([t, l]) => { try { localStorage.setItem('theme', t); localStorage.setItem('lang', l) } catch { /* ignore */ } }, [theme, lang])
  const page = await ctx.newPage()
  page.on('pageerror', e => console.error('  page error:', e.message))
  return { ctx, page }
}

async function login(page) {
  await page.goto(`${base}/`, { waitUntil: 'networkidle' })
  await page.fill('input[type="text"]', user)
  await page.fill('input[type="password"]', pass)
  await page.press('input[type="password"]', 'Enter')
  await page.waitForSelector('.app-shell', { timeout: 20000 })
}

async function shot(page, name, extra, fullPage) {
  await page.waitForLoadState('networkidle').catch(() => {})
  await page.waitForTimeout(extra)
  await page.screenshot({ path: `${outDir}/${name}.png`, fullPage })
  console.log('  ', name)
}

// -- login page (signed out), light
{
  const { ctx, page } = await session()
  await page.goto(`${base}/`, { waitUntil: 'networkidle' })
  if (want('login')) await shot(page, 'login', 600, false)
  await login(page)
  for (const [name, id, wait, full] of PAGES) {
    if (!want(name)) continue
    await page.goto(`${base}/${id === 'dashboard' ? '' : id}`, { waitUntil: 'networkidle' })
    await shot(page, name, wait, full)
  }
  for (const [name, tab] of [['system-updates-software', 'Software Updates'], ['system-updates-restart', 'Restart Needed']]) {
    if (!want(name)) continue
    await page.goto(`${base}/system-updates`, { waitUntil: 'networkidle' })
    await page.getByRole('button', { name: tab, exact: true }).click()
    await shot(page, name, 1500, true)
  }
  if (want('notifications')) {
    await page.goto(`${base}/`, { waitUntil: 'networkidle' })
    await page.click('.notif-bell-btn')
    await shot(page, 'notifications', 600, false)
  }
  await ctx.close()
}

// -- dark theme
if (want('dashboard-dark') || want('ip-lists-dark')) {
  const { ctx, page } = await session({ theme: 'dark' })
  await login(page)
  for (const [name, id, wait] of [['dashboard-dark', '', 1500], ['ip-lists-dark', 'ip-lists', 1500]]) {
    if (!want(name)) continue
    await page.goto(`${base}/${id}`, { waitUntil: 'networkidle' })
    await shot(page, name, wait, false)
  }
  await ctx.close()
}

// -- Traditional Chinese UI (needs a CJK font on the machine taking the screenshot)
if (want('dashboard-zh-TW') && process.env.SHOTS_ZH === '1') {
  const { ctx, page } = await session({ lang: 'zh-TW' })
  await login(page)
  await page.goto(`${base}/`, { waitUntil: 'networkidle' })
  await shot(page, 'dashboard-zh-TW', 1500, false)
  await ctx.close()
}

await browser.close()
