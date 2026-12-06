import React from 'react'
import { Navigate } from 'react-router-dom'
import { useAuth } from '../../context/AuthContext'

export function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth()
  if (loading) {
    return (
      <div className="min-h-[60vh] flex items-center justify-center">
        <div className="text-sm text-teal-deep/70 animate-pulse">Loading your session…</div>
      </div>
    )
  }
  if (!user) return <Navigate to="/auth" replace />
  return <>{children}</>
}

export function OrganiserRoute({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth()
  if (loading) {
    return (
      <div className="min-h-[60vh] flex items-center justify-center">
        <div className="text-sm text-teal-deep/70 animate-pulse">Verifying organiser access…</div>
      </div>
    )
  }
  if (!user) return <Navigate to="/auth" replace />
  if (user.role !== 'organiser' && user.role !== 'admin') {
    return (
      <div className="max-w-xl mx-auto my-16 p-8 bg-cream-50 rounded-3xl border border-cream-300 text-center">
        <h1 className="font-serif text-2xl font-semibold text-teal-deep mb-2">Organiser Access Required</h1>
        <p className="text-sm text-teal-deep/75">
          This area is restricted to authorised AIESEC event organisers.
        </p>
      </div>
    )
  }
  return <>{children}</>
}
