import React, { useState, useRef, useEffect } from 'react'
import { FileSpreadsheet, MessageSquare, CheckCircle2, ArrowRight, Mic, MicOff } from 'lucide-react'
import api from '../services/api'
import { useBusiness } from '../context/BusinessContext'
import { useLanguage } from '../context/LanguageContext'
import NoBusiness from '../components/NoBusiness'
import PageHeader from '../components/PageHeader'
import LanguageSelector from '../components/LanguageSelector'
import toast from 'react-hot-toast'

const SPEECH_LANG_MAP = {
  English: 'en-IN',
  Hindi: 'hi-IN',
  Marathi: 'mr-IN',
}

const STANDARD_FIELDS = [
  'date', 'product', 'category', 'quantity', 'unit_price',
  'total_amount', 'transaction_type', 'expense_category', 'description', '(skip)',
]

export default function DataInput() {
  const { activeBusiness } = useBusiness()
  const { language, setLanguage, t } = useLanguage()
  const p = t.pages.dataInput
  const [tab, setTab] = useState('csv')
  const [session, setSession] = useState(null)
  const [mappings, setMappings] = useState({})
  const [result, setResult] = useState(null)
  const [nlpText, setNlpText] = useState('')
  const [nlpExtracted, setNlpExtracted] = useState(null)
  const [loading, setLoading] = useState(false)
  const [listening, setListening] = useState(false)
  const recognitionRef = useRef(null)

  useEffect(() => {
    return () => {
      try {
        recognitionRef.current?.stop()
      } catch {
        // ignore cleanup errors
      }
    }
  }, [])

  if (!activeBusiness) return <NoBusiness />
  const bizId = activeBusiness.id

  const toggleVoiceInput = () => {
    if (listening) {
      try {
        recognitionRef.current?.stop()
      } catch {
        // ignore
      }
      setListening(false)
      return
    }
    const SpeechRec = typeof window !== 'undefined' && (window.SpeechRecognition || window.webkitSpeechRecognition)
    if (!SpeechRec) {
      toast.error('Voice-to-text is not supported in this browser. Please use Chrome or Edge.')
      return
    }
    try {
      const rec = new SpeechRec()
      rec.lang = SPEECH_LANG_MAP[language] || 'en-IN'
      rec.continuous = true
      rec.interimResults = true
      const baseText = nlpText.trim()
      rec.onresult = (event) => {
        let finalTranscript = ''
        let interimTranscript = ''
        for (let i = 0; i < event.results.length; i += 1) {
          const chunk = event.results[i][0]?.transcript || ''
          if (event.results[i].isFinal) {
            finalTranscript += `${chunk} `
          } else {
            interimTranscript += chunk
          }
        }
        const combined = [baseText, finalTranscript.trim(), interimTranscript.trim()].filter(Boolean).join(' ')
        setNlpText(combined)
      }
      rec.onerror = (ev) => {
        setListening(false)
        if (ev?.error && ev.error !== 'aborted') {
          toast.error(`Voice recognition error: ${ev.error}`)
        }
      }
      rec.onend = () => {
        setListening(false)
      }
      recognitionRef.current = rec
      rec.start()
      setListening(true)
    } catch {
      setListening(false)
      toast.error('Could not start microphone')
    }
  }

  const handleCsvUpload = async (file) => {
    if (!file) return
    setLoading(true)
    try {
      const fd = new FormData()
      fd.append('file', file)
      const r = await api.post(`/businesses/${bizId}/data-input/upload-csv`, fd)
      setSession(r.data)
      const init = {}
      r.data.columns.forEach((c) => { init[c] = r.data.suggested_mappings?.[c] || '(skip)' })
      setMappings(init)
      setResult(null)
      toast.success(`Loaded ${r.data.row_count} rows`)
    } catch (err) {
      toast.error(err.response?.data?.detail || 'CSV upload failed')
    } finally {
      setLoading(false)
    }
  }

  const handleImport = async () => {
    setLoading(true)
    try {
      const mapList = Object.entries(mappings)
        .filter(([, v]) => v !== '(skip)')
        .map(([source_column, target_field]) => ({ source_column, target_field }))
      const r = await api.post(`/businesses/${bizId}/data-input/import-csv`, {
        session_id: session.session_id,
        business_id: bizId,
        mappings: mapList,
      })
      setResult(r.data)
      setSession(null)
      toast.success(`Imported ${r.data.imported} records`)
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Import failed')
    } finally {
      setLoading(false)
    }
  }

  const handleNlpExtract = async () => {
    if (!nlpText.trim()) return
    setLoading(true)
    try {
      const r = await api.post(`/businesses/${bizId}/data-input/nlp-extract`, { text: nlpText, language })
      setNlpExtracted(r.data.extracted)
    } catch {
      toast.error('Extraction failed')
    } finally {
      setLoading(false)
    }
  }

  const handleNlpConfirm = async () => {
    setLoading(true)
    try {
      await api.post(`/businesses/${bizId}/data-input/confirm-nlp`, { transaction: nlpExtracted })
      toast.success('Transaction saved!')
      setNlpExtracted(null)
      setNlpText('')
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Failed to save transaction')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title={p.title}
        subtitle={p.subtitle}
        actions={<LanguageSelector value={language} onChange={setLanguage} />}
      />

      <div className="inline-flex rounded-xl bg-white border border-slate-200 p-1">
        <button
          onClick={() => setTab('csv')}
          className={`flex items-center gap-2 px-4 py-2 rounded-lg text-xs font-semibold ${
            tab === 'csv' ? 'bg-primary-600 text-white' : 'text-slate-600'
          }`}
        >
          <FileSpreadsheet size={15} /> {p.csvTab}
        </button>
        <button
          onClick={() => setTab('nlp')}
          className={`flex items-center gap-2 px-4 py-2 rounded-lg text-xs font-semibold ${
            tab === 'nlp' ? 'bg-primary-600 text-white' : 'text-slate-600'
          }`}
        >
          <MessageSquare size={15} /> {p.nlpTab}
        </button>
      </div>

      {tab === 'csv' ? (
        <div className="card space-y-5">
          {result ? (
            <div className="text-center py-8 space-y-3">
              <CheckCircle2 size={36} className="text-emerald-600 mx-auto" />
              <h3 className="text-base font-bold text-slate-900">Imported {result.imported} records</h3>
              {result.skipped > 0 && <p className="text-xs text-amber-600">{result.skipped} rows skipped</p>}
              <button onClick={() => setResult(null)} className="btn-primary">Import Another File</button>
            </div>
          ) : !session ? (
            <div className="text-center py-8">
              <p className="text-sm text-slate-600 mb-3">Upload a `.csv`, `.xlsx`, or `.xls` file (max 10 MB)</p>
              <label className="btn-primary cursor-pointer">
                <span>{loading ? 'Uploading...' : 'Select Spreadsheet'}</span>
                <input type="file" accept=".csv,.xlsx,.xls" className="hidden" onChange={(e) => handleCsvUpload(e.target.files[0])} />
              </label>
            </div>
          ) : (
            <div className="space-y-4">
              <h3 className="text-sm font-bold text-slate-900">Map Columns ({session.row_count} rows)</h3>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                {session.columns.map((col) => (
                  <div key={col} className="flex items-center justify-between gap-2 p-2.5 rounded-xl bg-slate-50 border border-slate-200 text-xs">
                    <span className="font-semibold text-slate-800 truncate">{col}</span>
                    <ArrowRight size={14} className="text-slate-400 shrink-0" />
                    <select
                      className="input-field py-1 w-44 text-xs"
                      value={mappings[col] || '(skip)'}
                      onChange={(e) => setMappings({ ...mappings, [col]: e.target.value })}
                    >
                      {STANDARD_FIELDS.map((f) => <option key={f} value={f}>{f}</option>)}
                    </select>
                  </div>
                ))}
              </div>
              <div className="flex justify-end gap-2">
                <button onClick={() => setSession(null)} className="btn-secondary">Cancel</button>
                <button onClick={handleImport} disabled={loading} className="btn-primary">
                  {loading ? 'Importing...' : 'Import Into Database'}
                </button>
              </div>
            </div>
          )}
        </div>
      ) : (
        <div className="card space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="text-xs text-slate-500">{p.voiceHint}</p>
            {listening && (
              <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-rose-100 text-rose-700 text-xs font-semibold animate-pulse">
                <span className="w-2 h-2 rounded-full bg-rose-600" />
                {p.listening}
              </span>
            )}
          </div>
          <textarea
            rows={3}
            className="input-field"
            value={nlpText}
            onChange={(e) => setNlpText(e.target.value)}
            placeholder={p.placeholder}
          />
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={toggleVoiceInput}
              className={listening ? 'btn-danger' : 'btn-secondary'}
            >
              {listening ? <MicOff size={16} /> : <Mic size={16} />}
              {listening ? p.voiceStop : p.voiceStart}
            </button>
            <button onClick={handleNlpExtract} disabled={loading || !nlpText.trim()} className="btn-primary">
              {p.extractBtn}
            </button>
          </div>
          {nlpExtracted && (
            <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-3">
              <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 text-xs">
                <div>
                  <label className="font-semibold text-slate-600">Type</label>
                  <input className="input-field mt-1" value={nlpExtracted.transaction_type || 'sale'} onChange={(e) => setNlpExtracted({ ...nlpExtracted, transaction_type: e.target.value })} />
                </div>
                <div>
                  <label className="font-semibold text-slate-600">Product</label>
                  <input className="input-field mt-1" value={nlpExtracted.product || ''} onChange={(e) => setNlpExtracted({ ...nlpExtracted, product: e.target.value })} />
                </div>
                <div>
                  <label className="font-semibold text-slate-600">Amount</label>
                  <input type="number" className="input-field mt-1" value={nlpExtracted.amount || ''} onChange={(e) => setNlpExtracted({ ...nlpExtracted, amount: Number(e.target.value) })} />
                </div>
              </div>
              <button onClick={handleNlpConfirm} disabled={loading} className="btn-primary">{p.confirmBtn}</button>
            </div>
          )}
        </div>
      )}
    </div>
  )
}
