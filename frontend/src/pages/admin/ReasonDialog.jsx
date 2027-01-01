import { useEffect, useId, useState } from 'react'
import { Button, Field, FormErrors, Modal, TextArea } from '../../components/ui'
import { errorMessage } from '../../utils/format'

/**
 * Every privileged write in the admin panel goes through here, because the server refuses
 * the action without a reason. The reason is what makes the trail readable months later,
 * so it is required in this form as well as on the backend rather than being optional.
 */
export function ReasonDialog({
  open,
  title,
  hint,
  label = 'Reason',
  placeholder = 'What this decision was based on…',
  confirmLabel = 'Confirm',
  tone = 'danger',
  rows = 3,
  children,
  onCancel,
  onSubmit,
}) {
  const [reason, setReason] = useState('')
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)
  const reasonId = useId()

  useEffect(() => {
    if (open) {
      setReason('')
      setError(null)
      setBusy(false)
    }
  }, [open])

  async function submit(event) {
    event.preventDefault()
    if (!reason.trim()) {
      setError({ message: 'A reason is required so the action is explained in the trail.' })
      return
    }
    setBusy(true)
    setError(null)
    try {
      await onSubmit(reason.trim())
    } catch (err) {
      setError({ message: errorMessage(err), errors: err.friendly?.errors || {} })
    } finally {
      setBusy(false)
    }
  }

  return (
    <Modal
      open={open}
      title={title}
      onClose={onCancel}
      footer={
        <>
          <Button variant="secondary" onClick={onCancel} type="button">
            Cancel
          </Button>
          <Button variant={tone} onClick={submit} loading={busy} type="submit">
            {confirmLabel}
          </Button>
        </>
      }
    >
      <form onSubmit={submit} noValidate className="space-y-3">
        {error ? <FormErrors errors={error} /> : null}
        {hint ? (
          <p className="rounded-lg border border-forest-100 bg-cream-100/70 px-3 py-2 text-xs text-forest-600">
            {hint}
          </p>
        ) : null}
        {children}
        <Field label={label} htmlFor={reasonId} required>
          <TextArea
            id={reasonId}
            rows={rows}
            value={reason}
            onChange={(e) => setReason(e.target.value)}
            placeholder={placeholder}
            autoFocus
          />
        </Field>
        <p className="text-xs text-forest-400">
          Recorded with your username and today&rsquo;s time in the security &amp; audit log.
        </p>
      </form>
    </Modal>
  )
}

export default ReasonDialog
