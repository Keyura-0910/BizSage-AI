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

export default function Transactions() {
  const { activeBusiness, currencySymbol } = useBusiness()
  const { language, setLanguage, t } = useLanguage()
  const tp = t.pages.transactions
  const [rows, setRows] = useState([])
  const [loading, setLoading] = useState(true)
  const [showAdd, setShowAdd] = useState(false)
  const [deleteTarget, setDeleteTarget] = useState(null)
  const [form, setForm] = useState({
    date: new Date().toISOString().slice(0, 10),
    type: 'sale', product_name: '', category: '', quantity: 1, unit_price: '', total_amount: '',
  })

  const bizId = activeBusiness?.id

  const load = useCallback(async () => {
    if (!bizId) return
    setLoading(true)
    try {
      const r = await api.get(`/businesses/${bizId}/transactions`)
      setRows(r.data || [])
    } catch {
      toast.error('Failed to load transactions')
    } finally {
      setLoading(false)
    }
  }, [bizId])

  useEffect(() => { load() }, [load])
  if (!activeBusiness) return <NoBusiness />

  const handleCreate = async (e) => {
    e.preventDefault()
    try {
      const qty = Number(form.quantity || 1)
      const unitP = Number(form.unit_price || 0)
      const total = form.total_amount !== '' ? Number(form.total_amount) : qty * unitP
      await api.post(`/businesses/${bizId}/transactions`, {
        date: form.date,
        type: form.type,
        product_name: form.product_name || null,
        category: form.category || null,
        quantity: qty,
        unit_price: unitP || null,
        total_amount: total,
      })
      toast.success('Transaction recorded')
      setShowAdd(false)
      load()
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Failed to add transaction')
    }
  }

  const confirmDelete = async () => {
    if (!deleteTarget) return
    try {
      await api.delete(`/businesses/${bizId}/transactions/${deleteTarget.id}`)
      toast.success('Transaction deleted')
      setDeleteTarget(null)
      window.dispatchEvent(new CustomEvent('bizsage:data-changed', { detail: { type: 'transaction_deleted', businessId: bizId } }))
      load()
    } catch {
      toast.error('Failed to delete')
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title={tp.title}
        subtitle={tp.subtitle}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <LanguageSelector value={language} onChange={setLanguage} />
            <button onClick={() => setShowAdd(true)} className="btn-primary"><Plus size={16} /> {tp.addBtn}</button>
          </div>
        }
      />

      {loading ? <LoadingSpinner /> : rows.length === 0 ? (
        <EmptyState title={tp.emptyTitle} description={tp.emptyDesc} />
      ) : (
        <div className="card overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="text-xs uppercase text-slate-500 border-b border-slate-200">
              <tr>
                <th className="text-left py-2.5 px-3">{tp.date}</th>
                <th className="text-left py-2.5 px-3">{tp.type}</th>
                <th className="text-left py-2.5 px-3">{tp.product}</th>
                <th className="text-left py-2.5 px-3">{tp.source}</th>
                <th className="text-right py-2.5 px-3">{tp.qty}</th>
                <th className="text-right py-2.5 px-3">{tp.amount}</th>
                <th className="text-right py-2.5 px-3">{tp.action}</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {rows.map((t) => (
                <tr key={t.id} className="hover:bg-slate-50/70">
                  <td className="py-2.5 px-3 text-slate-600">{t.date}</td>
                  <td className="py-2.5 px-3">
                    <span className={`px-2 py-0.5 rounded text-xs font-semibold capitalize ${
                      t.type === 'sale' ? 'bg-emerald-50 text-emerald-700' : 'bg-amber-50 text-amber-700'
                    }`}>{t.type}</span>
                  </td>
                  <td className="py-2.5 px-3 font-medium text-slate-900">{t.product_name || t.description || '—'}</td>
                  <td className="py-2.5 px-3 text-xs text-slate-500 uppercase">{t.source}{t.receipt_id ? ` (#${t.receipt_id})` : ''}</td>
                  <td className="py-2.5 px-3 text-right">{t.quantity ?? '—'}</td>
                  <td className="py-2.5 px-3 text-right font-bold">{currencySymbol}{Number(t.total_amount).toLocaleString()}</td>
                  <td className="py-2.5 px-3 text-right">
                    <button onClick={() => setDeleteTarget(t)} className="p-1.5 text-slate-400 hover:text-rose-600"><Trash2 size={15} /></button>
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
              <h3 className="text-base font-bold">New Transaction</h3>
              <button type="button" onClick={() => setShowAdd(false)}><X size={18} /></button>
            </div>
            <div className="grid grid-cols-2 gap-3 text-xs">
              <div>
                <label className="font-semibold text-slate-600">Date</label>
                <input type="date" required className="input-field mt-1" value={form.date} onChange={(e) => setForm({ ...form, date: e.target.value })} />
              </div>
              <div>
                <label className="font-semibold text-slate-600">Type</label>
                <select className="input-field mt-1" value={form.type} onChange={(e) => setForm({ ...form, type: e.target.value })}>
                  <option value="sale">Sale</option>
                  <option value="purchase">Purchase</option>
                </select>
              </div>
              <div className="col-span-2">
                <label className="font-semibold text-slate-600">Product Name</label>
                <input className="input-field mt-1" value={form.product_name} onChange={(e) => setForm({ ...form, product_name: e.target.value })} />
              </div>
              <div>
                <label className="font-semibold text-slate-600">Quantity</label>
                <input type="number" step="0.01" className="input-field mt-1" value={form.quantity} onChange={(e) => setForm({ ...form, quantity: e.target.value })} />
              </div>
              <div>
                <label className="font-semibold text-slate-600">Total Amount</label>
                <input type="number" step="0.01" required className="input-field mt-1" value={form.total_amount} onChange={(e) => setForm({ ...form, total_amount: e.target.value })} />
              </div>
            </div>
            <div className="flex justify-end gap-2">
              <button type="button" onClick={() => setShowAdd(false)} className="btn-secondary">Cancel</button>
              <button type="submit" className="btn-primary">Save</button>
            </div>
          </form>
        </div>
      )}

      {deleteTarget && (
        <div className="fixed inset-0 z-50 bg-slate-900/50 flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-md w-full p-6 space-y-4">
            <h3 className="text-base font-bold">Delete Transaction?</h3>
            <p className="text-sm text-slate-600">Delete transaction #{deleteTarget.id} ({currencySymbol}{deleteTarget.total_amount})?</p>
            <div className="flex justify-end gap-2">
              <button onClick={() => setDeleteTarget(null)} className="btn-secondary">Cancel</button>
              <button onClick={confirmDelete} className="btn-danger">Delete</button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
