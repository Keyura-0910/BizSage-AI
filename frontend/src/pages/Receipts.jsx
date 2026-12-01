import React, { useState, useEffect, useCallback } from 'react'
import {
  Upload, FileText, Image as ImageIcon, CheckCircle2, AlertTriangle,
  Trash2, Plus, Eye, Edit3, RefreshCw, ShieldAlert, Scan, X
} from 'lucide-react'
import api from '../services/api'
import { useBusiness } from '../context/BusinessContext'
import { useLanguage } from '../context/LanguageContext'
import NoBusiness from '../components/NoBusiness'
import PageHeader from '../components/PageHeader'
import LanguageSelector from '../components/LanguageSelector'
import LoadingSpinner from '../components/LoadingSpinner'
import EmptyState from '../components/EmptyState'
import toast from 'react-hot-toast'

const MAX_BYTES = 10 * 1024 * 1024
const ALLOWED_EXT = ['.jpg', '.jpeg', '.png', '.pdf']

export default function Receipts() {
  const { activeBusiness, currencySymbol } = useBusiness()
  const { language, setLanguage, t } = useLanguage()
  const rp = t.pages.receipts
  const [ocrStatus, setOcrStatus] = useState(null)
  const [dragOver, setDragOver] = useState(false)
  const [filesQueue, setFilesQueue] = useState([]) // [{file, previewUrl, isPdf}]
  const [activeFileIdx, setActiveFileIdx] = useState(0)
  const [uploadProgress, setUploadProgress] = useState(0)
  const [processing, setProcessing] = useState(false)
  const [saving, setSaving] = useState(false)
  const [documentType, setDocumentType] = useState('printed') // printed | handwritten

  // Editable review state
  const [reviewData, setReviewData] = useState(null)
  const [uploadMeta, setUploadMeta] = useState(null) // {upload_id, file_hash, filename, duplicate_warning}
  const [ocrError, setOcrError] = useState(null)
  const [showRawText, setShowRawText] = useState(false)
  const [allowDuplicate, setAllowDuplicate] = useState(false)

  // History state
  const [receipts, setReceipts] = useState([])
  const [loadingHistory, setLoadingHistory] = useState(true)
  const [selectedReceipt, setSelectedReceipt] = useState(null)
  const [editingReceiptId, setEditingReceiptId] = useState(null)
  const [deleteTarget, setDeleteTarget] = useState(null)

  const bizId = activeBusiness?.id

  const loadHistory = useCallback(async () => {
    if (!bizId) return
    setLoadingHistory(true)
    try {
      const res = await api.get('/receipts', { params: { business_id: bizId } })
      setReceipts(res.data || [])
    } catch {
      toast.error('Failed to load receipt history')
    } finally {
      setLoadingHistory(false)
    }
  }, [bizId])

  useEffect(() => {
    if (!bizId) return
    api.get('/receipts/ocr-status').then((r) => setOcrStatus(r.data)).catch(() => {})
    loadHistory()
  }, [bizId, loadHistory])

  if (!activeBusiness) return <NoBusiness />

  const validateClientFile = (file) => {
    const lower = (file.name || '').toLowerCase()
    if (!ALLOWED_EXT.some((ext) => lower.endsWith(ext))) {
      return `Unsupported file "${file.name}". Please upload JPG, JPEG, PNG, or PDF.`
    }
    if (file.size === 0) {
      return `File "${file.name}" is empty (0 bytes).`
    }
    if (file.size > MAX_BYTES) {
      return `File "${file.name}" exceeds the 10 MB limit.`
    }
    return null
  }

  const handleFilesSelected = (fileList) => {
    const incoming = Array.from(fileList || [])
    if (!incoming.length) return
    const validEntries = []
    for (const f of incoming) {
      const err = validateClientFile(f)
      if (err) {
        toast.error(err)
        continue
      }
      const isPdf = f.name.toLowerCase().endsWith('.pdf')
      validEntries.push({
        file: f,
        isPdf,
        previewUrl: isPdf ? null : URL.createObjectURL(f),
      })
    }
    if (!validEntries.length) return
    setFilesQueue(validEntries)
    setActiveFileIdx(0)
    setReviewData(null)
    setOcrError(null)
    setEditingReceiptId(null)
    setAllowDuplicate(false)
    processFile(validEntries[0].file)
  }

  const processFile = async (file) => {
    setProcessing(true)
    setUploadProgress(0)
    setOcrError(null)
    try {
      const fd = new FormData()
      fd.append('file', file)
      fd.append('business_id', String(bizId))
      fd.append('document_type', documentType)

      const res = await api.post('/receipts/process', fd, {
        onUploadProgress: (evt) => {
          if (evt.total) {
            setUploadProgress(Math.round((evt.loaded * 100) / evt.total))
          }
        },
      })

      const d = res.data
      if (!d.success || !d.structured_data) {
      const errorMessage = d.error || '';

  setOcrError(
    errorMessage.includes('503') || errorMessage.includes('UNAVAILABLE')
      ? 'Receipt processing is temporarily unavailable. Please try again in a few moments.'
      : 'Unable to extract receipt details. Please try again or enter the details manually.'
  );
        setUploadMeta({
          upload_id: d.upload_id,
          file_hash: d.file_hash,
          filename: d.filename,
          duplicate_warning: d.duplicate_warning,
        })
        // Provide blank editable skeleton so user isn't stuck if OCR engine is unavailable
        setReviewData({
          merchant_name: '',
          receipt_number: '',
          transaction_date: new Date().toISOString().slice(0, 10),
          transaction_time: '',
          transaction_type: 'sale',
          currency: activeBusiness.currency || 'INR',
          subtotal: 0,
          tax: 0,
          discount: 0,
          total_amount: 0,
          payment_method: 'UPI',
          items: [{ product_name: '', category: '', quantity: 1, unit_price: 0, total_price: 0, confidence: 100, uncertain: false }],
          raw_ocr_text: '',
          overall_confidence: 0,
          uncertain_fields: [],
          ocr_engine: 'manual',
        })
        return
      }

      const sd = d.structured_data
      setUploadMeta({
        upload_id: d.upload_id,
        file_hash: d.file_hash,
        filename: d.filename,
        duplicate_warning: d.duplicate_warning,
      })
      setReviewData({
        merchant_name: sd.merchant_name || '',
        receipt_number: sd.receipt_number || '',
        transaction_date: sd.transaction_date || new Date().toISOString().slice(0, 10),
        transaction_time: sd.transaction_time || '',
        transaction_type: sd.transaction_type || 'sale',
        currency: sd.currency || activeBusiness.currency || 'INR',
        subtotal: Number(sd.subtotal || 0),
        tax: Number(sd.tax || 0),
        discount: Number(sd.discount || 0),
        total_amount: Number(sd.total_amount || 0),
        payment_method: sd.payment_method || '',
        items: (sd.items && sd.items.length > 0)
          ? sd.items.map((it) => ({ ...it }))
          : [{ product_name: '', category: '', quantity: 1, unit_price: 0, total_price: Number(sd.total_amount || 0), confidence: 70, uncertain: true }],
        raw_ocr_text: sd.raw_ocr_text || '',
        overall_confidence: Number(sd.overall_confidence || 0),
        uncertain_fields: sd.uncertain_fields || [],
        ocr_engine: sd.ocr_engine || 'ocr',
        is_handwritten: Boolean(sd.is_handwritten || documentType === 'handwritten'),
      })
      toast.success('Receipt processed! Review and confirm details.')
    } catch (err) {
      // const msg = err.response?.data?.detail?.message || err.response?.data?.detail || 'Upload or OCR failed'
      // setOcrError(msg)
      // toast.error(msg)
      const status = err.response?.status;

const msg = status === 503
  ? 'Receipt processing is temporarily unavailable. Please try again shortly.'
  : status === 429
    ? 'Too many requests. Please wait a moment and try again.'
    : 'Unable to process receipt. Please try again.';

setOcrError(msg);
toast.error(msg);
    } finally {
      setProcessing(false)
    }
  }

  const recalcTotals = (items, tax, discount) => {
    const sub = Number(items.reduce((acc, it) => acc + Number(it.total_price || 0), 0).toFixed(2))
    const tot = Number(Math.max(0, sub + Number(tax || 0) - Number(discount || 0)).toFixed(2))
    return { subtotal: sub, total_amount: tot }
  }

  const updateItemField = (idx, field, value) => {
    setReviewData((prev) => {
      const items = prev.items.map((it, i) => {
        if (i !== idx) return it
        const next = { ...it, [field]: value }
        if (field === 'quantity' || field === 'unit_price') {
          const q = Number(field === 'quantity' ? value : next.quantity) || 0
          const u = Number(field === 'unit_price' ? value : next.unit_price) || 0
          next.total_price = Number((q * u).toFixed(2))
        }
        return next
      })
      const totals = recalcTotals(items, prev.tax, prev.discount)
      return { ...prev, items, ...totals }
    })
  }

  const addItemRow = () => {
    setReviewData((prev) => ({
      ...prev,
      items: [
        ...prev.items,
        { product_name: '', category: '', quantity: 1, unit_price: 0, total_price: 0, confidence: 100, uncertain: false },
      ],
    }))
  }

  const removeItemRow = (idx) => {
    setReviewData((prev) => {
      const items = prev.items.filter((_, i) => i !== idx)
      const totals = recalcTotals(items, prev.tax, prev.discount)
      return { ...prev, items, ...totals }
    })
  }

  const handleConfirm = async () => {
    if (!reviewData) return
    const validItems = (reviewData.items || [])
      .filter((it) => it.product_name && it.product_name.trim())
      .map((it) => ({
        product_name: it.product_name.trim(),
        category: it.category || null,
        quantity: Number(it.quantity) || 1,
        unit_price: Number(it.unit_price) || 0,
        total_price: Number(it.total_price) || 0,
        confidence: Number(it.confidence || 100),
        uncertain: Boolean(it.uncertain),
      }))

    if (!validItems.length && Number(reviewData.total_amount) <= 0) {
      toast.error('Please add at least one product line item or a positive total amount.')
      return
    }

    setSaving(true)
    try {
      const payload = {
        business_id: bizId,
        upload_id: uploadMeta?.upload_id || null,
        file_hash: uploadMeta?.file_hash || null,
        merchant_name: reviewData.merchant_name || null,
        receipt_number: reviewData.receipt_number || null,
        transaction_date: reviewData.transaction_date || null,
        transaction_time: reviewData.transaction_time || null,
        transaction_type: reviewData.transaction_type || 'sale',
        currency: reviewData.currency || activeBusiness.currency || 'INR',
        subtotal: Number(reviewData.subtotal || 0),
        tax: Number(reviewData.tax || 0),
        discount: Number(reviewData.discount || 0),
        total_amount: Number(reviewData.total_amount || 0),
        payment_method: reviewData.payment_method || null,
        raw_ocr_text: reviewData.raw_ocr_text || '',
        overall_confidence: Number(reviewData.overall_confidence || 0),
        ocr_engine: reviewData.ocr_engine || 'manual',
        items: validItems,
        allow_duplicate: allowDuplicate,
      }

      if (editingReceiptId) {
        await api.put(`/receipts/${editingReceiptId}`, payload)
        toast.success('Receipt updated & inventory reconciled!')
      } else {
        await api.post('/receipts/confirm', payload)
        toast.success('Receipt confirmed, saved to database & inventory updated!')
      }

      setReviewData(null)
      setUploadMeta(null)
      setOcrError(null)
      setEditingReceiptId(null)
      setAllowDuplicate(false)
      await loadHistory()

      // Advance queue if multiple files were uploaded
      if (!editingReceiptId && activeFileIdx + 1 < filesQueue.length) {
        const nextIdx = activeFileIdx + 1
        setActiveFileIdx(nextIdx)
        processFile(filesQueue[nextIdx].file)
      } else {
        setFilesQueue([])
      }
    } catch (err) {
      const detail = err.response?.data?.detail
      if (err.response?.status === 409) {
        toast.error(detail?.message || 'Duplicate receipt detected! Enable "Allow duplicate" if intentional.')
        if (detail?.duplicate_info) {
          setUploadMeta((prev) => ({ ...(prev || {}), duplicate_warning: detail.duplicate_info }))
        }
      } else {
        toast.error(typeof detail === 'string' ? detail : 'Failed to save receipt')
      }
    } finally {
      setSaving(false)
    }
  }

  const startEditReceipt = (rec) => {
    setEditingReceiptId(rec.id)
    setSelectedReceipt(null)
    setOcrError(null)
    setUploadMeta(null)
    setReviewData({
      merchant_name: rec.merchant_name || '',
      receipt_number: rec.receipt_number || '',
      transaction_date: rec.transaction_date || '',
      transaction_time: rec.transaction_time || '',
      transaction_type: rec.transaction_type || 'sale',
      currency: rec.currency || 'INR',
      subtotal: Number(rec.subtotal || 0),
      tax: Number(rec.tax || 0),
      discount: Number(rec.discount || 0),
      total_amount: Number(rec.total_amount || 0),
      payment_method: rec.payment_method || '',
      items: (rec.items || []).map((it) => ({ ...it })),
      raw_ocr_text: rec.raw_ocr_text || '',
      overall_confidence: Number(rec.overall_confidence || 0),
      uncertain_fields: [],
      ocr_engine: rec.ocr_engine || 'manual',
    })
  }

  const confirmDelete = async () => {
    if (!deleteTarget) return
    try {
      const res = await api.delete(`/receipts/${deleteTarget.id}`, { params: { business_id: bizId } })
      const removedTx = Number(res.data?.removed_transactions || 0)
      toast.success(
        removedTx > 0
          ? `Receipt deleted, ${removedTx} linked transaction(s) removed & inventory reversed`
          : 'Receipt deleted & inventory reversed'
      )
      setDeleteTarget(null)
      if (selectedReceipt?.id === deleteTarget.id) setSelectedReceipt(null)
      window.dispatchEvent(new CustomEvent('bizsage:data-changed', { detail: { type: 'receipt_deleted', businessId: bizId } }))
      loadHistory()
    } catch {
      toast.error('Failed to delete receipt')
    }
  }

  const currentFileEntry = filesQueue[activeFileIdx]
  const calcSub = (reviewData?.items || []).reduce((acc, it) => acc + Number(it.total_price || 0), 0)
  const expectedTotal = Math.max(0, Number(reviewData?.subtotal || 0) + Number(reviewData?.tax || 0) - Number(reviewData?.discount || 0))
  const totalMismatch = reviewData && Math.abs(expectedTotal - Number(reviewData.total_amount || 0)) > 1.0

  return (
    <div className="space-y-6">
      <PageHeader
        title={rp.title}
        subtitle={rp.subtitle}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <LanguageSelector value={language} onChange={setLanguage} />
            {ocrStatus && (
              <div className="flex items-center gap-2 text-xs px-3 py-1.5 rounded-xl bg-white border border-slate-200">
                <Scan size={14} className="text-primary-600" />
                {/* <span>
                  Gemini Vision: <strong>{ocrStatus.gemini_vision?.configured ? 'Configured' : 'Not set'}</strong>
                  {' · '}
                  Tesseract: <strong>{ocrStatus.tesseract?.available ? 'Ready' : 'Not installed'}</strong>
                  {' · '}
                  PDF: <strong>{ocrStatus.pdf_support ? 'Ready' : 'Off'}</strong>
                </span> */}
              </div>
            )}
          </div>
        }
      />

      {/* Upload Dropzone */}
      <div
        onDragOver={(e) => { e.preventDefault(); setDragOver(true) }}
        onDragLeave={() => setDragOver(false)}
        onDrop={(e) => {
          e.preventDefault()
          setDragOver(false)
          handleFilesSelected(e.dataTransfer.files)
        }}
        className={`card border-2 border-dashed text-center py-8 transition-colors ${
          dragOver ? 'border-primary-500 bg-primary-50/40' : 'border-slate-300'
        }`}
      >
        <div className="w-12 h-12 rounded-2xl bg-primary-50 text-primary-600 flex items-center justify-center mx-auto mb-3">
          <Upload size={22} />
        </div>
        <h3 className="text-sm font-bold text-slate-900">Drag & Drop Receipt Images or PDFs</h3>
        <p className="text-xs text-slate-500 mt-1">
          Supports JPG, JPEG, PNG, and PDF (up to 10 MB per file). Multiple files supported.
        </p>
        <div className="mt-4 flex flex-wrap items-center justify-center gap-2 text-xs">
          <button
            type="button"
            onClick={() => setDocumentType('printed')}
            className={`px-3 py-1.5 rounded-xl border font-semibold ${
              documentType === 'printed'
                ? 'bg-primary-50 border-primary-400 text-primary-700'
                : 'bg-white border-slate-200 text-slate-600'
            }`}
          >
            {rp.printedMode}
          </button>
          <button
            type="button"
            onClick={() => setDocumentType('handwritten')}
            className={`px-3 py-1.5 rounded-xl border font-semibold ${
              documentType === 'handwritten'
                ? 'bg-amber-50 border-amber-400 text-amber-800'
                : 'bg-white border-slate-200 text-slate-600'
            }`}
          >
            {rp.handwrittenMode}
          </button>
        </div>
        <label className="btn-primary mt-4 cursor-pointer">
          <span>Browse Files</span>
          <input
            type="file"
            multiple
            accept=".jpg,.jpeg,.png,.pdf"
            className="hidden"
            onChange={(e) => handleFilesSelected(e.target.files)}
          />
        </label>

        {filesQueue.length > 1 && (
          <p className="text-xs font-semibold text-primary-700 mt-3">
            Processing file {activeFileIdx + 1} of {filesQueue.length}: {currentFileEntry?.file.name}
          </p>
        )}

        {processing && (
          <div className="max-w-md mx-auto mt-5 space-y-2">
            <div className="flex justify-between text-xs text-slate-600 font-medium">
              <span>Processing</span>
              <span>{uploadProgress}%</span>
            </div>
            <div className="w-full h-2 bg-slate-100 rounded-full overflow-hidden">
              <div
                className="h-full bg-primary-600 transition-all duration-200"
                style={{ width: `${Math.max(15, uploadProgress)}%` }}
              />
            </div>
          </div>
        )}
      </div>

      {/* Error Banner */}
      {ocrError && (
        <div className="p-4 rounded-2xl bg-amber-50 border border-amber-200 flex items-start gap-3 text-xs text-amber-900">
          <AlertTriangle size={18} className="text-amber-600 shrink-0 mt-0.5" />
          <div>
            <p className="font-bold">OCR Notice</p>
            <p className="mt-0.5">{ocrError}</p>
          </div>
        </div>
      )}

      {/* Review & Editable Confirmation Panel */}
      {reviewData && (
        <div className="card space-y-5 border-primary-200">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-4">
            <div>
              <h2 className="text-base font-bold text-slate-900">
                {editingReceiptId ? `Edit Receipt #${editingReceiptId}` : 'Review & Confirm Extracted Receipt'}
              </h2>
              <p className="text-xs text-slate-500">
                Engine: <span className="font-semibold">{reviewData.ocr_engine || 'manual'}</span>
                {' · '}
                Confidence: <span className="font-semibold">{reviewData.overall_confidence}%</span>
                {reviewData.uncertain_fields?.length > 0 && (
                  <span className="text-amber-600 font-semibold"> · Uncertain: {reviewData.uncertain_fields.join(', ')}</span>
                )}
              </p>
            </div>
            <div className="flex items-center gap-2">
              {reviewData.raw_ocr_text && (
                <button
                  type="button"
                  onClick={() => setShowRawText((s) => !s)}
                  className="btn-secondary text-xs py-1.5 px-3"
                >
                  {showRawText ? 'Hide Raw OCR' : 'View Raw OCR'}
                </button>
              )}
              <button
                type="button"
                onClick={() => { setReviewData(null); setEditingReceiptId(null); setOcrError(null) }}
                className="btn-secondary text-xs py-1.5 px-3"
              >
                Cancel
              </button>
            </div>
          </div>

          {/* Handwritten Verification Notice */}
          {reviewData.is_handwritten && (
            <div className="p-3.5 rounded-xl bg-amber-50 border border-amber-200 flex items-start gap-2.5 text-xs text-amber-900">
              <AlertTriangle size={18} className="text-amber-600 shrink-0 mt-0.5" />
              <div>
                <p className="font-bold">Handwritten Record Mode — Manual Verification Required</p>
                <p>Handwritten text and amounts may have lower OCR certainty. Please review and correct every field before confirming.</p>
              </div>
            </div>
          )}

          {/* Duplicate Warning */}
          {uploadMeta?.duplicate_warning?.is_duplicate && (
            <div className="p-3.5 rounded-xl bg-rose-50 border border-rose-200 flex flex-wrap items-center justify-between gap-3 text-xs text-rose-900">
              <div className="flex items-start gap-2.5">
                <ShieldAlert size={18} className="text-rose-600 shrink-0 mt-0.5" />
                <div>
                  <p className="font-bold">Possible Duplicate Receipt Detected</p>
                  <p>{uploadMeta.duplicate_warning.reason} (Existing ID #{uploadMeta.duplicate_warning.existing_receipt_id})</p>
                </div>
              </div>
              <label className="flex items-center gap-2 font-semibold cursor-pointer">
                <input
                  type="checkbox"
                  checked={allowDuplicate}
                  onChange={(e) => setAllowDuplicate(e.target.checked)}
                />
                Allow duplicate save anyway
              </label>
            </div>
          )}

          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            {/* Preview Column */}
            {currentFileEntry && !editingReceiptId && (
              <div className="bg-slate-50 rounded-xl border border-slate-200 p-3 flex flex-col items-center justify-center">
                {currentFileEntry.isPdf ? (
                  <div className="text-center py-8">
                    <FileText size={40} className="text-primary-600 mx-auto mb-2" />
                    <p className="text-xs font-semibold text-slate-700">{currentFileEntry.file.name}</p>
                    <p className="text-[11px] text-slate-400">PDF Receipt</p>
                  </div>
                ) : (
                  <img
                    src={currentFileEntry.previewUrl}
                    alt="Receipt preview"
                    className="max-h-96 rounded-lg object-contain"
                  />
                )}
              </div>
            )}

            {/* Editable Metadata + Items */}
            <div className={`${currentFileEntry && !editingReceiptId ? 'lg:col-span-2' : 'lg:col-span-3'} space-y-4`}>
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-600 mb-1">Merchant Name</label>
                  <input
                    className="input-field"
                    value={reviewData.merchant_name}
                    onChange={(e) => setReviewData({ ...reviewData, merchant_name: e.target.value })}
                    placeholder="Store / Supplier Name"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-600 mb-1">Receipt / Bill #</label>
                  <input
                    className="input-field"
                    value={reviewData.receipt_number}
                    onChange={(e) => setReviewData({ ...reviewData, receipt_number: e.target.value })}
                    placeholder="INV-101"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-600 mb-1">Transaction Type</label>
                  <select
                    className="input-field"
                    value={reviewData.transaction_type}
                    onChange={(e) => setReviewData({ ...reviewData, transaction_type: e.target.value })}
                  >
                    <option value="sale">Sale (Stock Out)</option>
                    <option value="purchase">Purchase / Restock (Stock In)</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-600 mb-1">Date</label>
                  <input
                    type="date"
                    className="input-field"
                    value={reviewData.transaction_date}
                    onChange={(e) => setReviewData({ ...reviewData, transaction_date: e.target.value })}
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-600 mb-1">Time</label>
                  <input
                    className="input-field"
                    value={reviewData.transaction_time}
                    onChange={(e) => setReviewData({ ...reviewData, transaction_time: e.target.value })}
                    placeholder="14:30"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-600 mb-1">Payment Method</label>
                  <input
                    className="input-field"
                    value={reviewData.payment_method}
                    onChange={(e) => setReviewData({ ...reviewData, payment_method: e.target.value })}
                    placeholder="UPI / Cash / Card"
                  />
                </div>
              </div>

              {/* Editable Line Items Table */}
              <div>
                <div className="flex items-center justify-between mb-2">
                  <h3 className="text-xs font-bold uppercase tracking-wider text-slate-500">Line Items</h3>
                  <button type="button" onClick={addItemRow} className="btn-secondary text-xs py-1 px-2.5">
                    <Plus size={14} /> Add Item
                  </button>
                </div>
                <div className="overflow-x-auto border border-slate-200 rounded-xl">
                  <table className="w-full text-xs">
                    <thead className="bg-slate-50 text-slate-600 font-semibold border-b border-slate-200">
                      <tr>
                        <th className="text-left p-2.5">Product</th>
                        <th className="text-left p-2.5">Category</th>
                        <th className="text-right p-2.5 w-20">Qty</th>
                        <th className="text-right p-2.5 w-24">Unit Price</th>
                        <th className="text-right p-2.5 w-24">Line Total</th>
                        <th className="text-center p-2.5 w-16">Conf</th>
                        <th className="p-2.5 w-10"></th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {reviewData.items.map((item, idx) => (
                        <tr key={idx} className={item.uncertain ? 'bg-amber-50/40' : ''}>
                          <td className="p-2">
                            <input
                              className="input-field py-1.5 text-xs"
                              value={item.product_name}
                              onChange={(e) => updateItemField(idx, 'product_name', e.target.value)}
                              placeholder="Item name"
                            />
                          </td>
                          <td className="p-2">
                            <input
                              className="input-field py-1.5 text-xs"
                              value={item.category || ''}
                              onChange={(e) => updateItemField(idx, 'category', e.target.value)}
                              placeholder="Category"
                            />
                          </td>
                          <td className="p-2">
                            <input
                              type="number"
                              step="0.01"
                              min="0.01"
                              className="input-field py-1.5 text-xs text-right"
                              value={item.quantity}
                              onChange={(e) => updateItemField(idx, 'quantity', e.target.value)}
                            />
                          </td>
                          <td className="p-2">
                            <input
                              type="number"
                              step="0.01"
                              min="0"
                              className="input-field py-1.5 text-xs text-right"
                              value={item.unit_price}
                              onChange={(e) => updateItemField(idx, 'unit_price', e.target.value)}
                            />
                          </td>
                          <td className="p-2">
                            <input
                              type="number"
                              step="0.01"
                              min="0"
                              className="input-field py-1.5 text-xs text-right font-semibold"
                              value={item.total_price}
                              onChange={(e) => updateItemField(idx, 'total_price', e.target.value)}
                            />
                          </td>
                          <td className="p-2 text-center">
                            <span className={`px-1.5 py-0.5 rounded text-[10px] font-bold ${
                              (item.confidence || 0) >= 80 ? 'bg-emerald-50 text-emerald-700' : 'bg-amber-100 text-amber-800'
                            }`}>
                              {Math.round(item.confidence || 0)}%
                            </span>
                          </td>
                          <td className="p-2 text-center">
                            <button
                              type="button"
                              onClick={() => removeItemRow(idx)}
                              className="p-1 text-slate-400 hover:text-rose-600"
                              title="Remove row"
                            >
                              <Trash2 size={14} />
                            </button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>

              {/* Totals Row */}
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 bg-slate-50 p-3.5 rounded-xl border border-slate-200">
                <div>
                  <label className="block text-[11px] font-semibold text-slate-500 mb-1">Subtotal ({reviewData.currency})</label>
                  <input
                    type="number"
                    step="0.01"
                    className="input-field py-1.5"
                    value={reviewData.subtotal}
                    onChange={(e) => setReviewData({ ...reviewData, subtotal: Number(e.target.value) })}
                  />
                  <span className="text-[10px] text-slate-400">Items sum: {calcSub.toFixed(2)}</span>
                </div>
                <div>
                  <label className="block text-[11px] font-semibold text-slate-500 mb-1">Tax / GST</label>
                  <input
                    type="number"
                    step="0.01"
                    className="input-field py-1.5"
                    value={reviewData.tax}
                    onChange={(e) => {
                      const tax = Number(e.target.value)
                      const totals = recalcTotals(reviewData.items, tax, reviewData.discount)
                      setReviewData({ ...reviewData, tax, ...totals })
                    }}
                  />
                </div>
                <div>
                  <label className="block text-[11px] font-semibold text-slate-500 mb-1">Discount</label>
                  <input
                    type="number"
                    step="0.01"
                    className="input-field py-1.5"
                    value={reviewData.discount}
                    onChange={(e) => {
                      const discount = Number(e.target.value)
                      const totals = recalcTotals(reviewData.items, reviewData.tax, discount)
                      setReviewData({ ...reviewData, discount, ...totals })
                    }}
                  />
                </div>
                <div>
                  <label className="block text-[11px] font-semibold text-slate-500 mb-1">Final Total</label>
                  <input
                    type="number"
                    step="0.01"
                    className="input-field py-1.5 font-bold text-slate-900"
                    value={reviewData.total_amount}
                    onChange={(e) => setReviewData({ ...reviewData, total_amount: Number(e.target.value) })}
                  />
                </div>
              </div>

              {totalMismatch && (
                <p className="text-xs text-amber-700 font-medium">
                  Note: Subtotal + Tax - Discount ({expectedTotal.toFixed(2)}) differs from Final Total ({Number(reviewData.total_amount).toFixed(2)}). Please verify before confirming.
                </p>
              )}

              {showRawText && reviewData.raw_ocr_text && (
                <pre className="p-3 rounded-xl bg-slate-900 text-slate-100 text-xs overflow-x-auto max-h-48">
                  {reviewData.raw_ocr_text}
                </pre>
              )}

              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={handleConfirm}
                  disabled={saving}
                  className="btn-primary"
                >
                  <CheckCircle2 size={16} />
                  {saving ? 'Saving...' : (editingReceiptId ? 'Update Receipt' : 'Confirm & Save to Database')}
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Receipt History */}
      <div className="card space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-base font-bold text-slate-900">{rp.historyTitle}</h2>
          <button onClick={loadHistory} className="btn-secondary text-xs py-1.5 px-3">
            <RefreshCw size={14} /> Refresh
          </button>
        </div>

        {loadingHistory ? (
          <LoadingSpinner label="Loading receipts..." />
        ) : receipts.length === 0 ? (
          <EmptyState
            icon={ImageIcon}
            title="No Confirmed Receipts Yet"
            description="Upload a receipt above and confirm the extracted line items to store it permanently."
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="text-xs uppercase text-slate-500 border-b border-slate-200">
                <tr>
                  <th className="text-left py-2.5 px-3">Date</th>
                  <th className="text-left py-2.5 px-3">Merchant</th>
                  <th className="text-left py-2.5 px-3">Receipt #</th>
                  <th className="text-left py-2.5 px-3">Items</th>
                  <th className="text-right py-2.5 px-3">Total</th>
                  <th className="text-right py-2.5 px-3">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {receipts.map((r) => (
                  <tr key={r.id} className="hover:bg-slate-50/70">
                    <td className="py-2.5 px-3 text-slate-600">{r.transaction_date || '—'}</td>
                    <td className="py-2.5 px-3 font-semibold text-slate-900">{r.merchant_name || 'Unknown'}</td>
                    <td className="py-2.5 px-3 text-slate-500">{r.receipt_number || `#${r.id}`}</td>
                    <td className="py-2.5 px-3 text-slate-600">{r.items?.length || 0} item(s)</td>
                    <td className="py-2.5 px-3 text-right font-bold text-slate-900">
                      {currencySymbol}{Number(r.total_amount).toLocaleString()}
                    </td>
                    <td className="py-2.5 px-3 text-right">
                      <div className="inline-flex items-center gap-1">
                        <button
                          onClick={() => setSelectedReceipt(r)}
                          className="p-1.5 rounded-lg text-slate-500 hover:bg-slate-100 hover:text-primary-600"
                          title="View Details"
                        >
                          <Eye size={15} />
                        </button>
                        <button
                          onClick={() => startEditReceipt(r)}
                          className="p-1.5 rounded-lg text-slate-500 hover:bg-slate-100 hover:text-primary-600"
                          title="Edit Receipt"
                        >
                          <Edit3 size={15} />
                        </button>
                        <button
                          onClick={() => setDeleteTarget(r)}
                          className="p-1.5 rounded-lg text-slate-500 hover:bg-rose-50 hover:text-rose-600"
                          title="Delete Receipt"
                        >
                          <Trash2 size={15} />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Detail Modal */}
      {selectedReceipt && (
        <div className="fixed inset-0 z-50 bg-slate-900/50 flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-2xl w-full p-6 space-y-4 max-h-[90vh] overflow-y-auto">
            <div className="flex items-center justify-between border-b border-slate-100 pb-3">
              <div>
                <h3 className="text-lg font-bold text-slate-900">
                  {selectedReceipt.merchant_name || 'Receipt'} ({selectedReceipt.receipt_number || `#${selectedReceipt.id}`})
                </h3>
                <p className="text-xs text-slate-500">
                  {selectedReceipt.transaction_date} {selectedReceipt.transaction_time || ''} · {selectedReceipt.payment_method || 'N/A'} · Engine: {selectedReceipt.ocr_engine}
                </p>
              </div>
              <button onClick={() => setSelectedReceipt(null)} className="p-1.5 rounded-lg hover:bg-slate-100">
                <X size={18} />
              </button>
            </div>

            <table className="w-full text-xs border border-slate-200 rounded-xl overflow-hidden">
              <thead className="bg-slate-50 text-slate-600">
                <tr>
                  <th className="text-left p-2.5">Product</th>
                  <th className="text-right p-2.5">Qty</th>
                  <th className="text-right p-2.5">Unit Price</th>
                  <th className="text-right p-2.5">Total</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {(selectedReceipt.items || []).map((it) => (
                  <tr key={it.id}>
                    <td className="p-2.5 font-medium text-slate-800">{it.product_name}</td>
                    <td className="p-2.5 text-right">{it.quantity}</td>
                    <td className="p-2.5 text-right">{currencySymbol}{Number(it.unit_price).toFixed(2)}</td>
                    <td className="p-2.5 text-right font-semibold">{currencySymbol}{Number(it.total_price).toFixed(2)}</td>
                  </tr>
                ))}
              </tbody>
            </table>

            <div className="flex justify-end gap-6 text-xs text-slate-600 pt-2">
              <span>Subtotal: <strong>{currencySymbol}{Number(selectedReceipt.subtotal).toFixed(2)}</strong></span>
              <span>Tax: <strong>{currencySymbol}{Number(selectedReceipt.tax).toFixed(2)}</strong></span>
              <span>Discount: <strong>{currencySymbol}{Number(selectedReceipt.discount).toFixed(2)}</strong></span>
              <span className="text-sm text-slate-900">Total: <strong>{currencySymbol}{Number(selectedReceipt.total_amount).toFixed(2)}</strong></span>
            </div>

            {selectedReceipt.raw_ocr_text && (
              <details className="text-xs">
                <summary className="cursor-pointer font-semibold text-slate-600">Raw OCR Text</summary>
                <pre className="mt-2 p-3 rounded-xl bg-slate-900 text-slate-100 overflow-x-auto max-h-40">
                  {selectedReceipt.raw_ocr_text}
                </pre>
              </details>
            )}
          </div>
        </div>
      )}

      {/* Delete Confirmation Modal */}
      {deleteTarget && (
        <div className="fixed inset-0 z-50 bg-slate-900/50 flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-md w-full p-6 space-y-4">
            <h3 className="text-base font-bold text-slate-900">Delete Receipt?</h3>
            <p className="text-sm text-slate-600">
              This will delete {deleteTarget.is_handwritten ? 'handwritten record' : 'printed receipt'} <strong>{deleteTarget.receipt_number || `#${deleteTarget.id}`}</strong>, remove its linked transactions from Transactions &amp; Dashboard, and reverse its stock adjustments.
            </p>
            <div className="flex justify-end gap-2">
              <button onClick={() => setDeleteTarget(null)} className="btn-secondary">Cancel</button>
              <button onClick={confirmDelete} className="btn-danger">Delete Receipt</button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
