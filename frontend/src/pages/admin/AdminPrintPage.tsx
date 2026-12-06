import { useEffect, useState } from 'react'
import { Printer } from 'lucide-react'
import { apiRequest } from '../../lib/api'
import { useAuth } from '../../context/AuthContext'

export function AdminPrintPage() {
  const { token } = useAuth()
  const [rounds, setRounds] = useState<Array<{ id: string; round_number: number; name: string }>>([])
  const [roundId, setRoundId] = useState('')
  const [matches, setMatches] = useState<
    Array<{
      id: string
      table_label: string | null
      table_number: number | null
      explanation_template: string
      members: Array<{ participant_code: string; preferred_name: string }>
    }>
  >([])
  const [participants, setParticipants] = useState<
    Array<{ participant_code: string; preferred_name: string; archetype: string | null; interests: string[] }>
  >([])

  useEffect(() => {
    if (!token) return
    apiRequest<Array<{ id: string; round_number: number; name: string }>>('/api/admin/rounds', {}, token).then((r) => {
      setRounds(r)
      if (r[0]) setRoundId(r[0].id)
    })
    apiRequest<
      Array<{ participant_code: string; preferred_name: string; archetype: string | null; interests: string[] }>
    >('/api/admin/participants', {}, token).then(setParticipants)
  }, [token])

  useEffect(() => {
    if (!token || !roundId) return
    apiRequest<{
      matches: Array<{
        id: string
        table_label: string | null
        table_number: number | null
        explanation_template: string
        members: Array<{ participant_code: string; preferred_name: string }>
      }>
    }>(`/api/admin/rounds/${roundId}/matches`, {}, token).then((res) => setMatches(res.matches))
  }, [token, roundId])

  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-center justify-between gap-3 no-print">
        <select
          value={roundId}
          onChange={(e) => setRoundId(e.target.value)}
          className="px-3.5 py-2 rounded-xl border border-cream-300 bg-white text-sm font-medium"
        >
          {rounds.map((r) => (
            <option key={r.id} value={r.id}>
              Round {r.round_number}: {r.name}
            </option>
          ))}
        </select>
        <button
          type="button"
          onClick={() => window.print()}
          className="inline-flex items-center gap-2 bg-teal-deep text-cream-50 text-xs font-semibold px-5 py-2.5 rounded-xl"
        >
          <Printer className="w-4 h-4" /> Print Table &amp; Personality Cards
        </button>
      </div>

      <section className="space-y-4">
        <h2 className="font-serif text-2xl font-semibold text-teal-deep">Table Assignments</h2>
        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {matches.map((m) => (
            <div key={m.id} className="bg-white border-2 border-teal-deep/30 rounded-2xl p-5 break-inside-avoid">
              <p className="text-xs font-bold uppercase tracking-widest text-coffee-dark">
                {m.table_label || `Table ${m.table_number}`}
              </p>
              <p className="font-serif text-xl font-semibold text-teal-deep mt-1">
                {m.members.map((x) => `${x.preferred_name} (${x.participant_code})`).join(' · ')}
              </p>
              <p className="text-xs text-teal-deep/75 mt-2">{m.explanation_template}</p>
            </div>
          ))}
        </div>
      </section>

      <section className="space-y-4 pt-6 border-t border-cream-300">
        <h2 className="font-serif text-2xl font-semibold text-teal-deep">Participant Name &amp; Profile Cards</h2>
        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {participants.map((p) => (
            <div key={p.participant_code} className="bg-cream-50 border border-cream-300 rounded-2xl p-5 break-inside-avoid">
              <div className="flex justify-between items-center text-xs font-bold text-coffee-dark">
                <span>BEYOND THE BIO</span>
                <span>{p.participant_code}</span>
              </div>
              <p className="font-serif text-2xl font-semibold text-teal-deep mt-2">{p.preferred_name}</p>
              <p className="text-xs font-semibold text-aiesec-blue mt-0.5">{p.archetype || 'Interests-First Profile'}</p>
              <p className="text-[11px] text-teal-deep/75 mt-2">{p.interests.join(' · ')}</p>
            </div>
          ))}
        </div>
      </section>
    </div>
  )
}
