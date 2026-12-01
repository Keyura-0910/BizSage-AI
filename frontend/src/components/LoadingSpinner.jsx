import React from 'react'

export default function LoadingSpinner({ label = 'Loading...' }) {
  return (
    <div className="flex flex-col items-center justify-center py-12 gap-3 text-slate-500">
      <div className="animate-spin rounded-full h-9 w-9 border-2 border-primary-200 border-t-primary-600" />
      <p className="text-xs font-medium">{label}</p>
    </div>
  )
}
