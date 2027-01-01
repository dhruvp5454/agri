import { Link } from 'react-router-dom'
import { Compass } from 'lucide-react'

export default function NotFound() {
  return (
    <div className="grid min-h-[60vh] place-items-center text-center">
      <div>
        <span className="mx-auto mb-4 grid h-14 w-14 place-items-center rounded-full bg-forest-100 text-forest-600">
          <Compass size={26} aria-hidden="true" />
        </span>
        <h1 className="font-display text-3xl font-extrabold text-forest-900">Page not found</h1>
        <p className="mx-auto mt-2 max-w-md text-sm text-forest-500">
          The page you asked for is not part of AgriSathi.
        </p>
        <Link to="/" className="btn-primary mt-6 inline-flex">
          Back to safety
        </Link>
      </div>
    </div>
  )
}
