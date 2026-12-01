import React, { useState, useEffect, useCallback } from 'react'
import { Plus, Trash2, X, PackagePlus } from 'lucide-react'
import api from '../services/api'
import { useBusiness } from '../context/BusinessContext'
import { useLanguage } from '../context/LanguageContext'
import NoBusiness from '../components/NoBusiness'
import PageHeader from '../components/PageHeader'
import LanguageSelector from '../components/LanguageSelector'
import LoadingSpinner from '../components/LoadingSpinner'
import EmptyState from '../components/EmptyState'
import toast from 'react-hot-toast'

export default function Purchases() {
  const { activeBusiness, currencySymbol } = useBusiness()
  const { language, setLanguage, t } = useLanguage()
  const pp = t.pages.purchases
  const [rows, setRows] = useState([])
  const [products, setProducts] = useState([])
  const [loading, setLoading] = useState(true)
  const [showAdd, setShowAdd] = useState(false)
  const [form, setForm] = useState({
    product_id: '',
    product_name: '',
    category: '',
    supplier_name: '',
    invoice_number: '',
    date: new Date().toISOString().slice(0, 10),
    quantity: 10,
    unit_cost: '',
    notes: '',
    confirmed: true,
  })

  const bizId = activeBusiness?.id

  const load = useCallback(async () => {
    if (!bizId) return
    setLoading(true)
    try {
      const [purRes, prodRes] = await Promise.all([
        api.get('/purchases', { params: { business_id: bizId } }),
        api.get(`/businesses/${bizId}/products`),
      ])
      setRows(purRes.data || [])
      setProducts(prodRes.data || [])
    } catch {
      toast.error('Failed to load purchase history')
    } finally {
      setLoading(false)
    }
  }, [bizId])

  useEffect(() => { load() }, [load])
  if (!activeBusiness) return <NoBusiness />

  const totalSpend = rows.reduce((acc, r) => acc + Number(r.total_amount || 0), 0)

  const handleSelectProduct = (pid) => {
    const found = products.find((p) => String(p.id) === pid)
    setForm((prev) => ({
      ...prev,
      product_id: pid,
      product_name: found ? found.name : prev.product_name,
      category: found?.category || prev.category,
      unit_cost: found?.cost_price != null ? String(found.cost_price) : prev.unit_cost,
    }))
  }

  const handleSubmit = async (e) => {
    e.preventDefault()
    try {
      await api.post('/purchases', {
        business_id: bizId,
        product_id: form.product_id ? Number(form.product_id) : null,
        product_name: form.product_name,
        category: form.category || null,
        supplier_name: form.supplier_name || null,
        invoice_number: form.invoice_number || null,
        date: form.date,
        quantity: Number(form.quantity),
        unit_cost: Number(form.unit_cost),
        notes: form.notes || null,
        confirmed: form.confirmed,
      })
      toast.success('Purchase confirmed & inventory incremented!')
      setShowAdd(false)
      load()
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Failed to record purchase')
    }
  }

  const handleDelete = async (id) => {
    try {
      await api.delete(`/purchases/${id}`, { params: { business_id: bizId } })
      toast.success('Purchase deleted & stock reversed')
      load()
    } catch {
      toast.error('Failed to delete purchase')
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title={pp.title}
        subtitle={pp.subtitle}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <LanguageSelector value={language} onChange={setLanguage} />
            <button onClick={() => setShowAdd(true)} className="btn-primary">
              <Plus size={16} /> {pp.addBtn}
            </button>
          </div>
        }
      />

      <div className="card flex items-center justify-between">
        <div>
          <p className="text-xs font-semibold text-slate-500 uppercase">Total Purchase Expenditure</p>
          <p className="text-2xl font-bold text-slate-900 mt-1">{currencySymbol}{totalSpend.toLocaleString()}</p>
        </div>
        <div className="text-xs text-slate-500 text-right">
          <p>{rows.length} recorded stock purchases</p>
          <p>Tracked separately from Operating Expenses</p>
        </div>
      </div>

      {loading ? <LoadingSpinner /> : rows.length === 0 ? (
        <EmptyState
          icon={PackagePlus}
          title="No Purchases Recorded"
          description="Record supplier stock purchases here to increase inventory and track COGS cleanly."
        />
      ) : (
        <div className="card overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="text-xs uppercase text-slate-500 border-b border-slate-200">
              <tr>
                <th className="text-left py-2.5 px-3">Date</th>
                <th className="text-left py-2.5 px-3">Product</th>
                <th className="text-left py-2.5 px-3">Details / Supplier</th>
                <th className="text-right py-2.5 px-3">Qty</th>
                <th className="text-right py-2.5 px-3">Unit Cost</th>
                <th className="text-right py-2.5 px-3">Total Cost</th>
                <th className="text-right py-2.5 px-3">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {rows.map((r) => (
                <tr key={r.id}>
                  <td className="py-2.5 px-3 text-slate-600">{r.date}</td>
                  <td className="py-2.5 px-3 font-semibold text-slate-900">{r.product_name || '—'}</td>
                  <td className="py-2.5 px-3 text-xs text-slate-500">{r.description || '—'}</td>
                  <td className="py-2.5 px-3 text-right">{r.quantity ?? '—'}</td>
                  <td className="py-2.5 px-3 text-right">{r.unit_price != null ? `${currencySymbol}${r.unit_price}` : '—'}</td>
                  <td className="py-2.5 px-3 text-right font-bold">{currencySymbol}{Number(r.total_amount).toLocaleString()}</td>
                  <td className="py-2.5 px-3 text-right">
                    <button onClick={() => handleDelete(r.id)} className="p-1.5 text-slate-400 hover:text-rose-600">
                      <Trash2 size={15} />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {showAdd && (
        <div className="fixed inset-0 z-50 bg-slate-900/50 flex items-center justify-center p-4">
          <form onSubmit={handleSubmit} className="bg-white rounded-2xl max-w-lg w-full p-6 space-y-4">
            <div className="flex justify-between items-center">
              <h3 className="text-base font-bold">Record Confirmed Stock Purchase</h3>
              <button type="button" onClick={() => setShowAdd(false)}><X size={18} /></button>
            </div>
            <div className="grid grid-cols-2 gap-3 text-xs">
              <div className="col-span-2">
                <label className="font-semibold text-slate-600">Existing Product (Optional)</label>
                <select className="input-field mt-1" value={form.product_id} onChange={(e) => handleSelectProduct(e.target.value)}>
                  <option value="">-- Create or Match by Name --</option>
                  {products.map((p) => <option key={p.id} value={p.id}>{p.name} (Stock: {p.current_stock})</option>)}
                </select>
              </div>
              <div>
                <label className="font-semibold text-slate-600">Product Name</label>
                <input required className="input-field mt-1" value={form.product_name} onChange={(e) => setForm({ ...form, product_name: e.target.value })} />
              </div>
              <div>
                <label className="font-semibold text-slate-600">Supplier Name</label>
                <input className="input-field mt-1" value={form.supplier_name} onChange={(e) => setForm({ ...form, supplier_name: e.target.value })} />
              </div>
              <div>
                <label className="font-semibold text-slate-600">Invoice # (for duplicate protection)</label>
                <input className="input-field mt-1" value={form.invoice_number} onChange={(e) => setForm({ ...form, invoice_number: e.target.value })} />
              </div>
              <div>
                <label className="font-semibold text-slate-600">Date</label>
                <input type="date" required className="input-field mt-1" value={form.date} onChange={(e) => setForm({ ...form, date: e.target.value })} />
              </div>
              <div>
                <label className="font-semibold text-slate-600">Quantity</label>
                <input type="number" step="0.01" min="0.01" required className="input-field mt-1" value={form.quantity} onChange={(e) => setForm({ ...form, quantity: e.target.value })} />
              </div>
              <div>
                <label className="font-semibold text-slate-600">Unit Cost ({currencySymbol})</label>
                <input type="number" step="0.01" min="0" required className="input-field mt-1" value={form.unit_cost} onChange={(e) => setForm({ ...form, unit_cost: e.target.value })} />
              </div>
            </div>
            <label className="flex items-center gap-2 text-xs font-semibold text-slate-700">
              <input type="checkbox" checked={form.confirmed} onChange={(e) => setForm({ ...form, confirmed: e.target.checked })} />
              Confirm purchase & immediately increment product inventory
            </label>
            <div className="flex justify-end gap-2">
              <button type="button" onClick={() => setShowAdd(false)} className="btn-secondary">Cancel</button>
              <button type="submit" className="btn-primary">Confirm Purchase</button>
            </div>
          </form>
        </div>
      )}
    </div>
  )
}
