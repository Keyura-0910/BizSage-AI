import React, { useState, useEffect, useCallback } from 'react'
import { Plus, Trash2, X } from 'lucide-react'
import api from '../services/api'
import { useBusiness } from '../context/BusinessContext'
import { useLanguage } from '../context/LanguageContext'
import NoBusiness from '../components/NoBusiness'
import PageHeader from '../components/PageHeader'
import LanguageSelector from '../components/LanguageSelector'
import LoadingSpinner from '../components/LoadingSpinner'
import EmptyState from '../components/EmptyState'
import toast from 'react-hot-toast'

export default function Expenses() {
  const { activeBusiness, currencySymbol } = useBusiness()
  const { language, setLanguage, t } = useLanguage()
  const ep = t.pages.expenses
  const [rows, setRows] = useState([])
  const [loading, setLoading] = useState(true)
  const [showAdd, setShowAdd] = useState(false)
  const [form, setForm] = useState({ date: new Date().toISOString().slice(0, 10), category: 'Rent', description: '', amount: '' })

  const bizId = activeBusiness?.id

  const load = useCallback(async () => {
    if (!bizId) return
    setLoading(true)
    try {
      const r = await api.get(`/businesses/${bizId}/expenses`)
      setRows(r.data || [])
    } catch {
      toast.error('Failed to load expenses')
    } finally {
      setLoading(false)
    }
  }, [bizId])

  useEffect(() => { load() }, [load])
  if (!activeBusiness) return <NoBusiness />

  const handleCreate = async (e) => {
    e.preventDefault()
    try {
      await api.post(`/businesses/${bizId}/expenses`, {
        date: form.date, category: form.category, description: form.description || null, amount: Number(form.amount),
      })
      toast.success('Expense recorded')
      setShowAdd(false)
      load()
    } catch {
      toast.error('Failed to save expense')
    }
  }

  const handleDelete = async (id) => {
    try {
      await api.delete(`/businesses/${bizId}/expenses/${id}`)
      toast.success('Expense deleted')
      load()
    } catch {
      toast.error('Failed to delete expense')
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title={ep.title}
        subtitle={ep.subtitle}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <LanguageSelector value={language} onChange={setLanguage} />
            <button onClick={() => setShowAdd(true)} className="btn-primary"><Plus size={16} /> {ep.addBtn}</button>
          </div>
        }
      />

      {loading ? <LoadingSpinner /> : rows.length === 0 ? (
        <EmptyState title="No Expenses Recorded" description="Log operating expenses for accurate net profit calculations." />
      ) : (
        <div className="card overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="text-xs uppercase text-slate-500 border-b border-slate-200">
              <tr>
                <th className="text-left py-2.5 px-3">Date</th>
                <th className="text-left py-2.5 px-3">Category</th>
                <th className="text-left py-2.5 px-3">Description</th>
                <th className="text-right py-2.5 px-3">Amount</th>
                <th className="text-right py-2.5 px-3">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {rows.map((e) => (
                <tr key={e.id}>
                  <td className="py-2.5 px-3 text-slate-600">{e.date}</td>
                  <td className="py-2.5 px-3 font-semibold text-slate-900">{e.category}</td>
                  <td className="py-2.5 px-3 text-slate-500">{e.description || '—'}</td>
                  <td className="py-2.5 px-3 text-right font-bold">{currencySymbol}{Number(e.amount).toLocaleString()}</td>
                  <td className="py-2.5 px-3 text-right">
                    <button onClick={() => handleDelete(e.id)} className="p-1.5 text-slate-400 hover:text-rose-600"><Trash2 size={15} /></button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {showAdd && (
        <div className="fixed inset-0 z-50 bg-slate-900/50 flex items-center justify-center p-4">
          <form onSubmit={handleCreate} className="bg-white rounded-2xl max-w-md w-full p-6 space-y-4">
            <div className="flex justify-between items-center">
              <h3 className="text-base font-bold">Add Expense</h3>
              <button type="button" onClick={() => setShowAdd(false)}><X size={18} /></button>
            </div>
            <div className="space-y-3 text-xs">
              <div>
                <label className="font-semibold text-slate-600">Date</label>
                <input type="date" required className="input-field mt-1" value={form.date} onChange={(e) => setForm({ ...form, date: e.target.value })} />
              </div>
              <div>
                <label className="font-semibold text-slate-600">Category</label>
                <input required className="input-field mt-1" value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })} />
              </div>
              <div>
                <label className="font-semibold text-slate-600">Description</label>
                <input className="input-field mt-1" value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
              </div>
              <div>
                <label className="font-semibold text-slate-600">Amount</label>
                <input type="number" step="0.01" required className="input-field mt-1" value={form.amount} onChange={(e) => setForm({ ...form, amount: e.target.value })} />
              </div>
            </div>
            <div className="flex justify-end gap-2">
              <button type="button" onClick={() => setShowAdd(false)} className="btn-secondary">Cancel</button>
              <button type="submit" className="btn-primary">Save</button>
            </div>
          </form>
        </div>
      )}
    </div>
  )
}
