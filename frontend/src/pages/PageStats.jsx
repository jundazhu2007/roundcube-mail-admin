import { useEffect, useState } from 'react'
import { BarChart3, Send, ShieldOff, Bug, MailWarning } from 'lucide-react'
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell, CartesianGrid } from 'recharts'
import api from '../api/client'
import { PageHeader, Card, FormattedNumber } from '../components/ui'
import { useLanguage } from '../i18n/LanguageContext'

const items = [
  { key: 'sent', icon: Send, tone: 'success', color: 'var(--success)' },
  { key: 'blocked', icon: ShieldOff, tone: 'danger', color: 'var(--danger)' },
  { key: 'virus', icon: Bug, tone: 'danger', color: '#e0525c' },
  { key: 'spam', icon: MailWarning, tone: 'warning', color: 'var(--warning)' },
]

const toneVars = {
  success: { bg: 'var(--success-bg)', color: 'var(--success)' },
  danger: { bg: 'var(--danger-bg)', color: 'var(--danger)' },
  warning: { bg: 'var(--warning-bg)', color: 'var(--warning)' },
}

export default function PageStats() {
  const { t } = useLanguage()
  const [stats, setStats] = useState({})
  useEffect(() => { api.get('/stats/').then(r => setStats(r.data)).catch(() => {}) }, [])

  const chartData = items.map(it => ({ name: t(`statsPage.${it.key}`), value: stats[it.key] || 0, color: it.color }))

  return (
    <div className="page">
      <PageHeader icon={BarChart3} title={t('nav.stats')} subtitle={t('statsPage.subtitle')} />
      <div className="grid grid-4" style={{ marginBottom: '18px' }}>
        {items.map(it => {
          const Icon = it.icon
          const tone = toneVars[it.tone]
          return (
            <div key={it.key} className="stat-card">
              <div className="stat-icon" style={{ background: tone.bg, color: tone.color }}>
                <Icon size={17} />
              </div>
              <div className="stat-label">{t(`statsPage.${it.key}`)}</div>
              <div className="stat-value" style={{ color: tone.color }}>
                {stats[it.key] != null ? <FormattedNumber value={stats[it.key]} /> : '···'}
              </div>
            </div>
          )
        })}
      </div>

      <Card>
        <div className="card-title"><BarChart3 size={15} /> {t('statsPage.distribution')}</div>
        <div style={{ width: '100%', height: 240 }}>
          <ResponsiveContainer>
            <BarChart data={chartData} margin={{ top: 8, right: 8, left: -20, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" vertical={false} />
              <XAxis dataKey="name" tick={{ fill: 'var(--text-muted)', fontSize: 12 }} axisLine={{ stroke: 'var(--border)' }} tickLine={false} />
              <YAxis tick={{ fill: 'var(--text-muted)', fontSize: 12 }} axisLine={false} tickLine={false} />
              <Tooltip
                cursor={{ fill: 'var(--hover)' }}
                contentStyle={{ background: 'var(--card-bg)', border: '1px solid var(--border)', borderRadius: 10, fontSize: 12 }}
                labelStyle={{ color: 'var(--text-primary)' }}
              />
              <Bar isAnimationActive={false} dataKey="value" radius={[8, 8, 0, 0]} maxBarSize={56}>
                {chartData.map((d, i) => <Cell key={i} fill={d.color} />)}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      </Card>
    </div>
  )
}
