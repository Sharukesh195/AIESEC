import { useState } from 'react'
import { Link, useLocation } from 'react-router-dom'
import { Coffee, Menu, Shield, UserCheck, X, LogOut } from 'lucide-react'
import { useAuth } from '../../context/AuthContext'

export function Navbar() {
  const { user, participant, signOut } = useAuth()
  const [open, setOpen] = useState(false)
  const location = useLocation()

  const isOrganiser = user?.role === 'organiser' || user?.role === 'admin'

  const navLinkClass = (path: string) =>
    `text-sm font-medium transition-colors px-3 py-2 rounded-lg ${
      location.pathname === path
        ? 'bg-teal-deep text-cream-50'
        : 'text-teal-deep/80 hover:text-teal-deep hover:bg-cream-200/70'
    }`

  return (
    <header className="sticky top-0 z-40 bg-cream/95 backdrop-blur border-b border-cream-300/70 no-print">
      <div className="max-w-6xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between">
        <Link to="/" className="flex items-center gap-2.5 group">
          <span className="w-9 h-9 rounded-xl bg-teal-deep text-cream-50 flex items-center justify-center shadow-sm group-hover:bg-coffee transition-colors">
            <Coffee className="w-5 h-5" />
          </span>
          <div className="leading-tight">
            <span className="font-serif font-semibold text-base text-teal-deep block">Beyond the Bio</span>
            <span className="text-[11px] uppercase tracking-wider text-coffee-dark font-medium block">
              An AIESEC Experience
            </span>
          </div>
        </Link>

        <nav className="hidden md:flex items-center gap-1" aria-label="Main navigation">
          <Link to="/" className={navLinkClass('/')}>
            Home
          </Link>
          <Link to="/privacy" className={navLinkClass('/privacy')}>
            Privacy &amp; Conduct
          </Link>
          {user && !participant && (
            <Link to="/register" className={navLinkClass('/register')}>
              Complete Registration
            </Link>
          )}
          {participant && (
            <>
              <Link to="/assessment" className={navLinkClass('/assessment')}>
                Questionnaire
              </Link>
              <Link to="/results" className={navLinkClass('/results')}>
                My Profile
              </Link>
              <Link to="/dashboard" className={navLinkClass('/dashboard')}>
                Dashboard
              </Link>
              <Link to="/feedback" className={navLinkClass('/feedback')}>
                Feedback
              </Link>
            </>
          )}
          {isOrganiser && (
            <Link to="/admin" className={navLinkClass('/admin')}>
              <span className="inline-flex items-center gap-1">
                <Shield className="w-3.5 h-3.5" /> Organiser
              </span>
            </Link>
          )}
        </nav>

        <div className="hidden md:flex items-center gap-2">
          {user ? (
            <div className="flex items-center gap-2">
              {participant && (
                <span className="text-xs font-semibold px-2.5 py-1 rounded-full bg-sage-tint text-teal-deep border border-sage/30">
                  {participant.participant_code}
                </span>
              )}
              <button
                onClick={() => signOut()}
                className="inline-flex items-center gap-1.5 text-sm font-medium text-teal-deep/80 hover:text-teal-deep px-3 py-1.5 rounded-lg border border-cream-300 bg-cream-50 hover:bg-cream-200 transition-colors"
              >
                <LogOut className="w-4 h-4" />
                Sign out
              </button>
            </div>
          ) : (
            <Link
              to="/auth"
              className="inline-flex items-center gap-1.5 text-sm font-semibold bg-teal-deep text-cream-50 px-4 py-2 rounded-xl hover:bg-teal-soft transition-colors"
            >
              <UserCheck className="w-4 h-4" />
              Sign in / Join
            </Link>
          )}
        </div>

        <button
          type="button"
          className="md:hidden p-2 rounded-lg text-teal-deep hover:bg-cream-200"
          onClick={() => setOpen((prev) => !prev)}
          aria-label={open ? 'Close menu' : 'Open menu'}
          aria-expanded={open}
        >
          {open ? <X className="w-6 h-6" /> : <Menu className="w-6 h-6" />}
        </button>
      </div>

      {open && (
        <div className="md:hidden border-t border-cream-300 bg-cream-50 px-4 py-4 space-y-2">
          <Link to="/" onClick={() => setOpen(false)} className="block px-3 py-2 rounded-lg text-sm font-medium hover:bg-cream-200">
            Home
          </Link>
          <Link to="/privacy" onClick={() => setOpen(false)} className="block px-3 py-2 rounded-lg text-sm font-medium hover:bg-cream-200">
            Privacy &amp; Conduct
          </Link>
          {user && !participant && (
            <Link to="/register" onClick={() => setOpen(false)} className="block px-3 py-2 rounded-lg text-sm font-medium hover:bg-cream-200">
              Complete Registration
            </Link>
          )}
          {participant && (
            <>
              <Link to="/assessment" onClick={() => setOpen(false)} className="block px-3 py-2 rounded-lg text-sm font-medium hover:bg-cream-200">
                Questionnaire
              </Link>
              <Link to="/results" onClick={() => setOpen(false)} className="block px-3 py-2 rounded-lg text-sm font-medium hover:bg-cream-200">
                My Profile
              </Link>
              <Link to="/dashboard" onClick={() => setOpen(false)} className="block px-3 py-2 rounded-lg text-sm font-medium hover:bg-cream-200">
                Dashboard ({participant.participant_code})
              </Link>
              <Link to="/feedback" onClick={() => setOpen(false)} className="block px-3 py-2 rounded-lg text-sm font-medium hover:bg-cream-200">
                Feedback
              </Link>
            </>
          )}
          {isOrganiser && (
            <Link to="/admin" onClick={() => setOpen(false)} className="block px-3 py-2 rounded-lg text-sm font-semibold text-aiesec-blue hover:bg-cream-200">
              Organiser Admin
            </Link>
          )}
          <div className="pt-2 border-t border-cream-200">
            {user ? (
              <button
                onClick={() => {
                  signOut()
                  setOpen(false)
                }}
                className="w-full text-left px-3 py-2 rounded-lg text-sm font-medium text-coffee-dark hover:bg-cream-200"
              >
                Sign out
              </button>
            ) : (
              <Link
                to="/auth"
                onClick={() => setOpen(false)}
                className="block text-center bg-teal-deep text-cream-50 px-4 py-2.5 rounded-xl text-sm font-semibold"
              >
                Sign in / Join
              </Link>
            )}
          </div>
        </div>
      )}
    </header>
  )
}
