import { Navigate, useLocation, useNavigate } from 'react-router-dom'
import { Loader2 } from 'lucide-react'
import { useAuth } from '../context/AuthContext'

export default function ProtectedRoute({ children }) {
  const { status, isAuthenticated } = useAuth()
  const location = useLocation()

  if (status === 'loading') {
    return (
      <div className="grid min-h-screen place-items-center bg-cream-50">
        <div className="flex items-center gap-2 text-sm font-medium text-forest-600" role="status">
          <Loader2 size={18} className="animate-spin" aria-hidden="true" /> Loading your farm…
        </div>
      </div>
    )
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" replace state={{ from: location.pathname + location.search }} />
  }

  return children
}

export function PublicOnlyRoute({ children }) {
  const { isAuthenticated, status } = useAuth()
  if (status === 'loading') return null
  if (isAuthenticated) return <Navigate to="/dashboard" replace />
  return children
}

/**
 * Client-side half of the workspace gate. Django already answers 403 for these
 * endpoints; this only stops the app from rendering a page whose API calls must fail.
 * `role` accepts one workspace or a list when several of them may open the same page.
 */
export function WorkspaceRoute({ role, children }) {
  const { hasWorkspace, workspaces, switchWorkspace, activeWorkspace } = useAuth()
  const navigate = useNavigate()
  const needed = Array.isArray(role) ? role : [role]

  if (needed.some(hasWorkspace)) return children

  const fallback = workspaces[0]

  return (
    <div className="mx-auto max-w-lg rounded-2xl border border-forest-100 bg-white p-6 shadow-card">
      <h1 className="font-display text-lg font-bold text-forest-900">This workspace is not on your account</h1>
      <p className="mt-2 text-sm text-forest-600">
        AgriSathi granted you {workspaces.length ? workspaces.join(', ') : 'no workspaces'}, so this
        section stays closed. The server enforces the same rule - the underlying API returns HTTP 403
        even if the page were opened directly.
      </p>
      {fallback && fallback !== activeWorkspace && (
        <button
          type="button"
          className="btn-primary mt-4"
          onClick={async () => {
            await switchWorkspace(fallback)
            navigate('/dashboard')
          }}
        >
          Go to the {fallback} workspace
        </button>
      )}
    </div>
  )
}
