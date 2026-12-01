import React, { createContext, useContext, useState, useCallback, useMemo } from 'react'
import { getAppStrings } from '../utils/appI18n'

const STORAGE_KEY = 'bizsage_language'
const VALID_LANGS = ['English', 'Hindi', 'Marathi']

const LanguageContext = createContext({
  language: 'English',
  setLanguage: () => {},
  t: getAppStrings('English'),
})

export function LanguageProvider({ children }) {
  const [language, setLanguageState] = useState(() => {
    try {
      const saved = localStorage.getItem(STORAGE_KEY)
      return VALID_LANGS.includes(saved) ? saved : 'English'
    } catch {
      return 'English'
    }
  })

  const setLanguage = useCallback((nextLang) => {
    const clean = VALID_LANGS.includes(nextLang) ? nextLang : 'English'
    setLanguageState(clean)
    try {
      localStorage.setItem(STORAGE_KEY, clean)
    } catch {
      // ignore storage errors
    }
  }, [])

  const value = useMemo(
    () => ({
      language,
      setLanguage,
      t: getAppStrings(language),
    }),
    [language, setLanguage]
  )

  return <LanguageContext.Provider value={value}>{children}</LanguageContext.Provider>
}

export function useLanguage() {
  return useContext(LanguageContext)
}
