import React from 'react'

export default function EmptyState({ icon: Icon, title, description, action }) {
  return (
    <div className="card text-center py-12 px-6">
      {Icon && (
        <div className="w-12 h-12 rounded-2xl bg-primary-50 text-primary-600 flex items-center justify-center mx-auto mb-3">
          <Icon size={24} />
        </div>
      )}
      <h3 className="text-base font-bold text-slate-900">{title}</h3>
      {description && <p className="text-sm text-slate-500 mt-1 max-w-md mx-auto">{description}</p>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  )
}
