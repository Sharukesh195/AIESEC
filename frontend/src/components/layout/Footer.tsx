import { Link } from 'react-router-dom'
import { Coffee } from 'lucide-react'

export function Footer() {
  return (
    <footer className="bg-teal-deep text-cream-100 mt-20 no-print">
      <div className="max-w-6xl mx-auto px-4 sm:px-6 py-12 grid gap-8 md:grid-cols-3">
        <div>
          <div className="flex items-center gap-2 mb-3">
            <Coffee className="w-5 h-5 text-coffee-light" />
            <span className="font-serif text-lg font-semibold">Beyond the Bio</span>
          </div>
          <p className="text-sm text-cream-200/80 leading-relaxed">
            An AIESEC social networking café experience crafted for friendship, cultural exchange, and personal growth.
            Not a dating event.
          </p>
        </div>

        <div>
          <h3 className="font-serif text-base font-semibold mb-3 text-cream-50">Experience</h3>
          <ul className="space-y-2 text-sm text-cream-200/80">
            <li><Link to="/#how-it-works" className="hover:text-white">How It Works</Link></li>
            <li><Link to="/auth" className="hover:text-white">Register &amp; Discover Profile</Link></li>
            <li><Link to="/dashboard" className="hover:text-white">Participant Dashboard</Link></li>
            <li><Link to="/feedback" className="hover:text-white">Post-Event Feedback</Link></li>
          </ul>
        </div>

        <div>
          <h3 className="font-serif text-base font-semibold mb-3 text-cream-50">Trust &amp; Privacy</h3>
          <ul className="space-y-2 text-sm text-cream-200/80">
            <li><Link to="/privacy" className="hover:text-white">Privacy Notice</Link></li>
            <li><Link to="/privacy#conduct" className="hover:text-white">Event Code of Conduct</Link></li>
            <li className="text-xs text-cream-200/60 pt-2">
              Mini-IPIP items sourced from the public-domain International Personality Item Pool (IPIP). Event archetypes are playful conversation guides, not psychological diagnoses.
            </li>
          </ul>
        </div>
      </div>
      <div className="border-t border-white/10 py-4 text-center text-xs text-cream-200/60">
        Beyond the Bio · Organised by AIESEC · Adults 18+ Social Networking Event
      </div>
    </footer>
  )
}
