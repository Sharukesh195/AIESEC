import React, { useEffect, useState } from 'react'
import { Download, Lock, Play, Plus, RefreshCw, Send, Unlock, ArrowLeftRight, Eye } from 'lucide-react'
import { apiRequest } from '../../lib/api'
import { useAuth } from '../../context/AuthContext'

interface EventRound {
  id: string
  round_number: number
  name: string
  round_type: 'comfort' | 'unexpected' | 'circle' | 'custom'
  table_capacity: number
  duration_minutes: number
  allow_repeat_matches: boolean
  weights: { interests: number; conversation: number; personality: number; goals: number }
  status: 'draft' | 'locked' | 'published'
}

interface AdminMatchMember {
  id: string
  participant_code: string
  preferred_name: string
  languages: string[]
}

interface AdminMatch {
  id: string
  table_number: number | null
  table_label: string | null
  compatibility_score: number
  score_breakdown: Record<string, unknown>
  explanation_template: string
  status: string
  members: AdminMatchMember[]
}

interface UnmatchedItem {
  id: string
  participant_code: string
  preferred_name: string
  reason?: string
}

export function AdminMatchingPage() {
  const { token } = useAuth()
  const [rounds, setRounds] = useState<EventRound[]>([])
  const [selectedRoundId, setSelectedRoundId] = useState<string>('')
  const [matches, setMatches] = useState<AdminMatch[]>([])
  const [unmatched, setUnmatched] = useState<UnmatchedItem[]>([])
  const [previewMatches, setPreviewMatches] = useState<AdminMatch[] | null>(null)
  const [weights, setWeights] = useState({ interests: 35, conversation: 30, personality: 20, goals: 15 })
  const [roundEdit, setRoundEdit] = useState({ name: '', table_capacity: 2, allow_repeat_matches: false })
  const [newRoundName, setNewRoundName] = useState('')
  const [newRoundCap, setNewRoundCap] = useState(2)

  // Manual swap & odd-attendance controls
  const [swapA, setSwapA] = useState('')
  const [swapB, setSwapB] = useState('')
  const [triadParticipantId, setTriadParticipantId] = useState('')
  const [triadMatchId, setTriadMatchId] = useState('')
  const [inspectedMatch, setInspectedMatch] = useState<AdminMatch | null>(null)
  const [message, setMessage] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  const loadRounds = async () => {
    const list = await apiRequest<EventRound[]>('/api/admin/rounds', {}, token)
    setRounds(list)
    if (list.length > 0 && !selectedRoundId) {
      setSelectedRoundId(list[0].id)
    }
  }

  const loadRoundMatches = async (rid: string) => {
    if (!rid) return
    const res = await apiRequest<{
      round: EventRound
      matches: AdminMatch[]
      unmatched: UnmatchedItem[]
    }>(`/api/admin/rounds/${rid}/matches`, {}, token)
    setMatches(res.matches)
    setUnmatched(res.unmatched)
    setWeights(res.round.weights)
    setRoundEdit({
      name: res.round.name,
      table_capacity: res.round.table_capacity,
      allow_repeat_matches: res.round.allow_repeat_matches,
    })
    setPreviewMatches(null)
  }

  useEffect(() => {
    if (token) loadRounds()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [token])

  useEffect(() => {
    if (token && selectedRoundId) loadRoundMatches(selectedRoundId)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [token, selectedRoundId])

  const currentRound = rounds.find((r) => r.id === selectedRoundId)
  const weightSum = weights.interests + weights.conversation + weights.personality + weights.goals

  const runGenerate = async (previewOnly: boolean) => {
    setError(null)
    setMessage(null)
    if (Math.abs(weightSum - 100) > 0.01) {
      setError(`Weights must total 100 (currently ${weightSum}).`)
      return
    }
    try {
      const res = await apiRequest<{
        preview_only: boolean
        matches: AdminMatch[]
        unmatched: UnmatchedItem[]
        warnings?: string[]
      }>(
        `/api/admin/rounds/${selectedRoundId}/generate`,
        { method: 'POST', body: JSON.stringify({ weights, preview_only: previewOnly }) },
        token
      )
      if (previewOnly) {
        setPreviewMatches(res.matches)
        setUnmatched(res.unmatched)
        setMessage(
          `Preview ready: ${res.matches.length} tables, ${res.unmatched.length} unseated.` +
            (res.warnings?.length ? ` Note: ${res.warnings.join(' ')}` : '')
        )
      } else {
        setMessage(
          `Generated ${res.matches.length} tables as draft.` +
            (res.warnings?.length ? ` Note: ${res.warnings.join(' ')}` : '')
        )
        await loadRounds()
        await loadRoundMatches(selectedRoundId)
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to generate matches.')
    }
  }

  const saveRoundSettings = async (e: React.FormEvent) => {
    e.preventDefault()
    setError(null)
    setMessage(null)
    try {
      await apiRequest(
        `/api/admin/rounds/${selectedRoundId}`,
        { method: 'PATCH', body: JSON.stringify({ ...roundEdit, weights }) },
        token
      )
      setMessage('Round settings updated.')
      loadRounds()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to update round.')
    }
  }

  const createRound = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!newRoundName.trim()) return
    const created = await apiRequest<EventRound>(
      '/api/admin/rounds',
      {
        method: 'POST',
        body: JSON.stringify({
          name: newRoundName,
          round_type: newRoundCap >= 4 ? 'circle' : 'custom',
          table_capacity: newRoundCap,
          duration_minutes: 20,
          weights: { interests: 35, conversation: 30, personality: 20, goals: 15 },
        }),
      },
      token
    )
    setNewRoundName('')
    await loadRounds()
    setSelectedRoundId(created.id)
  }

  const transitionRound = async (action: 'lock' | 'publish' | 'unpublish') => {
    setError(null)
    setMessage(null)
    try {
      await apiRequest(`/api/admin/rounds/${selectedRoundId}/${action}`, { method: 'POST' }, token)
      setMessage(`Round ${action}ed successfully.`)
      await loadRounds()
      await loadRoundMatches(selectedRoundId)
    } catch (err) {
      setError(err instanceof Error ? err.message : `Could not ${action} round.`)
    }
  }

  const handleSwap = async (e: React.FormEvent) => {
    e.preventDefault()
    setError(null)
    try {
      await apiRequest(
        `/api/admin/rounds/${selectedRoundId}/swap`,
        { method: 'POST', body: JSON.stringify({ action: 'swap', participant_a_id: swapA, participant_b_id: swapB }) },
        token
      )
      setMessage('Swapped participants while enforcing all constraints.')
      setSwapA('')
      setSwapB('')
      loadRoundMatches(selectedRoundId)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Swap rejected by constraint validator.')
    }
  }

  const handleTriadAssign = async (e: React.FormEvent) => {
    e.preventDefault()
    setError(null)
    try {
      await apiRequest(
        `/api/admin/rounds/${selectedRoundId}/swap`,
        {
          method: 'POST',
          body: JSON.stringify({
            action: 'add_to_group',
            participant_a_id: triadParticipantId,
            target_match_id: triadMatchId,
          }),
        },
        token
      )
      setMessage('Added unmatched participant into an approved group of 3.')
      setTriadParticipantId('')
      setTriadMatchId('')
      loadRoundMatches(selectedRoundId)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Cannot add to group.')
    }
  }

  const exportTablesCsv = async () => {
    const csv = await apiRequest<string>(`/api/admin/exports/round-${selectedRoundId}-tables.csv`, {}, token)
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `round-${currentRound?.round_number || 1}-tables.csv`
    a.click()
    URL.revokeObjectURL(url)
  }

  const allAssignedMembers = matches.flatMap((m) => m.members || [])

  return (
    <div className="space-y-6">
      {/* Round Selector + Create New Round */}
      <div className="bg-cream-50 border border-cream-300 rounded-3xl p-5 flex flex-wrap items-center justify-between gap-4">
        <div className="flex flex-wrap gap-2">
          {rounds.map((r) => (
            <button
              key={r.id}
              type="button"
              onClick={() => setSelectedRoundId(r.id)}
              className={`px-4 py-2 rounded-xl text-xs font-semibold border transition-colors ${
                r.id === selectedRoundId
                  ? 'bg-teal-deep text-cream-50 border-teal-deep'
                  : 'bg-white text-teal-deep border-cream-300 hover:bg-cream-100'
              }`}
            >
              R{r.round_number}: {r.name}{' '}
              <span className="ml-1 opacity-75 uppercase">({r.status})</span>
            </button>
          ))}
        </div>

        <form onSubmit={createRound} className="flex items-center gap-2 text-xs">
          <input
            type="text"
            value={newRoundName}
            onChange={(e) => setNewRoundName(e.target.value)}
            placeholder="New round name…"
            className="px-3 py-2 rounded-xl border border-cream-300 bg-white"
          />
          <input
            type="number"
            min={2}
            max={8}
            value={newRoundCap}
            onChange={(e) => setNewRoundCap(Number(e.target.value))}
            title="Table capacity"
            className="w-16 px-2.5 py-2 rounded-xl border border-cream-300 bg-white"
          />
          <button type="submit" className="inline-flex items-center gap-1 bg-coffee text-white px-3 py-2 rounded-xl font-semibold">
            <Plus className="w-3.5 h-3.5" /> Add Round
          </button>
        </form>
      </div>

      {/* Weights & Round Controls */}
      {currentRound && (
        <div className="grid lg:grid-cols-12 gap-6">
          <form onSubmit={saveRoundSettings} className="lg:col-span-5 bg-cream-50 border border-cream-300 rounded-3xl p-6 space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="font-serif text-xl font-semibold text-teal-deep">Compatibility Weights</h2>
              <span
                className={`px-2.5 py-1 rounded-full text-xs font-bold ${
                  Math.abs(weightSum - 100) < 0.01 ? 'bg-sage-tint text-teal-deep' : 'bg-red-100 text-red-800'
                }`}
              >
                Total: {weightSum}%
              </span>
            </div>

            {(['interests', 'conversation', 'personality', 'goals'] as const).map((key) => (
              <div key={key} className="space-y-1">
                <div className="flex justify-between text-xs font-semibold capitalize">
                  <span>{key}</span>
                  <span>{weights[key]}%</span>
                </div>
                <input
                  type="range"
                  min={0}
                  max={100}
                  step={5}
                  value={weights[key]}
                  onChange={(e) => setWeights((w) => ({ ...w, [key]: Number(e.target.value) }))}
                  className="w-full accent-teal-deep"
                />
              </div>
            ))}

            <div className="pt-2 border-t border-cream-200 grid grid-cols-2 gap-3 text-xs">
              <div>
                <label className="block font-semibold mb-1">Round Name</label>
                <input
                  type="text"
                  value={roundEdit.name}
                  onChange={(e) => setRoundEdit((r) => ({ ...r, name: e.target.value }))}
                  className="w-full px-2.5 py-1.5 rounded-lg border border-cream-300 bg-white"
                />
              </div>
              <div>
                <label className="block font-semibold mb-1">Table Capacity</label>
                <input
                  type="number"
                  min={2}
                  max={8}
                  value={roundEdit.table_capacity}
                  onChange={(e) => setRoundEdit((r) => ({ ...r, table_capacity: Number(e.target.value) }))}
                  className="w-full px-2.5 py-1.5 rounded-lg border border-cream-300 bg-white"
                />
              </div>
            </div>

            <label className="flex items-center gap-2 text-xs font-medium">
              <input
                type="checkbox"
                checked={roundEdit.allow_repeat_matches}
                onChange={(e) => setRoundEdit((r) => ({ ...r, allow_repeat_matches: e.target.checked }))}
              />
              Allow repeat pairs from earlier rounds
            </label>

            <button
              type="submit"
              disabled={currentRound.status !== 'draft'}
              className="w-full py-2 rounded-xl border border-cream-300 bg-white text-xs font-semibold hover:bg-cream-100 disabled:opacity-40"
            >
              Save Round Configuration
            </button>
          </form>

          <div className="lg:col-span-7 bg-cream-50 border border-cream-300 rounded-3xl p-6 space-y-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="font-serif text-xl font-semibold text-teal-deep">
                  Round {currentRound.round_number} Actions ({currentRound.status.toUpperCase()})
                </h2>
                <p className="text-xs text-teal-deep/70">
                  Locked and published rounds cannot be silently overwritten.
                </p>
              </div>
              <button
                type="button"
                onClick={exportTablesCsv}
                className="inline-flex items-center gap-1.5 text-xs font-semibold px-3.5 py-2 rounded-xl border border-cream-300 bg-white hover:bg-cream-100"
              >
                <Download className="w-3.5 h-3.5" /> Tables CSV
              </button>
            </div>

            <div className="flex flex-wrap gap-2.5 text-xs font-semibold">
              <button
                type="button"
                onClick={() => runGenerate(true)}
                className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl bg-white border border-cream-300 hover:bg-cream-100"
              >
                <Eye className="w-4 h-4" /> Preview Matches
              </button>
              <button
                type="button"
                disabled={currentRound.status !== 'draft'}
                onClick={() => runGenerate(false)}
                className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl bg-teal-deep text-cream-50 hover:bg-teal-soft disabled:opacity-40"
              >
                <Play className="w-4 h-4" /> {matches.length ? 'Regenerate Draft' : 'Generate Matches'}
              </button>
              {currentRound.status === 'draft' && (
                <button
                  type="button"
                  onClick={() => transitionRound('lock')}
                  className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl bg-coffee text-white"
                >
                  <Lock className="w-4 h-4" /> Lock Matches
                </button>
              )}
              {currentRound.status !== 'published' && (
                <button
                  type="button"
                  onClick={() => transitionRound('publish')}
                  className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl bg-aiesec-blue text-white"
                >
                  <Send className="w-4 h-4" /> Publish to Participants
                </button>
              )}
              {currentRound.status !== 'draft' && (
                <button
                  type="button"
                  onClick={() => transitionRound('unpublish')}
                  className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl bg-white border border-cream-300 text-coffee-dark"
                >
                  <Unlock className="w-4 h-4" /> Return to Draft
                </button>
              )}
            </div>

            {message && (
              <div className="text-xs bg-sage-tint border border-sage/30 text-teal-deep rounded-xl px-4 py-2.5 font-medium">
                {message}
              </div>
            )}
            {error && (
              <div role="alert" className="text-xs bg-red-50 border border-red-200 text-red-800 rounded-xl px-4 py-2.5">
                {error}
              </div>
            )}

            {/* Manual Swap */}
            {currentRound.status === 'draft' && matches.length >= 2 && (
              <form onSubmit={handleSwap} className="pt-3 border-t border-cream-200 space-y-2">
                <p className="text-xs font-bold text-teal-deep flex items-center gap-1.5">
                  <ArrowLeftRight className="w-3.5 h-3.5 text-coffee" /> Manual Constraint-Checked Swap
                </p>
                <div className="grid sm:grid-cols-3 gap-2 text-xs">
                  <select
                    required
                    value={swapA}
                    onChange={(e) => setSwapA(e.target.value)}
                    className="px-3 py-2 rounded-xl border border-cream-300 bg-white"
                  >
                    <option value="">Participant 1…</option>
                    {allAssignedMembers.map((m) => (
                      <option key={m.id} value={m.id}>
                        {m.participant_code} · {m.preferred_name}
                      </option>
                    ))}
                  </select>
                  <select
                    required
                    value={swapB}
                    onChange={(e) => setSwapB(e.target.value)}
                    className="px-3 py-2 rounded-xl border border-cream-300 bg-white"
                  >
                    <option value="">Participant 2…</option>
                    {allAssignedMembers.map((m) => (
                      <option key={m.id} value={m.id}>
                        {m.participant_code} · {m.preferred_name}
                      </option>
                    ))}
                  </select>
                  <button type="submit" className="bg-teal-deep text-cream-50 rounded-xl px-4 py-2 font-semibold">
                    Swap Pairings
                  </button>
                </div>
              </form>
            )}
          </div>
        </div>
      )}

      {/* Unmatched Participants + Odd-Attendance Triad Approval */}
      {unmatched.length > 0 && (
        <div className="bg-amber-50 border border-amber-200 rounded-3xl p-6 space-y-3">
          <h3 className="font-serif text-lg font-semibold text-amber-950">
            Unseated Participants ({unmatched.length})
          </h3>
          <ul className="space-y-1.5 text-xs text-amber-950">
            {unmatched.map((u) => (
              <li key={u.id}>
                <strong>{u.participant_code} ({u.preferred_name})</strong> — {u.reason || 'Awaiting pairing'}
              </li>
            ))}
          </ul>
          {currentRound?.status === 'draft' && matches.length > 0 && (
            <form onSubmit={handleTriadAssign} className="grid sm:grid-cols-3 gap-2 pt-2 text-xs">
              <select
                required
                value={triadParticipantId}
                onChange={(e) => setTriadParticipantId(e.target.value)}
                className="px-3 py-2 rounded-xl border border-amber-300 bg-white"
              >
                <option value="">Select unmatched participant…</option>
                {unmatched.map((u) => (
                  <option key={u.id} value={u.id}>
                    {u.participant_code} · {u.preferred_name}
                  </option>
                ))}
              </select>
              <select
                required
                value={triadMatchId}
                onChange={(e) => setTriadMatchId(e.target.value)}
                className="px-3 py-2 rounded-xl border border-amber-300 bg-white"
              >
                <option value="">Approve into table (group of 3)…</option>
                {matches
                  .filter((m) => (m.members?.length || 0) < 3)
                  .map((m) => (
                    <option key={m.id} value={m.id}>
                      {m.table_label || `Table ${m.table_number}`} ({m.members?.map((x) => x.participant_code).join(' & ')})
                    </option>
                  ))}
              </select>
              <button type="submit" className="bg-amber-900 text-white font-semibold rounded-xl px-4 py-2">
                Approve Group of 3
              </button>
            </form>
          )}
        </div>
      )}

      {/* Matches List */}
      <div className="bg-cream-50 border border-cream-300 rounded-3xl overflow-x-auto shadow-card">
        <table className="w-full text-left text-xs">
          <thead className="bg-cream-200/70 text-teal-deep uppercase tracking-wider">
            <tr>
              <th className="px-4 py-3">Table</th>
              <th className="px-4 py-3">Participants</th>
              <th className="px-4 py-3">Internal Score</th>
              <th className="px-4 py-3">Shared Explanation</th>
              <th className="px-4 py-3 text-right">Breakdown</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-cream-200">
            {(previewMatches || matches).map((m, idx) => (
              <tr key={m.id || idx} className="hover:bg-white/60">
                <td className="px-4 py-3 font-bold text-teal-deep">
                  {m.table_label || `Table ${m.table_number}`}
                </td>
                <td className="px-4 py-3 font-medium">
                  {(m.members || []).map((mem) => `${mem.participant_code} (${mem.preferred_name})`).join(' ↔ ') ||
                    `${(m as unknown as { member_ids?: string[] }).member_ids?.length || 2} participants`}
                </td>
                <td className="px-4 py-3 font-bold text-aiesec-blue">{m.compatibility_score}%</td>
                <td className="px-4 py-3 text-teal-deep/80 max-w-md">{m.explanation_template}</td>
                <td className="px-4 py-3 text-right">
                  <button
                    type="button"
                    onClick={() => setInspectedMatch(m)}
                    className="inline-flex items-center gap-1 text-teal-deep font-semibold hover:underline"
                  >
                    <RefreshCw className="w-3 h-3" /> Inspect
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {inspectedMatch && (
        <div className="bg-cream-50 border-2 border-teal-deep/20 rounded-3xl p-6 space-y-2 text-xs">
          <div className="flex justify-between items-center">
            <h3 className="font-serif text-lg font-semibold text-teal-deep">
              Compatibility Breakdown — {inspectedMatch.table_label || `Table ${inspectedMatch.table_number}`} ({inspectedMatch.compatibility_score}%)
            </h3>
            <button type="button" onClick={() => setInspectedMatch(null)} className="underline font-semibold">
              Close
            </button>
          </div>
          <pre className="bg-white border border-cream-300 rounded-2xl p-4 overflow-x-auto text-[11px]">
            {JSON.stringify(inspectedMatch.score_breakdown, null, 2)}
          </pre>
        </div>
      )}
    </div>
  )
}
