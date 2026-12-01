import React, { useState, useEffect } from 'react'
import { Printer } from 'lucide-react'
import api from '../services/api'
import { useBusiness } from '../context/BusinessContext'
import NoBusiness from '../components/NoBusiness'
import PageHeader from '../components/PageHeader'
import LoadingSpinner from '../components/LoadingSpinner'
import LanguageSelector from '../components/LanguageSelector'
import toast from 'react-hot-toast'

export default function Reports() {
  const { activeBusiness, currencySymbol } = useBusiness()
  const [report, setReport] = useState(null)
  const [language, setLanguage] = useState('English')
  const [loading, setLoading] = useState(true)

  const bizId = activeBusiness?.id
  useEffect(() => {
    if (!bizId) return
    setLoading(true)
    api.get(`/businesses/${bizId}/reports/full`, { params: { language } })
      .then((r) => setReport(r.data))
      .catch(() => toast.error('Failed to load report'))
      .finally(() => setLoading(false))
  }, [bizId, language])

  if (!activeBusiness) return <NoBusiness />
  if (loading) return <LoadingSpinner label="Compiling executive report..." />

  return (
    <div className="space-y-6">
      <PageHeader
        title="Consolidated Business Report"
        subtitle={`${report?.business?.name || ''} · ${report?.period?.start || ''} to ${report?.period?.end || ''}`}
        actions={
          <div className="flex items-center gap-2 no-print">
            <LanguageSelector value={language} onChange={setLanguage} />
            <button onClick={() => window.print()} className="btn-primary">
              <Printer size={16} /> Print / Save PDF
            </button>
          </div>
        }
      />

      {report && (
        <div className="space-y-5">
          {/* Metrics */}
          <div className="card grid grid-cols-2 sm:grid-cols-5 gap-4">
            <div><p className="text-xs text-slate-500">Revenue</p><p className="text-lg font-bold">{currencySymbol}{Number(report.summary.total_revenue).toLocaleString()}</p></div>
            <div><p className="text-xs text-slate-500">Purchases (COGS)</p><p className="text-lg font-bold">{currencySymbol}{Number(report.purchase_summary?.total_purchase_expenditure || 0).toLocaleString()}</p></div>
            <div><p className="text-xs text-slate-500">Operating Expenses</p><p className="text-lg font-bold">{currencySymbol}{Number(report.summary.total_expenses).toLocaleString()}</p></div>
            <div><p className="text-xs text-slate-500">Est. Profit</p><p className="text-lg font-bold">{currencySymbol}{Number(report.summary.estimated_profit).toLocaleString()}</p></div>
            <div><p className="text-xs text-slate-500">Transactions</p><p className="text-lg font-bold">{report.summary.num_transactions}</p></div>
          </div>

          {/* AI Summary & Recommendations */}
          <div className="card space-y-3">
            <h2 className="text-sm font-bold text-slate-900">AI Executive Summary ({report.language})</h2>
            <p className="text-sm text-slate-700 whitespace-pre-line">{report.ai_insights?.summary}</p>
            {report.ai_insights?.recommendations?.length > 0 && (
              <ul className="text-xs text-slate-600 space-y-1 pt-2 border-t border-slate-100">
                {report.ai_insights.recommendations.map((rec, i) => <li key={i}>• {rec}</li>)}
              </ul>
            )}
          </div>

          {/* Inventory & Low Stock */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
            <div className="card space-y-2 text-xs">
              <h3 className="text-sm font-bold text-slate-900">Inventory Status</h3>
              <p>Active SKUs: <strong>{report.inventory_overview?.total_skus ?? 0}</strong> · Total Units: <strong>{report.inventory_overview?.total_units ?? 0}</strong></p>
              <p>Low-Stock Items: <strong>{report.low_stock?.length ?? 0}</strong> · Nearing Stock-out: <strong>{report.nearing_stockout?.length ?? 0}</strong></p>
              {report.low_stock?.length > 0 && (
                <ul className="pt-2 space-y-1 text-amber-800">
                  {report.low_stock.slice(0, 5).map((p) => (
                    <li key={p.id}>• {p.name}: {p.current_stock} left (min {p.reorder_level})</li>
                  ))}
                </ul>
              )}
            </div>

            <div className="card space-y-2 text-xs">
              <h3 className="text-sm font-bold text-slate-900">Sales Forecast</h3>
              <p className="text-slate-700">{report.forecast?.message}</p>
              {report.forecast?.has_forecast && (
                <p className="text-slate-500">MAE: {report.forecast.mae} · RMSE: {report.forecast.rmse}</p>
              )}
            </div>
          </div>

          {/* Marketing Campaign & Social Content */}
          {report.campaign_recommendation && (
            <div className="card space-y-2 text-xs">
              <h3 className="text-sm font-bold text-slate-900">Recommended Marketing Campaign</h3>
              <p className="font-semibold text-slate-800">{report.campaign_recommendation.campaign_title}</p>
              <p className="text-slate-600">{report.campaign_recommendation.promotional_strategy}</p>
              <p className="text-slate-500">
                Offer: {report.campaign_recommendation.suggested_discount} · Duration: {report.campaign_recommendation.campaign_duration}
              </p>
              {report.social_content_suggestion && (
                <div className="mt-2 p-3 rounded-xl bg-slate-50 border border-slate-200">
                  <p className="font-bold text-slate-700">Suggested {report.social_content_suggestion.platform} Caption:</p>
                  <p className="text-slate-700 mt-1">{report.social_content_suggestion.short_caption}</p>
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  )
}
