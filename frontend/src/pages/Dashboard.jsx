import React, { useState, useEffect, useCallback } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  IndianRupee, ShoppingBag, PackageCheck, TrendingUp,
  AlertTriangle, Receipt, Upload
} from 'lucide-react'
import {
  ResponsiveContainer, AreaChart, Area, XAxis, YAxis, CartesianGrid,
  Tooltip, BarChart, Bar, PieChart, Pie, Cell
} from 'recharts'
import api from '../services/api'
import { useBusiness } from '../context/BusinessContext'
import NoBusiness from '../components/NoBusiness'
import PageHeader from '../components/PageHeader'
import KPICard from '../components/KPICard'
import LoadingSpinner from '../components/LoadingSpinner'
import EmptyState from '../components/EmptyState'
import toast from 'react-hot-toast'

const COLORS = ['#4f46e5', '#10b981', '#f59e0b', '#ec4899', '#06b6d4', '#8b5cf6']

export default function Dashboard() {
  const { activeBusiness, currencySymbol } = useBusiness()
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

  if (!activeBusiness) return <NoBusiness />
  if (loading) return <LoadingSpinner label="Computing business analytics..." />

  const summary = data?.summary || {}
  const topProducts = data?.top_products || []
  const leastProducts = data?.least_selling_products || []
  const salesByCategory = data?.sales_by_category || []
  const lowStock = data?.low_stock || []
  const nearingStockout = data?.nearing_stockout || []
  const invOverview = data?.inventory_overview || {}

  const seriesData = granularity === 'weekly'
    ? (data?.weekly_sales || []).map((w) => ({ label: w.week_start, amount: w.amount }))
    : granularity === 'monthly'
      ? (data?.monthly_sales || []).map((m) => ({ label: m.month, amount: m.amount }))
      : (data?.daily_sales || []).map((d) => ({ label: d.date, amount: d.amount }))

  const isEmpty = summary.num_transactions === 0 && summary.total_revenue === 0

  return (
    <div className="space-y-6">
      <PageHeader
        title="Business Intelligence Dashboard"
        subtitle={`Live database metrics for ${activeBusiness.business_name} (${summary.period_label || ''})`}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <select
              className="input-field w-auto py-1.5 text-xs"
              value={periodDays}
              onChange={(e) => {
                setPeriodDays(Number(e.target.value))
                setStartDate('')
                setEndDate('')
              }}
            >
              <option value={7}>Last 7 days</option>
              <option value={30}>Last 30 days</option>
              <option value={90}>Last 90 days</option>
              <option value={365}>Last 365 days</option>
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
              <Upload size={14} /> Scan Receipt
            </button>
          </div>
        }
      />

      {/* KPI Row */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <KPICard
          title="Total Revenue"
          value={`${currencySymbol}${Number(summary.total_revenue || 0).toLocaleString()}`}
          subtitle={`Avg ${currencySymbol}${Number(summary.avg_transaction_value || 0).toLocaleString()} / tx`}
          trend={summary.sales_growth_pct}
          icon={IndianRupee}
          accent="primary"
        />
        <KPICard
          title="Transactions"
          value={Number(summary.num_transactions || 0).toLocaleString()}
          subtitle={`${summary.receipts_count || 0} confirmed receipts`}
          icon={Receipt}
          accent="emerald"
        />
        <KPICard
          title="Products Sold"
          value={Number(summary.total_products_sold || 0).toLocaleString()}
          subtitle={`${invOverview.total_skus || 0} active SKUs in stock`}
          icon={ShoppingBag}
          accent="amber"
        />
        <KPICard
          title="Est. Net Profit"
          value={`${currencySymbol}${Number(summary.estimated_profit || 0).toLocaleString()}`}
          subtitle={`Expenses: ${currencySymbol}${Number(summary.total_expenses || 0).toLocaleString()}`}
          icon={TrendingUp}
          accent={(summary.estimated_profit || 0) >= 0 ? 'emerald' : 'rose'}
        />
      </div>

      {isEmpty ? (
        <EmptyState
          icon={Receipt}
          title="No Sales Data Yet"
          description="Upload and confirm a receipt or import a CSV file to populate real-time revenue charts, product rankings, and inventory alerts."
          action={
            <div className="flex justify-center gap-3">
              <button onClick={() => navigate('/app/receipts')} className="btn-primary">Scan First Receipt</button>
              <button onClick={() => navigate('/app/setup')} className="btn-secondary">Load Demo Dataset</button>
            </div>
          }
        />
      ) : (
        <>
          {/* Sales Trend + Category Revenue */}
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
            <div className="card lg:col-span-2">
              <div className="flex items-center justify-between mb-4">
                <div>
                  <h2 className="text-sm font-bold text-slate-900">Sales Trend</h2>
                  <p className="text-xs text-slate-500">Switch between daily, weekly, and monthly revenue</p>
                </div>
                <div className="inline-flex rounded-xl bg-slate-100 p-1 text-xs">
                  {['daily', 'weekly', 'monthly'].map((g) => (
                    <button
                      key={g}
                      onClick={() => setGranularity(g)}
                      className={`px-2.5 py-1 rounded-lg capitalize font-semibold ${
                        granularity === g ? 'bg-white text-primary-700 shadow-xs' : 'text-slate-600'
                      }`}
                    >
                      {g}
                    </button>
                  ))}
                </div>
              </div>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={seriesData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="label" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip formatter={(val) => `${currencySymbol}${Number(val).toLocaleString()}`} />
                    <Area type="monotone" dataKey="amount" stroke="#4f46e5" fill="#eef2ff" strokeWidth={2} />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="card">
              <h2 className="text-sm font-bold text-slate-900 mb-1">Revenue by Category</h2>
              <p className="text-xs text-slate-500 mb-3">Sales share across categories</p>
              {salesByCategory.length === 0 ? (
                <p className="text-xs text-slate-400 py-16 text-center">No categorized sales yet.</p>
              ) : (
                <div className="h-64">
                  <ResponsiveContainer width="100%" height="100%">
                    <PieChart>
                      <Pie
                        data={salesByCategory}
                        dataKey="total"
                        nameKey="category"
                        cx="50%"
                        cy="50%"
                        outerRadius={75}
                        label={({ category }) => category}
                      >
                        {salesByCategory.map((_, i) => (
                          <Cell key={i} fill={COLORS[i % COLORS.length]} />
                        ))}
                      </Pie>
                      <Tooltip formatter={(val) => `${currencySymbol}${Number(val).toLocaleString()}`} />
                    </PieChart>
                  </ResponsiveContainer>
                </div>
              )}
            </div>
          </div>

          {/* Top Products vs Least-Selling & Inventory Alerts */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
            <div className="card">
              <h2 className="text-sm font-bold text-slate-900 mb-1">Most-Selling Products (Revenue)</h2>
              <p className="text-xs text-slate-500 mb-4">Top performers in the selected window</p>
              <div className="h-60">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={topProducts.slice(0, 6)} layout="vertical">
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis type="number" tick={{ fontSize: 11 }} />
                    <YAxis type="category" dataKey="product_name" width={110} tick={{ fontSize: 11 }} />
                    <Tooltip formatter={(val) => `${currencySymbol}${Number(val).toLocaleString()}`} />
                    <Bar dataKey="total_revenue" fill="#4f46e5" radius={[0, 6, 6, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="card">
              <h2 className="text-sm font-bold text-slate-900 mb-1">Least-Selling Products</h2>
              <p className="text-xs text-slate-500 mb-3">Lowest volume or zero-sale catalog items</p>
              <div className="overflow-x-auto">
                <table className="w-full text-xs">
                  <thead className="text-slate-500 border-b border-slate-200">
                    <tr>
                      <th className="text-left py-2">Product</th>
                      <th className="text-right py-2">Units Sold</th>
                      <th className="text-right py-2">Revenue</th>
                      <th className="text-right py-2">Stock</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {leastProducts.slice(0, 6).map((p) => (
                      <tr key={p.product_name}>
                        <td className="py-2 font-medium text-slate-800">{p.product_name}</td>
                        <td className="py-2 text-right">{p.total_quantity}</td>
                        <td className="py-2 text-right">{currencySymbol}{Number(p.total_revenue).toLocaleString()}</td>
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
              Low-Stock Alerts ({lowStock.length})
            </h2>
            <button onClick={() => navigate('/app/products')} className="text-xs font-semibold text-primary-600 hover:underline">
              Manage Inventory
            </button>
          </div>
          {lowStock.length === 0 ? (
            <p className="text-xs text-slate-500 py-4">All products are above their minimum reorder thresholds.</p>
          ) : (
            <div className="space-y-2">
              {lowStock.slice(0, 6).map((item) => (
                <div key={item.id} className="flex items-center justify-between p-2.5 rounded-xl bg-amber-50/70 border border-amber-200/70 text-xs">
                  <div>
                    <p className="font-bold text-slate-900">{item.name}</p>
                    <p className="text-slate-500">Min threshold: {item.reorder_level} {item.unit}</p>
                  </div>
                  <span className="px-2 py-1 rounded-lg bg-amber-100 text-amber-800 font-bold">
                    {item.current_stock} {item.unit} left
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
              Products Nearing Stock-Out ({nearingStockout.length})
            </h2>
          </div>
          {nearingStockout.length === 0 ? (
            <p className="text-xs text-slate-500 py-4">No imminent stock-out risks based on 30-day sales velocity.</p>
          ) : (
            <div className="space-y-2">
              {nearingStockout.slice(0, 6).map((item) => (
                <div key={item.id} className="flex items-center justify-between p-2.5 rounded-xl bg-rose-50/60 border border-rose-200/70 text-xs">
                  <div>
                    <p className="font-bold text-slate-900">{item.name}</p>
                    <p className="text-slate-500">
                      Burn rate: {item.daily_sales_rate}/day · Stock: {item.current_stock} {item.unit}
                    </p>
                  </div>
                  <span className="px-2 py-1 rounded-lg bg-rose-100 text-rose-800 font-bold">
                    {item.days_until_stockout !== null ? `~${item.days_until_stockout} days` : item.status}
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
