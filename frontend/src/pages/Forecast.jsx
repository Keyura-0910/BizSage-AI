import React, { useState, useEffect } from 'react'
import { ResponsiveContainer, LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend } from 'recharts'
import api from '../services/api'
import { useBusiness } from '../context/BusinessContext'
import { useLanguage } from '../context/LanguageContext'
import NoBusiness from '../components/NoBusiness'
import PageHeader from '../components/PageHeader'
import LanguageSelector from '../components/LanguageSelector'
import LoadingSpinner from '../components/LoadingSpinner'
import toast from 'react-hot-toast'

export default function Forecast() {
  const { activeBusiness, currencySymbol } = useBusiness()
  const { language, setLanguage, t } = useLanguage()
  const fp = t.pages.forecast
  const [result, setResult] = useState(null)
  const [loading, setLoading] = useState(true)

  const bizId = activeBusiness?.id
  useEffect(() => {
    if (!bizId) return
    setLoading(true)
    api.get(`/businesses/${bizId}/forecast`)
      .then((r) => setResult(r.data))
      .catch(() => toast.error('Failed to load forecast'))
      .finally(() => setLoading(false))
  }, [bizId])

  if (!activeBusiness) return <NoBusiness />
  if (loading) return <LoadingSpinner label="Running sales forecast model..." />

  const chartData = [
    ...(result?.historical || []).slice(-30).map((h) => ({ date: h.date, actual: h.amount })),
    ...(result?.forecast || []).map((f) => ({ date: f.date, predicted: f.predicted_amount })),
  ]

  return (
    <div className="space-y-6">
      <PageHeader
        title={fp.title}
        subtitle={fp.subtitle}
        actions={<LanguageSelector value={language} onChange={setLanguage} />}
      />

      {!result?.has_forecast ? (
        <div className="card text-sm text-slate-600">{result?.message}</div>
      ) : (
        <>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
            <div className="card">
              <p className="text-xs text-slate-500">Model MAE</p>
              <p className="text-lg font-bold text-slate-900">{result.mae ?? '—'}</p>
            </div>
            <div className="card">
              <p className="text-xs text-slate-500">Model RMSE</p>
              <p className="text-lg font-bold text-slate-900">{result.rmse ?? '—'}</p>
            </div>
          </div>

          <div className="card h-80">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip formatter={(val) => `${currencySymbol}${Number(val).toLocaleString()}`} />
                <Legend />
                <Line type="monotone" dataKey="actual" stroke="#4f46e5" name="Historical Sales" strokeWidth={2} />
                <Line type="monotone" dataKey="predicted" stroke="#10b981" strokeDasharray="5 5" name="7-Day Forecast" strokeWidth={2} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </>
      )}
    </div>
  )
}
