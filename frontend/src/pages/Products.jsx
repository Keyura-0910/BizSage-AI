import React, { useState, useEffect, useCallback } from 'react'
import { Plus, Edit3, Trash2, ArrowUpDown, History, CheckCircle2, AlertTriangle, X } from 'lucide-react'
import api from '../services/api'
import { useBusiness } from '../context/BusinessContext'
import { useLanguage } from '../context/LanguageContext'
import NoBusiness from '../components/NoBusiness'
import PageHeader from '../components/PageHeader'
import LanguageSelector from '../components/LanguageSelector'
import LoadingSpinner from '../components/LoadingSpinner'
import EmptyState from '../components/EmptyState'
import toast from 'react-hot-toast'

export default function Products() {
  const { activeBusiness, currencySymbol } = useBusiness()
  const { language, setLanguage, t } = useLanguage()
  const prp = t.pages.products
  const [products, setProducts] = useState([])
  const [movements, setMovements] = useState([])
  const [loading, setLoading] = useState(true)
  const [showForm, setShowForm] = useState(false)
  const [editing, setEditing] = useState(null)
  const [adjustTarget, setAdjustTarget] = useState(null)
  const [deleteTarget, setDeleteTarget] = useState(null)
  const [showMovements, setShowMovements] = useState(false)

  const [form, setForm] = useState({
    name: '', category: '', unit: 'piece', selling_price: '', cost_price: '',
    current_stock: 0, reorder_level: 5,
  })
  const [adjForm, setAdjForm] = useState({ movement_type: 'stock_in', quantity: 10, notes: '' })

  const bizId = activeBusiness?.id

  const loadData = useCallback(async () => {
    if (!bizId) return
    setLoading(true)
    try {
      const [pRes, mRes] = await Promise.all([
        api.get(`/businesses/${bizId}/products`),
        api.get(`/businesses/${bizId}/products/movements/all`),
      ])
      setProducts(pRes.data || [])
      setMovements(mRes.data || [])
    } catch {
      toast.error('Failed to load inventory')
    } finally {
      setLoading(false)
    }
  }, [bizId])

  useEffect(() => { loadData() }, [loadData])

  if (!activeBusiness) return <NoBusiness />

  const openCreate = () => {
    setEditing(null)
    setForm({ name: '', category: '', unit: 'piece', selling_price: '', cost_price: '', current_stock: 0, reorder_level: 5 })
    setShowForm(true)
  }

  const openEdit = (p) => {
    setEditing(p)
    setForm({
      name: p.name, category: p.category || '', unit: p.unit || 'piece',
      selling_price: p.selling_price ?? '', cost_price: p.cost_price ?? '',
      current_stock: p.current_stock ?? 0, reorder_level: p.reorder_level ?? 0,
    })
    setShowForm(true)
  }

  const handleSaveProduct = async (e) => {
    e.preventDefault()
    const payload = {
      name: form.name,
      category: form.category || null,
      unit: form.unit || null,
      selling_price: form.selling_price === '' ? null : Number(form.selling_price),
      cost_price: form.cost_price === '' ? null : Number(form.cost_price),
      current_stock: Number(form.current_stock || 0),
      reorder_level: Number(form.reorder_level || 0),
    }
    try {
      if (editing) {
        await api.put(`/businesses/${bizId}/products/${editing.id}`, payload)
        toast.success('Product updated')
      } else {
        await api.post(`/businesses/${bizId}/products`, payload)
        toast.success('Product added')
      }
      setShowForm(false)
      loadData()
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Save failed')
    }
  }

  const handleAdjustStock = async (e) => {
    e.preventDefault()
    if (!adjustTarget) return
    try {
      await api.post(`/businesses/${bizId}/products/${adjustTarget.id}/adjust`, {
        movement_type: adjForm.movement_type,
        quantity: Number(adjForm.quantity),
        notes: adjForm.notes || null,
      })
      toast.success('Stock updated & movement logged')
      setAdjustTarget(null)
      loadData()
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Adjustment failed')
    }
  }

  const confirmDelete = async () => {
    if (!deleteTarget) return
    try {
      await api.delete(`/businesses/${bizId}/products/${deleteTarget.id}`)
      toast.success('Product deleted')
      setDeleteTarget(null)
      loadData()
    } catch {
      toast.error('Delete failed')
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title={prp.title}
        subtitle={prp.subtitle}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <LanguageSelector value={language} onChange={setLanguage} />
            <button onClick={() => setShowMovements((s) => !s)} className="btn-secondary">
              <History size={16} /> {showMovements ? 'Hide Movements' : 'Movement History'}
            </button>
            <button onClick={openCreate} className="btn-primary">
              <Plus size={16} /> Add Product
            </button>
          </div>
        }
      />

      {loading ? (
        <LoadingSpinner label="Loading inventory..." />
      ) : products.length === 0 ? (
        <EmptyState
          title="No Products in Inventory"
          description="Add products manually or confirm a receipt to start tracking stock automatically."
          action={<button onClick={openCreate} className="btn-primary">Add First Product</button>}
        />
      ) : (
        <div className="card overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="text-xs uppercase text-slate-500 border-b border-slate-200">
              <tr>
                <th className="text-left py-2.5 px-3">Product</th>
                <th className="text-left py-2.5 px-3">Category</th>
                <th className="text-right py-2.5 px-3">Selling Price</th>
                <th className="text-right py-2.5 px-3">Current Stock</th>
                <th className="text-right py-2.5 px-3">Min Threshold</th>
                <th className="text-left py-2.5 px-3">Verification Status</th>
                <th className="text-right py-2.5 px-3">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {products.map((p) => {
                const isLow = p.reorder_level > 0 && p.current_stock <= p.reorder_level
                const inferred = Number(p.inferred_stock_delta || 0)
                return (
                  <tr key={p.id} className="hover:bg-slate-50/70">
                    <td className="py-2.5 px-3 font-semibold text-slate-900">{p.name}</td>
                    <td className="py-2.5 px-3 text-slate-500">{p.category || '—'}</td>
                    <td className="py-2.5 px-3 text-right">
                      {p.selling_price != null ? `${currencySymbol}${Number(p.selling_price).toLocaleString()}` : '—'}
                    </td>
                    <td className="py-2.5 px-3 text-right font-bold">
                      <span className={isLow ? 'text-rose-600' : 'text-slate-900'}>
                        {p.current_stock} {p.unit || ''}
                      </span>
                      {isLow && (
                        <span className="ml-2 inline-flex items-center gap-0.5 px-1.5 py-0.5 rounded bg-amber-100 text-amber-800 text-[10px] font-bold">
                          <AlertTriangle size={10} /> Low
                        </span>
                      )}
                    </td>
                    <td className="py-2.5 px-3 text-right text-slate-500">{p.reorder_level}</td>
                    <td className="py-2.5 px-3 text-xs">
                      {p.verified_stock !== null && p.verified_stock !== undefined ? (
                        <span className="inline-flex items-center gap-1 text-emerald-700 font-medium">
                          <CheckCircle2 size={13} /> Verified: {p.verified_stock}
                          {inferred !== 0 && (
                            <span className="text-amber-700 ml-1">({inferred > 0 ? `+${inferred}` : inferred} receipt delta)</span>
                          )}
                        </span>
                      ) : (
                        <span className="text-amber-700 font-medium">
                          Receipt-inferred ({inferred > 0 ? `+${inferred}` : inferred})
                        </span>
                      )}
                    </td>
                    <td className="py-2.5 px-3 text-right">
                      <div className="inline-flex items-center gap-1">
                        <button
                          onClick={() => {
                            setAdjustTarget(p)
                            setAdjForm({ movement_type: 'stock_in', quantity: 10, notes: '' })
                          }}
                          className="p-1.5 rounded-lg text-slate-500 hover:bg-primary-50 hover:text-primary-600"
                          title="Stock In / Out / Physical Audit"
                        >
                          <ArrowUpDown size={15} />
                        </button>
                        <button
                          onClick={() => openEdit(p)}
                          className="p-1.5 rounded-lg text-slate-500 hover:bg-slate-100 hover:text-primary-600"
                          title="Edit"
                        >
                          <Edit3 size={15} />
                        </button>
                        <button
                          onClick={() => setDeleteTarget(p)}
                          className="p-1.5 rounded-lg text-slate-500 hover:bg-rose-50 hover:text-rose-600"
                          title="Delete"
                        >
                          <Trash2 size={15} />
                        </button>
                      </div>
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      )}

      {showMovements && (
        <div className="card space-y-3">
          <h2 className="text-base font-bold text-slate-900">Recent Inventory Movements</h2>
          {movements.length === 0 ? (
            <p className="text-xs text-slate-500">No inventory movements logged yet.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-xs">
                <thead className="text-slate-500 border-b border-slate-200">
                  <tr>
                    <th className="text-left py-2 px-2">Product</th>
                    <th className="text-left py-2 px-2">Type</th>
                    <th className="text-left py-2 px-2">Source</th>
                    <th className="text-right py-2 px-2">Change</th>
                    <th className="text-right py-2 px-2">Prev → New</th>
                    <th className="text-left py-2 px-2">Notes</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {movements.map((m) => (
                    <tr key={m.id}>
                      <td className="py-2 px-2 font-semibold text-slate-800">{m.product_name || `#${m.product_id}`}</td>
                      <td className="py-2 px-2 capitalize">{m.movement_type.replace('_', ' ')}</td>
                      <td className="py-2 px-2">
                        <span className={`px-1.5 py-0.5 rounded font-semibold ${
                          m.stock_source === 'manual_verified' ? 'bg-emerald-50 text-emerald-700' :
                          m.stock_source === 'receipt_inferred' ? 'bg-indigo-50 text-indigo-700' : 'bg-slate-100 text-slate-700'
                        }`}>
                          {m.stock_source.replace('_', ' ')}
                        </span>
                      </td>
                      <td className={`py-2 px-2 text-right font-bold ${m.quantity_change >= 0 ? 'text-emerald-600' : 'text-rose-600'}`}>
                        {m.quantity_change >= 0 ? `+${m.quantity_change}` : m.quantity_change}
                      </td>
                      <td className="py-2 px-2 text-right text-slate-500">{m.previous_stock} → {m.new_stock}</td>
                      <td className="py-2 px-2 text-slate-500">{m.notes || '—'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {/* Create/Edit Product Modal */}
      {showForm && (
        <div className="fixed inset-0 z-50 bg-slate-900/50 flex items-center justify-center p-4">
          <form onSubmit={handleSaveProduct} className="bg-white rounded-2xl max-w-lg w-full p-6 space-y-4">
            <div className="flex justify-between items-center">
              <h3 className="text-base font-bold text-slate-900">{editing ? 'Edit Product' : 'Add Product'}</h3>
              <button type="button" onClick={() => setShowForm(false)}><X size={18} /></button>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div className="col-span-2">
                <label className="block text-xs font-semibold text-slate-600 mb-1">Product Name</label>
                <input required className="input-field" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Category</label>
                <input className="input-field" value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })} />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Unit</label>
                <input className="input-field" value={form.unit} onChange={(e) => setForm({ ...form, unit: e.target.value })} />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Selling Price</label>
                <input type="number" step="0.01" className="input-field" value={form.selling_price} onChange={(e) => setForm({ ...form, selling_price: e.target.value })} />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Cost Price</label>
                <input type="number" step="0.01" className="input-field" value={form.cost_price} onChange={(e) => setForm({ ...form, cost_price: e.target.value })} />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Current Stock</label>
                <input type="number" step="0.01" className="input-field" value={form.current_stock} onChange={(e) => setForm({ ...form, current_stock: e.target.value })} />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Minimum Reorder Level</label>
                <input type="number" step="0.01" className="input-field" value={form.reorder_level} onChange={(e) => setForm({ ...form, reorder_level: e.target.value })} />
              </div>
            </div>
            <div className="flex justify-end gap-2">
              <button type="button" onClick={() => setShowForm(false)} className="btn-secondary">Cancel</button>
              <button type="submit" className="btn-primary">Save Product</button>
            </div>
          </form>
        </div>
      )}

      {/* Stock Adjustment / Physical Audit Modal */}
      {adjustTarget && (
        <div className="fixed inset-0 z-50 bg-slate-900/50 flex items-center justify-center p-4">
          <form onSubmit={handleAdjustStock} className="bg-white rounded-2xl max-w-md w-full p-6 space-y-4">
            <div className="flex justify-between items-center">
              <h3 className="text-base font-bold text-slate-900">Adjust Stock — {adjustTarget.name}</h3>
              <button type="button" onClick={() => setAdjustTarget(null)}><X size={18} /></button>
            </div>
            <p className="text-xs text-slate-500">Current stock: <strong>{adjustTarget.current_stock} {adjustTarget.unit}</strong></p>
            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">Movement Type</label>
              <select
                className="input-field"
                value={adjForm.movement_type}
                onChange={(e) => setAdjForm({ ...adjForm, movement_type: e.target.value })}
              >
                <option value="stock_in">Stock In (Add Units)</option>
                <option value="stock_out">Stock Out (Remove Units)</option>
                <option value="physical_audit">Physical Stock Verification (Set Exact Count)</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">
                {adjForm.movement_type === 'physical_audit' ? 'Verified Physical Count' : 'Quantity'}
              </label>
              <input
                type="number"
                step="0.01"
                required
                className="input-field"
                value={adjForm.quantity}
                onChange={(e) => setAdjForm({ ...adjForm, quantity: e.target.value })}
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">Notes</label>
              <input
                className="input-field"
                value={adjForm.notes}
                onChange={(e) => setAdjForm({ ...adjForm, notes: e.target.value })}
                placeholder="Supplier restock / shelf audit"
              />
            </div>
            <div className="flex justify-end gap-2">
              <button type="button" onClick={() => setAdjustTarget(null)} className="btn-secondary">Cancel</button>
              <button type="submit" className="btn-primary">Apply Adjustment</button>
            </div>
          </form>
        </div>
      )}

      {/* Delete Confirmation */}
      {deleteTarget && (
        <div className="fixed inset-0 z-50 bg-slate-900/50 flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-md w-full p-6 space-y-4">
            <h3 className="text-base font-bold text-slate-900">Delete Product?</h3>
            <p className="text-sm text-slate-600">Remove <strong>{deleteTarget.name}</strong> from your inventory catalog?</p>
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
