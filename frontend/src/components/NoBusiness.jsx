import React from 'react'
import { useNavigate } from 'react-router-dom'
import { Store } from 'lucide-react'

export default function NoBusiness() {
  const navigate = useNavigate()
  return (
    <div className="card text-center py-14 px-6 max-w-lg mx-auto mt-10">
      <div className="w-14 h-14 rounded-2xl bg-primary-50 text-primary-600 flex items-center justify-center mx-auto mb-4">
        <Store size={28} />
      </div>
      <h2 className="text-lg font-bold text-slate-900">No Active Business Workspace</h2>
      <p className="text-sm text-slate-500 mt-1.5">
        Create your business profile first to start scanning receipts, managing inventory, and viewing analytics.
      </p>
      <button onClick={() => navigate('/app/setup')} className="btn-primary mt-5">
        Create Business Workspace
      </button>
    </div>
  )
}
