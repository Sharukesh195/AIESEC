import React, { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Check, Sparkles } from 'lucide-react'
import { apiRequest } from '../lib/api'
import { LANGUAGE_OPTIONS } from '../lib/constants'
import { useAuth } from '../context/AuthContext'

export function RegisterPage() {
  const { token, user, participant, refreshMe } = useAuth()
  const navigate = useNavigate()

  const [fullName, setFullName] = useState('')
  const [preferredName, setPreferredName] = useState('')
  const [email, setEmail] = useState(user?.email || '')
  const [organisation, setOrganisation] = useState('')
  const [companions, setCompanions] = useState('')
  const [languages, setLanguages] = useState<string[]>(['English'])
  const [is18Plus, setIs18Plus] = useState(false)
  const [codeOfConduct, setCodeOfConduct] = useState(false)
  const [consentProfiling, setConsentProfiling] = useState(true)
  const [consentShareInterests, setConsentShareInterests] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)

  React.useEffect(() => {
    if (participant) {
      navigate('/assessment', { replace: true })
    }
  }, [participant, navigate])

  const toggleLanguage = (lang: string) => {
    setLanguages((prev) =>
      prev.includes(lang) ? prev.filter((item) => item !== lang) : [...prev, lang]
    )
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError(null)
    if (languages.length === 0) {
      setError('Please select at least one preferred conversation language.')
      return
    }
    if (!is18Plus || !codeOfConduct) {
      setError('Please confirm that you are 18+ and accept the Event Code of Conduct.')
      return
    }
    setSubmitting(true)
    try {
      await apiRequest(
        '/api/participants/register',
        {
          method: 'POST',
          body: JSON.stringify({
            full_name: fullName,
            preferred_name: preferredName,
            email: email || user?.email,
            is_18_plus: is18Plus,
            organisation: organisation || null,
            preferred_languages: languages,
            code_of_conduct_accepted: codeOfConduct,
            consent_personality_profiling: consentProfiling,
            consent_share_interests: consentShareInterests,
            companion_emails: companions
              .split(/[,\s]+/)
              .map((e) => e.trim().toLowerCase())
              .filter(Boolean),
          }),
        },
        token
      )
      await refreshMe()
      navigate('/assessment')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not complete registration.')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="max-w-2xl mx-auto px-4 py-12">
      <div className="bg-cream-50 border border-cream-300 rounded-3xl p-7 sm:p-10 shadow-cafe space-y-6">
        <div>
          <span className="text-xs font-semibold uppercase tracking-widest text-coffee-dark">
            Step 1 of Your Café Journey
          </span>
          <h1 className="font-serif text-3xl font-semibold text-teal-deep mt-1">
            Participant Registration
          </h1>
          <p className="text-sm text-teal-deep/75 mt-1">
            Tell us who you are and how you’d like your data handled. You’ll receive a unique event ID (e.g., AIE001) upon submitting.
          </p>
        </div>

        <form onSubmit={handleSubmit} className="space-y-5">
          <div className="grid sm:grid-cols-2 gap-4">
            <div>
              <label htmlFor="full-name" className="block text-sm font-medium text-teal-deep mb-1">
                Full name *
              </label>
              <input
                id="full-name"
                type="text"
                required
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                placeholder="e.g., Maya Kulkarni"
                className="w-full px-3.5 py-2.5 rounded-xl border border-cream-300 bg-white text-sm"
              />
            </div>

            <div>
              <label htmlFor="preferred-name" className="block text-sm font-medium text-teal-deep mb-1">
                Preferred display name *
              </label>
              <input
                id="preferred-name"
                type="text"
                required
                value={preferredName}
                onChange={(e) => setPreferredName(e.target.value)}
                placeholder="Shown to your table partner"
                className="w-full px-3.5 py-2.5 rounded-xl border border-cream-300 bg-white text-sm"
              />
            </div>
          </div>

          <div className="grid sm:grid-cols-2 gap-4">
            <div>
              <label htmlFor="reg-email" className="block text-sm font-medium text-teal-deep mb-1">
                Email address *
              </label>
              <input
                id="reg-email"
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="w-full px-3.5 py-2.5 rounded-xl border border-cream-300 bg-white text-sm"
              />
            </div>

            <div>
              <label htmlFor="organisation" className="block text-sm font-medium text-teal-deep mb-1">
                College or organisation (optional)
              </label>
              <input
                id="organisation"
                type="text"
                value={organisation}
                onChange={(e) => setOrganisation(e.target.value)}
                placeholder="University, company, or community"
                className="w-full px-3.5 py-2.5 rounded-xl border border-cream-300 bg-white text-sm"
              />
            </div>
          </div>

          <div>
            <label htmlFor="companions" className="block text-sm font-medium text-teal-deep mb-1">
              Coming with friends? Their emails (optional)
            </label>
            <input
              id="companions"
              type="text"
              value={companions}
              onChange={(e) => setCompanions(e.target.value)}
              placeholder="friend@example.com, another@example.com"
              className="w-full px-3.5 py-2.5 rounded-xl border border-cream-300 bg-white text-sm"
            />
            <p className="text-xs text-teal-deep/60 mt-1">
              We'll seat you at different tables so everyone meets someone new.
            </p>
          </div>

          <div>
            <span className="block text-sm font-medium text-teal-deep mb-2">
              Preferred conversation languages * (select all that you’re comfortable chatting in)
            </span>
            <div className="flex flex-wrap gap-2">
              {LANGUAGE_OPTIONS.map((lang) => {
                const selected = languages.includes(lang)
                return (
                  <button
                    key={lang}
                    type="button"
                    onClick={() => toggleLanguage(lang)}
                    aria-pressed={selected}
                    className={`inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-full text-xs font-semibold border transition-colors ${
                      selected
                        ? 'bg-teal-deep text-cream-50 border-teal-deep'
                        : 'bg-white text-teal-deep border-cream-300 hover:bg-cream-100'
                    }`}
                  >
                    {selected && <Check className="w-3.5 h-3.5" />}
                    {lang}
                  </button>
                )
              })}
            </div>
          </div>

          <div className="space-y-3 pt-2 border-t border-cream-200">
            <label className="flex items-start gap-3 cursor-pointer">
              <input
                type="checkbox"
                checked={is18Plus}
                onChange={(e) => setIs18Plus(e.target.checked)}
                className="mt-1 h-4 w-4 rounded border-cream-300 text-teal-deep"
                required
              />
              <span className="text-sm text-teal-deep">
                <strong>I confirm that I am at least 18 years old *</strong> — Beyond the Bio is an adult social networking experience.
              </span>
            </label>

            <label className="flex items-start gap-3 cursor-pointer">
              <input
                type="checkbox"
                checked={codeOfConduct}
                onChange={(e) => setCodeOfConduct(e.target.checked)}
                className="mt-1 h-4 w-4 rounded border-cream-300 text-teal-deep"
                required
              />
              <span className="text-sm text-teal-deep">
                <strong>I agree to the Event Code of Conduct *</strong> — treating all attendees with respect, kindness, and understanding that this is not a dating event.{' '}
                <Link to="/privacy#conduct" className="text-aiesec-blue underline">
                  Read full Code
                </Link>
              </span>
            </label>

            <div className="bg-sage-tint/70 border border-sage/30 rounded-2xl p-4 space-y-3">
              <p className="text-xs font-semibold uppercase tracking-wider text-teal-deep flex items-center gap-1.5">
                <Sparkles className="w-3.5 h-3.5 text-aiesec-blue" /> Optional Consent Preferences
              </p>

              <label className="flex items-start gap-3 cursor-pointer">
                <input
                  type="checkbox"
                  checked={consentProfiling}
                  onChange={(e) => setConsentProfiling(e.target.checked)}
                  className="mt-1 h-4 w-4 rounded border-cream-300 text-teal-deep"
                />
                <span className="text-sm text-teal-deep/90">
                  <strong>Consent to personality profiling (optional):</strong> Complete the 12-item Mini-IPIP reflection to unlock your personality card and include personality compatibility in matching. If unchecked, you’ll skip the personality quiz and be matched purely on interests and conversation preferences.
                </span>
              </label>

              <label className="flex items-start gap-3 cursor-pointer">
                <input
                  type="checkbox"
                  checked={consentShareInterests}
                  onChange={(e) => setConsentShareInterests(e.target.checked)}
                  className="mt-1 h-4 w-4 rounded border-cream-300 text-teal-deep"
                />
                <span className="text-sm text-teal-deep/90">
                  <strong>Consent to share common interests with my match (optional):</strong> Allow your assigned table partner to see which interests you both share.
                </span>
              </label>
            </div>
          </div>

          {error && (
            <div role="alert" className="text-sm text-red-800 bg-red-50 border border-red-200 rounded-xl px-4 py-3">
              {error}
            </div>
          )}

          <button
            type="submit"
            disabled={submitting}
            className="w-full bg-teal-deep text-cream-50 font-semibold py-3.5 rounded-2xl hover:bg-teal-soft transition-colors disabled:opacity-60"
          >
            {submitting ? 'Registering…' : 'Complete Registration & Continue'}
          </button>
        </form>
      </div>
    </div>
  )
}
