import { Link } from 'react-router-dom'
import { Sprout } from 'lucide-react'

export default function PublicFooter() {
  return (
    <footer className="border-t border-forest-200/80 bg-forest-50/60 py-6 text-center text-xs text-forest-600 dark:border-forest-800 dark:bg-forest-950 dark:text-forest-400">
      <div className="mx-auto max-w-7xl px-4 space-y-2">
        <p className="leading-relaxed">
          © 2026 AgriSathi · Estimates are guidance only, not guarantees · Verified agronomic advice recommended.
        </p>
        <div className="flex flex-wrap items-center justify-center gap-4 text-xs font-semibold text-forest-700 dark:text-forest-300">
          <span>Quick links:</span>
          <Link to="/" className="hover:underline">Home</Link>
          <span>·</span>
          <Link to="/about" className="hover:underline">About</Link>
          <span>·</span>
          <Link to="/services" className="hover:underline">Services</Link>
          <span>·</span>
          <Link to="/contact" className="hover:underline">Contact</Link>
          <span>·</span>
          <Link to="/events" className="hover:underline">Events & Melas</Link>
          <span>·</span>
          <Link to="/subsidies" className="hover:underline">Subsidies Portal</Link>
          <span>·</span>
          <Link to="/login" className="hover:underline text-emerald-700 dark:text-emerald-400">Farmer Login</Link>
        </div>
      </div>
    </footer>
  )
}
