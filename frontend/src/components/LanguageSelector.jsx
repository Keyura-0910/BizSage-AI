import React from 'react'
import { Globe } from 'lucide-react'

export const SUPPORTED_LANGUAGES = [
  { value: 'English', label: 'English' },
  { value: 'Hindi', label: 'Hindi (हिन्दी)' },
  { value: 'Marathi', label: 'Marathi (मराठी)' },
]

export default function LanguageSelector({ value, onChange, languages = SUPPORTED_LANGUAGES, className = '' }) {
  return (
    <div className={`inline-flex items-center gap-2 ${className}`}>
      <Globe size={15} className="text-slate-500 shrink-0" />
      <select
        aria-label="Output Language"
        className="input-field py-1.5 text-xs w-auto"
        value={value || 'English'}
        onChange={(e) => onChange(e.target.value)}
      >
        {languages.map((l) => (
          <option key={l.value} value={l.value}>
            {l.label}
          </option>
        ))}
      </select>
    </div>
  )
}
