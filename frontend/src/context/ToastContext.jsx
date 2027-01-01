import { createContext, useCallback, useContext, useMemo, useState } from 'react'
import { CheckCircle2, AlertTriangle, Info, X } from 'lucide-react'

const ToastContext = createContext(null)
let nextId = 0

const TONES = {
  success: { icon: CheckCircle2, cls: 'border-forest-200 bg-white text-forest-800', iconCls: 'text-forest-600' },
  error: { icon: AlertTriangle, cls: 'border-red-200 bg-white text-red-800', iconCls: 'text-red-600' },
  info: { icon: Info, cls: 'border-cream-300 bg-white text-forest-800', iconCls: 'text-harvest-600' },
}

export function ToastProvider({ children }) {
  const [toasts, setToasts] = useState([])

  const dismiss = useCallback((id) => setToasts((t) => t.filter((x) => x.id !== id)), [])

  const push = useCallback(
    (message, tone = 'success', ttl = 4500) => {
      const id = ++nextId
      setToasts((t) => [...t, { id, message, tone }])
      if (ttl) setTimeout(() => dismiss(id), ttl)
      return id
    },
    [dismiss],
  )

  const value = useMemo(
    () => ({
      toast: push,
      success: (m) => push(m, 'success'),
      error: (m) => push(m, 'error', 7000),
      info: (m) => push(m, 'info'),
    }),
    [push],
  )

  return (
    <ToastContext.Provider value={value}>
      {children}
      <div className="pointer-events-none fixed bottom-4 right-4 z-50 flex w-[min(22rem,90vw)] flex-col gap-2">
        {toasts.map(({ id, message, tone }) => {
          const { icon: Icon, cls, iconCls } = TONES[tone] || TONES.info
          return (
            <div
              key={id}
              role="status"
              aria-live="polite"
              className={`pointer-events-auto flex items-start gap-3 rounded-xl border px-4 py-3 text-sm shadow-pop ${cls}`}
            >
              <Icon size={18} className={`mt-0.5 shrink-0 ${iconCls}`} aria-hidden="true" />
              <p className="flex-1">{message}</p>
              <button
                type="button"
                onClick={() => dismiss(id)}
                aria-label="Dismiss notification"
                className="rounded p-0.5 text-forest-400 hover:text-forest-700"
              >
                <X size={16} />
              </button>
            </div>
          )
        })}
      </div>
    </ToastContext.Provider>
  )
}

export function useToast() {
  const ctx = useContext(ToastContext)
  if (!ctx) throw new Error('useToast must be used inside ToastProvider')
  return ctx
}
