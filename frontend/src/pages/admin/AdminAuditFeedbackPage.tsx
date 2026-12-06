import { useEffect, useState } from 'react'
import { Trash2 } from 'lucide-react'
import { apiRequest } from '../../lib/api'
import { useAuth } from '../../context/AuthContext'

interface FeedbackSummary {
  count: number
  averages: { comfort: number; conversation_quality: number; shared_interests_relevance: number }
  meaningful_connection_rate: number
  would_attend_again_rate: number
  favourite_rounds: Array<{ name: string; count: number }>
  suggestions: string[]
}

interface AuditLog {
  id: string
  action: string
  target_type: string
  target_id: string | null
  metadata: Record<string, unknown>
  created_at: string
}

export function AdminAuditFeedbackPage() {
  const { token } = useAuth()
  const [feedback, setFeedback] = useState<FeedbackSummary | null>(null)
  const [logs, setLogs] = useState<AuditLog[]>([])
  const [purgeMsg, setPurgeMsg] = useState<string | null>(null)

  useEffect(() => {
    if (!token) return
    apiRequest<FeedbackSummary>('/api/admin/feedback', {}, token).then(setFeedback)
    apiRequest<AuditLog[]>('/api/admin/audit-logs', {}, token).then(setLogs)
  }, [token])

  const runPurge = async () => {
    const res = await apiRequest<{ purged_count: number }>('/api/admin/privacy/purge-expired', { method: 'POST' }, token)
    setPurgeMsg(`Purged ${res.purged_count} expired raw personality response record(s).`)
    apiRequest<AuditLog[]>('/api/admin/audit-logs', {}, token).then(setLogs)
  }

  return (
    <div className="space-y-8">
      {/* Feedback Summary */}
      {feedback && (
        <div className="bg-cream-50 border border-cream-300 rounded-3xl p-6 space-y-4">
          <h2 className="font-serif text-2xl font-semibold text-teal-deep">
            Aggregate Post-Event Feedback ({feedback.count} responses)
          </h2>
          <div className="grid grid-cols-2 sm:grid-cols-5 gap-3 text-center">
            <div className="bg-white rounded-2xl p-4 border border-cream-300">
              <p className="text-[11px] font-semibold text-teal-deep/70">Comfort</p>
              <p className="font-serif text-2xl font-semibold">{feedback.averages.comfort} / 5</p>
            </div>
            <div className="bg-white rounded-2xl p-4 border border-cream-300">
              <p className="text-[11px] font-semibold text-teal-deep/70">Quality</p>
              <p className="font-serif text-2xl font-semibold">{feedback.averages.conversation_quality} / 5</p>
            </div>
            <div className="bg-white rounded-2xl p-4 border border-cream-300">
              <p className="text-[11px] font-semibold text-teal-deep/70">Interest Match</p>
              <p className="font-serif text-2xl font-semibold">{feedback.averages.shared_interests_relevance} / 5</p>
            </div>
            <div className="bg-white rounded-2xl p-4 border border-cream-300">
              <p className="text-[11px] font-semibold text-teal-deep/70">Meaningful Connection</p>
              <p className="font-serif text-2xl font-semibold text-sage">{feedback.meaningful_connection_rate}%</p>
            </div>
            <div className="bg-white rounded-2xl p-4 border border-cream-300">
              <p className="text-[11px] font-semibold text-teal-deep/70">Attend Again</p>
              <p className="font-serif text-2xl font-semibold text-aiesec-blue">{feedback.would_attend_again_rate}%</p>
            </div>
          </div>

          {feedback.suggestions.length > 0 && (
            <div className="pt-2">
              <h3 className="text-xs font-bold uppercase tracking-wider text-coffee-dark mb-2">Participant Suggestions</h3>
              <ul className="space-y-1.5 text-xs text-teal-deep/85">
                {feedback.suggestions.map((s, idx) => (
                  <li key={idx} className="bg-white border border-cream-300 rounded-xl px-4 py-2.5">
                    “{s}”
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}

      {/* Data Retention Control */}
      <div className="bg-cream-50 border border-cream-300 rounded-3xl p-6 flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="font-serif text-xl font-semibold text-teal-deep">Data Retention Enforcement</h2>
          <p className="text-xs text-teal-deep/75">
            Clears raw Mini-IPIP item answers whose configured retention period (default 30 days) has elapsed.
          </p>
          {purgeMsg && <p className="text-xs font-semibold text-sage mt-1">{purgeMsg}</p>}
        </div>
        <button
          type="button"
          onClick={runPurge}
          className="inline-flex items-center gap-1.5 bg-teal-deep text-cream-50 text-xs font-semibold px-4 py-2.5 rounded-xl"
        >
          <Trash2 className="w-4 h-4" /> Purge Expired Raw Responses
        </button>
      </div>

      {/* Audit Log */}
      <div className="bg-cream-50 border border-cream-300 rounded-3xl overflow-x-auto shadow-card">
        <div className="px-6 py-4 border-b border-cream-200">
          <h2 className="font-serif text-xl font-semibold text-teal-deep">Administrative Audit Log</h2>
        </div>
        <table className="w-full text-left text-xs">
          <thead className="bg-cream-200/70 text-teal-deep uppercase">
            <tr>
              <th className="px-4 py-2.5">Timestamp</th>
              <th className="px-4 py-2.5">Action</th>
              <th className="px-4 py-2.5">Target</th>
              <th className="px-4 py-2.5">Metadata</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-cream-200">
            {logs.map((log) => (
              <tr key={log.id}>
                <td className="px-4 py-2.5 whitespace-nowrap text-teal-deep/75">
                  {new Date(log.created_at).toLocaleString()}
                </td>
                <td className="px-4 py-2.5 font-semibold">{log.action}</td>
                <td className="px-4 py-2.5">{log.target_type}</td>
                <td className="px-4 py-2.5 font-mono text-[11px]">{JSON.stringify(log.metadata)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
