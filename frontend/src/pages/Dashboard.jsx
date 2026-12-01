import React, { useState, useEffect, useCallback } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  IndianRupee, DollarSign, Euro, PoundSterling, ShoppingBag, PackageCheck, TrendingUp,
  AlertTriangle, Receipt, Upload, Trash2
} from 'lucide-react'
import {
  ResponsiveContainer, AreaChart, Area, XAxis, YAxis, CartesianGrid,
  Tooltip, BarChart, Bar, PieChart, Pie, Cell
} from 'recharts'
import api from '../services/api'
import { useBusiness } from '../context/BusinessContext'
import { useLanguage } from '../context/LanguageContext'
import NoBusiness from '../components/NoBusiness'
import PageHeader from '../components/PageHeader'
import LanguageSelector from '../components/LanguageSelector'
import KPICard from '../components/KPICard'
import LoadingSpinner from '../components/LoadingSpinner'
import EmptyState from '../components/EmptyState'
import toast from 'react-hot-toast'

const COLORS = ['#4f46e5', '#10b981', '#f59e0b', '#ec4899', '#06b6d4', '#8b5cf6']

const CURRENCY_ICONS = {
  INR: IndianRupee,
  USD: DollarSign,
  EUR: Euro,
  GBP: PoundSterling,
}

function formatShortDate(raw) {
  if (!raw || typeof raw !== 'string') return raw || ''
  if (/^\d{4}-\d{2}-\d{2}$/.test(raw)) {
    const dt = new Date(`${raw}T00:00:00`)
    if (!Number.isNaN(dt.getTime())) {
      return dt.toLocaleDateString(undefined, { month: 'short', day: 'numeric' })
    }
  }
  return raw
}

function formatCompactMoney(val, symbol) {
  const num = Number(val || 0)
  if (Math.abs(num) >= 1_000_000) return `${symbol}${(num / 1_000_000).toFixed(1)}M`
  if (Math.abs(num) >= 1_000) return `${symbol}${(num / 1_000).toFixed(num % 1000 === 0 ? 0 : 1)}k`
  return `${symbol}${Math.round(num)}`
}

export default function Dashboard() {
  const { activeBusiness, currencySymbol } = useBusiness()
  const { language, setLanguage, t } = useLanguage()
  const dp = t.pages.dashboard
  const navigate = useNavigate()
  const [periodDays, setPeriodDays] = useState(30)
  const [startDate, setStartDate] = useState('')
  const [endDate, setEndDate] = useState('')
  const [granularity, setGranularity] = useState('daily') // daily | weekly | monthly
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)

  const bizId = activeBusiness?.id

  const fetchDashboard = useCallback(async () => {
    if (!bizId) return
    setLoading(true)
    try {
      const params = { period_days: periodDays }
      if (startDate) params.start_date = startDate
      if (endDate) params.end_date = endDate
      const res = await api.get(`/businesses/${bizId}/analytics/dashboard`, { params })
      setData(res.data)
    } catch {
      toast.error('Failed to load dashboard analytics')
    } finally {
      setLoading(false)
    }
  }, [bizId, periodDays, startDate, endDate])

  useEffect(() => {
    fetchDashboard()
  }, [fetchDashboard])

  useEffect(() => {
    const onDataChanged = () => { fetchDashboard() }
    window.addEventListener('bizsage:data-changed', onDataChanged)
    return () => window.removeEventListener('bizsage:data-changed', onDataChanged)
  }, [fetchDashboard])

  const clearDeletions = async () => {
    if (!bizId) return
    try {
      await api.delete(`/businesses/${bizId}/analytics/deletions`)
      setData((prev) => (prev ? { ...prev, recent_deletions: [] } : prev))
      toast.success('Deletion activity cleared')
    } catch {
      toast.error('Failed to clear deletion activity')
    }
  }

  if (!activeBusiness) return <NoBusiness />
  if (loading) return <LoadingSpinner label="Computing business analytics..." />

  const summary = data?.summary || {}
  const topProducts = data?.top_products || []
  const leastProducts = data?.least_selling_products || []
  const salesByCategory = data?.sales_by_category || []
  const lowStock = data?.low_stock || []
  const nearingStockout = data?.nearing_stockout || []
  const invOverview = data?.inventory_overview || {}
  const recentDeletions = data?.recent_deletions || []

  const CurrencyIcon = CURRENCY_ICONS[activeBusiness?.currency] || IndianRupee
  const fmtMoney = (n) => `${currencySymbol}${Number(n || 0).toLocaleString(undefined, { maximumFractionDigits: 2 })}`

  const seriesData = granularity === 'weekly'
    ? (data?.weekly_sales || []).map((w) => ({ label: formatShortDate(w.week_start), amount: w.amount }))
    : granularity === 'monthly'
      ? (data?.monthly_sales || []).map((m) => ({ label: m.month, amount: m.amount }))
      : (data?.daily_sales || []).map((d) => ({ label: formatShortDate(d.date), amount: d.amount }))

  const categoryTotalSum = salesByCategory.reduce((acc, c) => acc + Number(c.total || 0), 0)
  const isEmpty = summary.num_transactions === 0 && summary.total_revenue === 0

  return (
    <div className="space-y-6">
      <PageHeader
        title={dp.title}
        subtitle={`${dp.subtitlePrefix} ${activeBusiness.business_name} (${summary.period_label || ''})`}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <LanguageSelector value={language} onChange={setLanguage} />
            <select
              className="input-field w-auto py-1.5 text-xs"
              value={periodDays}
              onChange={(e) => {
                setPeriodDays(Number(e.target.value))
                setStartDate('')
                setEndDate('')
              }}
            >
              <option value={7}>{dp.last7}</option>
              <option value={30}>{dp.last30}</option>
              <option value={90}>{dp.last90}</option>
              <option value={365}>{dp.last365}</option>
            </select>
            <input
              type="date"
              className="input-field w-auto py-1.5 text-xs"
              value={startDate}
              onChange={(e) => setStartDate(e.target.value)}
              title="Start Date"
            />
            <input
              type="date"
              className="input-field w-auto py-1.5 text-xs"
              value={endDate}
              onChange={(e) => setEndDate(e.target.value)}
              title="End Date"
            />
            <button onClick={() => navigate('/app/receipts')} className="btn-primary text-xs py-2 px-3">
              <Upload size={14} /> {dp.scanReceipt}
            </button>
          </div>
        }
      />

      {/* Recent Deletions & Synced Removals */}
      {recentDeletions.length > 0 && (
        <div className="card border border-rose-200 bg-rose-50/40">
          <div className="flex items-center justify-between gap-2 mb-3">
            <h2 className="text-sm font-bold text-slate-900 flex items-center gap-2">
              <Trash2 size={16} className="text-rose-600" />
              {dp.recentDeletions} ({recentDeletions.length})
            </h2>
            <button
              type="button"
              onClick={clearDeletions}
              className="text-xs font-semibold text-rose-700 hover:underline"
            >
              {dp.clear}
            </button>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
            {recentDeletions.slice(0, 6).map((del) => (
              <div
                key={del.id}
                className="flex items-center justify-between gap-3 p-2.5 rounded-xl bg-white border border-rose-200/80 text-xs"
              >
                <div className="min-w-0">
                  <div className="flex items-center gap-2 flex-wrap">
                    <span className="px-2 py-0.5 rounded-full bg-rose-100 text-rose-700 font-bold text-[11px]">
                      {del.source_label}
                    </span>
                    <p className="font-bold text-slate-900 truncate">{del.title}</p>
                  </div>
                  <p className="text-slate-500 mt-0.5">
                    {del.details || `${del.removed_transactions_count || 0} ${dp.txRemoved}`}
                  </p>
                </div>
                <div className="text-right shrink-0">
                  <p className="font-bold text-rose-700">-{fmtMoney(del.amount)}</p>
                  <p className="text-[11px] text-slate-400">
                    {del.removed_transactions_count || 0} {dp.txRemoved}
                  </p>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* KPI Row */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <KPICard
          title={dp.totalRevenue}
          value={fmtMoney(summary.total_revenue)}
          subtitle={`${dp.avgPerTx} ${fmtMoney(summary.avg_transaction_value)} ${dp.perTx}`}
          trend={summary.sales_growth_pct}
          icon={CurrencyIcon}
          accent="primary"
        />
        <KPICard
          title={dp.transactions}
          value={Number(summary.num_transactions || 0).toLocaleString()}
          subtitle={`${summary.receipts_count || 0} ${dp.confirmedReceipts}`}
          icon={Receipt}
          accent="emerald"
        />
        <KPICard
          title={dp.productsSold}
          value={Number(summary.total_products_sold || 0).toLocaleString(undefined, { maximumFractionDigits: 1 })}
          subtitle={`${invOverview.total_skus || 0} ${dp.activeSkus}`}
          icon={ShoppingBag}
          accent="amber"
        />
        <KPICard
          title={dp.estNetProfit}
          value={fmtMoney(summary.estimated_profit)}
          subtitle={`${dp.expensesLabel}: ${fmtMoney(summary.total_expenses)}`}
          icon={TrendingUp}
          accent={(summary.estimated_profit || 0) >= 0 ? 'emerald' : 'rose'}
        />
      </div>

      {isEmpty ? (
        <EmptyState
          icon={Receipt}
          title={dp.noDataTitle}
          description={dp.noDataDesc}
          action={
            <div className="flex justify-center gap-3">
              <button onClick={() => navigate('/app/receipts')} className="btn-primary">{dp.scanFirstReceipt}</button>
              <button onClick={() => navigate('/app/setup')} className="btn-secondary">{dp.loadDemoDataset}</button>
            </div>
          }
        />
      ) : (
        <>
          {/* Sales Trend + Category Revenue */}
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
            <div className="card lg:col-span-2">
              <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
                <div>
                  <h2 className="text-sm font-bold text-slate-900">{dp.salesTrend}</h2>
                  <p className="text-xs text-slate-500">{dp.salesTrendDesc}</p>
                </div>
                <div className="inline-flex rounded-xl bg-slate-100 p-1 text-xs">
                  {['daily', 'weekly', 'monthly'].map((g) => (
                    <button
                      key={g}
                      onClick={() => setGranularity(g)}
                      className={`px-2.5 py-1 rounded-lg font-semibold ${
                        granularity === g ? 'bg-white text-primary-700 shadow-xs' : 'text-slate-600'
                      }`}
                    >
                      {dp[g] || g}
                    </button>
                  ))}
                </div>
              </div>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={seriesData} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
                    <defs>
                      <linearGradient id="salesAreaGrad" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%" stopColor="#4f46e5" stopOpacity={0.28} />
                        <stop offset="95%" stopColor="#4f46e5" stopOpacity={0.02} />
                      </linearGradient>
                    </defs>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                    <XAxis dataKey="label" tick={{ fontSize: 11, fill: '#64748b' }} tickLine={false} axisLine={false} />
                    <YAxis
                      tick={{ fontSize: 11, fill: '#64748b' }}
                      tickLine={false}
                      axisLine={false}
                      width={56}
                      tickFormatter={(v) => formatCompactMoney(v, currencySymbol)}
                    />
                    <Tooltip
                      formatter={(val) => [fmtMoney(val), dp.revenueLabel]}
                      contentStyle={{ borderRadius: '12px', borderColor: '#e2e8f0', fontSize: '12px' }}
                    />
                    <Area
                      type="monotone"
                      dataKey="amount"
                      stroke="#4f46e5"
                      fill="url(#salesAreaGrad)"
                      strokeWidth={2.5}
                      activeDot={{ r: 5, fill: '#4f46e5' }}
                    />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="card flex flex-col">
              <h2 className="text-sm font-bold text-slate-900 mb-1">{dp.revenueByCategory}</h2>
              <p className="text-xs text-slate-500 mb-2">{dp.salesShare}</p>
              {salesByCategory.length === 0 ? (
                <p className="text-xs text-slate-400 py-16 text-center">{dp.noCategorizedSales}</p>
              ) : (
                <div className="flex-1 flex flex-col justify-between gap-2">
                  <div className="h-44">
                    <ResponsiveContainer width="100%" height="100%">
                      <PieChart>
                        <Pie
                          data={salesByCategory}
                          dataKey="total"
                          nameKey="category"
                          cx="50%"
                          cy="50%"
                          innerRadius={44}
                          outerRadius={72}
                          paddingAngle={2}
                        >
                          {salesByCategory.map((_, i) => (
                            <Cell key={i} fill={COLORS[i % COLORS.length]} />
                          ))}
                        </Pie>
                        <Tooltip formatter={(val) => fmtMoney(val)} />
                      </PieChart>
                    </ResponsiveContainer>
                  </div>
                  <div className="space-y-1.5 text-xs pt-1 border-t border-slate-100">
                    {salesByCategory.slice(0, 5).map((cat, i) => {
                      const pct = categoryTotalSum > 0 ? Math.round((Number(cat.total) / categoryTotalSum) * 100) : 0
                      return (
                        <div key={cat.category} className="flex items-center justify-between gap-2">
                          <span className="inline-flex items-center gap-2 text-slate-700 truncate">
                            <span
                              className="w-2.5 h-2.5 rounded-full shrink-0"
                              style={{ backgroundColor: COLORS[i % COLORS.length] }}
                            />
                            <span className="truncate font-medium">{cat.category}</span>
                          </span>
                          <span className="text-slate-600 font-semibold shrink-0">
                            {pct}% · {formatCompactMoney(cat.total, currencySymbol)}
                          </span>
                        </div>
                      )
                    })}
                  </div>
                </div>
              )}
            </div>
          </div>

          {/* Top Products vs Least-Selling & Inventory Alerts */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
            <div className="card">
              <h2 className="text-sm font-bold text-slate-900 mb-1">{dp.mostSelling}</h2>
              <p className="text-xs text-slate-500 mb-4">{dp.topPerformers}</p>
              <div className="h-60">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={topProducts.slice(0, 6)} layout="vertical" margin={{ top: 0, right: 16, left: 0, bottom: 0 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" horizontal={false} />
                    <XAxis
                      type="number"
                      tick={{ fontSize: 11, fill: '#64748b' }}
                      tickLine={false}
                      axisLine={false}
                      tickFormatter={(v) => formatCompactMoney(v, currencySymbol)}
                    />
                    <YAxis type="category" dataKey="product_name" width={120} tick={{ fontSize: 11, fill: '#334155' }} tickLine={false} axisLine={false} />
                    <Tooltip formatter={(val) => [fmtMoney(val), 'Revenue']} />
                    <Bar dataKey="total_revenue" fill="#4f46e5" radius={[0, 6, 6, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="card">
              <h2 className="text-sm font-bold text-slate-900 mb-1">{dp.leastSelling}</h2>
              <p className="text-xs text-slate-500 mb-3">{dp.leastSellingDesc}</p>
              <div className="overflow-x-auto">
                <table className="w-full text-xs">
                  <thead className="text-slate-500 border-b border-slate-200">
                    <tr>
                      <th className="text-left py-2">{dp.product}</th>
                      <th className="text-right py-2">{dp.unitsSold}</th>
                      <th className="text-right py-2">{dp.revenueLabel}</th>
                      <th className="text-right py-2">{dp.stock}</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {leastProducts.slice(0, 6).map((p) => (
                      <tr key={p.product_name}>
                        <td className="py-2 font-medium text-slate-800">{p.product_name}</td>
                        <td className="py-2 text-right">{Number(p.total_quantity || 0).toLocaleString(undefined, { maximumFractionDigits: 1 })}</td>
                        <td className="py-2 text-right">{fmtMoney(p.total_revenue)}</td>
                        <td className="py-2 text-right text-slate-500">{p.current_stock ?? '—'}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        </>
      )}

      {/* Low Stock & Nearing Stock-Out */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <div className="card">
          <div className="flex items-center justify-between mb-3">
            <h2 className="text-sm font-bold text-slate-900 flex items-center gap-2">
              <AlertTriangle size={16} className="text-amber-500" />
              {dp.lowStockAlerts} ({lowStock.length})
            </h2>
            <button onClick={() => navigate('/app/products')} className="text-xs font-semibold text-primary-600 hover:underline">
              {dp.manageInventory}
            </button>
          </div>
          {lowStock.length === 0 ? (
            <p className="text-xs text-slate-500 py-4">{dp.allAboveThreshold}</p>
          ) : (
            <div className="space-y-2">
              {lowStock.slice(0, 6).map((item) => (
                <div key={item.id} className="flex items-center justify-between p-2.5 rounded-xl bg-amber-50/70 border border-amber-200/70 text-xs">
                  <div>
                    <p className="font-bold text-slate-900">{item.name}</p>
                    <p className="text-slate-500">{dp.minThreshold}: {item.reorder_level} {item.unit}</p>
                  </div>
                  <span className="px-2 py-1 rounded-lg bg-amber-100 text-amber-800 font-bold">
                    {item.current_stock} {item.unit} {dp.left}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="card">
          <div className="flex items-center justify-between mb-3">
            <h2 className="text-sm font-bold text-slate-900 flex items-center gap-2">
              <PackageCheck size={16} className="text-rose-500" />
              {dp.nearingStockout} ({nearingStockout.length})
            </h2>
          </div>
          {nearingStockout.length === 0 ? (
            <p className="text-xs text-slate-500 py-4">{dp.noStockoutRisk}</p>
          ) : (
            <div className="space-y-2">
              {nearingStockout.slice(0, 6).map((item) => (
                <div key={item.id} className="flex items-center justify-between p-2.5 rounded-xl bg-rose-50/60 border border-rose-200/70 text-xs">
                  <div>
                    <p className="font-bold text-slate-900">{item.name}</p>
                    <p className="text-slate-500">
                      {dp.burnRate}: {item.daily_sales_rate}{dp.perDay} · {dp.stock}: {item.current_stock} {item.unit}
                    </p>
                  </div>
                  <span className="px-2 py-1 rounded-lg bg-rose-100 text-rose-800 font-bold">
                    {item.days_until_stockout !== null ? `~${item.days_until_stockout} ${dp.days}` : item.status}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
