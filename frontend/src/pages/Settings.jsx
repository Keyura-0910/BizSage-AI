import React, { useEffect, useState } from 'react'
import api from '../services/api'
import { useAuth } from '../context/AuthContext'
import { useBusiness } from '../context/BusinessContext'
import PageHeader from '../components/PageHeader'

export default function Settings() {
  const { user } = useAuth()
  const { activeBusiness } = useBusiness()
  const [health, setHealth] = useState(null)

  useEffect(() => {
    api.get('/health').then((r) => setHealth(r.data)).catch(() => {})
  }, [])

  return (
    <div className="space-y-6 max-w-3xl">
      <PageHeader title="System & Account Settings" subtitle="Environment diagnostics and active workspace configuration." />

      <div className="card space-y-2 text-sm">
        <h2 className="font-bold text-slate-900">Account</h2>
        <p><span className="text-slate-500">Owner:</span> {user?.name}</p>
        <p><span className="text-slate-500">Email:</span> {user?.email}</p>
        {activeBusiness && (
          <p><span className="text-slate-500">Active Business:</span> {activeBusiness.business_name} ({activeBusiness.currency})</p>
        )}
      </div>

      {health && (
        <div className="card space-y-2 text-sm">
          <h2 className="font-bold text-slate-900">Backend & OCR Engine Diagnostics</h2>
          <p><span className="text-slate-500">API Status:</span> <strong className="text-emerald-600">{health.status}</strong></p>
          <p><span className="text-slate-500">Database:</span> {health.database}</p>
          <p><span className="text-slate-500">Gemini Vision:</span> {health.ocr?.gemini_vision?.configured ? `Configured (${health.ocr.gemini_vision.model})` : 'Not configured (using local fallback)'}</p>
          <p><span className="text-slate-500">Tesseract OCR:</span> {health.ocr?.tesseract?.available ? `Ready (${health.ocr.tesseract.version})` : health.ocr?.tesseract?.error}</p>
          <p><span className="text-slate-500">PDF Support (PyMuPDF):</span> {health.ocr?.pdf_support ? 'Enabled' : 'Disabled'}</p>
        </div>
      )}
    </div>
  )
}
