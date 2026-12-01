import React, { createContext, useContext, useState, useEffect, useCallback } from 'react'
import api from '../services/api'
import { useAuth } from './AuthContext'

const BusinessContext = createContext(null)

export function BusinessProvider({ children }) {
  const { user } = useAuth()
  const [businesses, setBusinesses] = useState([])
  const [activeBusiness, setActiveBusiness] = useState(null)
  const [loading, setLoading] = useState(true)

  const refreshBusinesses = useCallback(async () => {
    if (!user) {
      setBusinesses([])
      setActiveBusiness(null)
      setLoading(false)
      return
    }
    setLoading(true)
    try {
      const res = await api.get('/businesses')
      const list = res.data || []
      setBusinesses(list)
      const savedId = Number(localStorage.getItem('activeBusinessId'))
      const found = list.find((b) => b.id === savedId) || list[0] || null
      setActiveBusiness(found)
      if (found) localStorage.setItem('activeBusinessId', String(found.id))
    } catch {
      setBusinesses([])
    } finally {
      setLoading(false)
    }
  }, [user])

  useEffect(() => {
    refreshBusinesses()
  }, [refreshBusinesses])

  const selectBusiness = (biz) => {
    setActiveBusiness(biz)
    if (biz) localStorage.setItem('activeBusinessId', String(biz.id))
  }

  const currencySymbol = activeBusiness?.currency === 'USD' ? '$'
    : activeBusiness?.currency === 'EUR' ? '€'
    : activeBusiness?.currency === 'GBP' ? '£'
    : '₹'

  return (
    <BusinessContext.Provider
      value={{
        businesses,
        activeBusiness,
        loading,
        selectBusiness,
        refreshBusinesses,
        currencySymbol,
      }}
    >
      {children}
    </BusinessContext.Provider>
  )
}

export const useBusiness = () => useContext(BusinessContext)
