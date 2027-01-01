import { useEffect, useMemo, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  AlertTriangle,
  FileText,
  Inbox,
  Paperclip,
  RefreshCw,
  Trash2,
  Upload,
} from 'lucide-react'
import { insurance } from '../../services/insurance'
import { useApi } from '../../hooks/useApi'
import { useList } from '../../hooks/useList'
import { useToast } from '../../context/ToastContext'
import {
  Badge,
  Button,
  Card,
  ConfirmDialog,
  EmptyState,
  ErrorState,
  Field,
  LinkButton,
  Loading,
  PageHeader,
  Pagination,
  Select,
  StatCard,
  Table,
  TextInput,
} from '../../components/ui'
import { dateTime, errorMessage, fieldErrors, num, relativeTime } from '../../utils/format'

function actionMessage(err) {
  const fe = fieldErrors(err)
  const first = (k) => (Array.isArray(fe[k]) ? fe[k][0] : fe[k])
  return first('file') || first('claim') || errorMessage(err, 'That could not be completed.')
}

export default function InsuranceDocuments() {
  const toast = useToast()
  const fileRef = useRef(null)

  const [claimId, setClaimId] = useState('')
  const [label, setLabel] = useState('')
  const [busy, setBusy] = useState(false)
  const [actionError, setActionError] = useState(null)
  const [confirm, setConfirm] = useState(null) // document row

  const list = useList(
    ({ page, page_size, ...f }) => insurance.listAllDocuments({ page, page_size, claim: f.claim || undefined }),
    { pageSize: 15, initialFilters: {} },
  )

  const claimsRes = useApi(() => insurance.listClaims({ page_size: 100 }), [])
  // Only claims the server still allows evidence on are offered for upload (a withdrawn or
  // closed claim is finished — can_add_document is false there).
  const uploadOptions = useMemo(
    () => (claimsRes.data?.results ?? []).filter((c) => c.can_add_document).map((c) => ({ value: c.id, label: `Claim #${c.id} — ${c.loss_type_display}` })),
    [claimsRes.data],
  )
  const filterOptions = useMemo(
    () => (claimsRes.data?.results ?? []).map((c) => ({ value: c.id, label: `Claim #${c.id} — ${c.loss_type_display}` })),
    [claimsRes.data],
  )

  useEffect(() => {
    if (uploadOptions.length && !uploadOptions.some((o) => String(o.value) === claimId)) {
      setClaimId(uploadOptions[0] ? String(uploadOptions[0].value) : '')
    }
  }, [uploadOptions, claimId])

  async function upload(event) {
    event.preventDefault()
    const file = fileRef.current?.files?.[0]
    if (!claimId) {
      setActionError({ message: 'Choose a claim to attach this to.' })
      return
    }
    if (!file) {
      setActionError({ message: 'Choose a file to upload.' })
      return
    }
    setBusy(true)
    setActionError(null)
    try {
      await insurance.uploadDocument(Number(claimId), { file, label: label.trim() })
      toast.success(`Evidence attached to claim #${claimId}.`)
      setLabel('')
      if (fileRef.current) fileRef.current.value = ''
      list.reload()
      claimsRes.reload()
    } catch (err) {
      setActionError({ message: actionMessage(err) })
      toast.error(actionMessage(err))
    } finally {
      setBusy(false)
    }
  }

  async function remove(doc) {
    setBusy(true)
    setActionError(null)
    try {
      await insurance.deleteDocument(doc.id)
      toast.success('Evidence removed.')
      list.reload()
    } catch (err) {
      setActionError({ message: actionMessage(err) })
      toast.error(actionMessage(err))
    } finally {
      setBusy(false)
      setConfirm(null)
    }
  }

  return (
    <div>
      <PageHeader
        title="Claim Evidence"
        description="Photos, scans and PDFs attached to your crop-insurance claims. The insurer works from this evidence; AgriSathi only stores it against the claim — it never judges whether a loss is covered."
        breadcrumbs={[{ label: 'Home', to: '/dashboard' }, { label: 'Crop Insurance', to: '/insurance' }, { label: 'Claims', to: '/insurance/claims' }, { label: 'Evidence' }]}
        actions={
          <span className="flex flex-wrap gap-2">
            <LinkButton to="/insurance" variant="secondary" icon={FileText}>Policies</LinkButton>
            <LinkButton to="/insurance/claims" variant="ghost" icon={Paperclip}>Claims</LinkButton>
          </span>
        }
      />

      <div className="mb-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard label="Evidence on this list" value={list.loading ? '…' : num(list.count, 0)} icon={Paperclip} />
        <StatCard label="Claims you can still add to" value={claimsRes.loading ? '…' : num(uploadOptions.length, 0)} icon={Upload} tone="harvest" />
      </div>

      {actionError ? <div className="mb-4"><ErrorState compact error={actionError} onRetry={() => setActionError(null)} /></div> : null}

      <div className="mb-6 grid gap-6 lg:grid-cols-3">
        <Card title="Attach evidence" subtitle="Choose a claim, pick a file (under 10 MB), then upload" className="lg:col-span-1">
          {claimsRes.loading ? (
            <Loading label="Loading your claims…" rows={2} />
          ) : claimsRes.error ? (
            <ErrorState error={claimsRes.error} onRetry={claimsRes.reload} />
          ) : uploadOptions.length === 0 ? (
            <EmptyState
              icon={Inbox}
              title="No claim accepts evidence right now"
              message="Evidence can be attached to a draft, submitted, under-review, settled or declined claim. A withdrawn or closed claim is finished."
              action={<Link to="/insurance/claims" className="btn-secondary">Open claims</Link>}
            />
          ) : (
            <form className="grid gap-3" onSubmit={upload} noValidate>
              <Field label="Claim" htmlFor="doc-claim" required>
                <Select id="doc-claim" value={claimId} options={uploadOptions} onChange={(e) => setClaimId(e.target.value)} />
              </Field>
              <Field label="File" htmlFor="doc-file" required hint="A photo, scan or PDF. The stored file is kept private — it is not given out as a public link.">
                <input id="doc-file" type="file" ref={fileRef} className="input" />
              </Field>
              <Field label="Label (optional)" htmlFor="doc-label">
                <TextInput id="doc-label" value={label} onChange={(e) => setLabel(e.target.value)} placeholder="e.g. hail damage, north field" />
              </Field>
              <div>
                <Button type="submit" icon={Upload} loading={busy}>Upload evidence</Button>
              </div>
            </form>
          )}
        </Card>

        <Card
          title="Every document"
          subtitle="Oldest first across your claims"
          className="lg:col-span-2"
          action={<Button variant="ghost" icon={RefreshCw} onClick={list.reload} loading={list.loading}>Refresh</Button>}
        >
          <div className="mb-4">
            <Field label="Filter by claim" htmlFor="doc-f-claim">
              <Select id="doc-f-claim" value={list.filters.claim || ''} placeholder="All claims" options={filterOptions} onChange={(e) => list.setFilter('claim', e.target.value)} />
            </Field>
          </div>

          {list.loading ? (
            <Loading label="Loading evidence…" />
          ) : list.error ? (
            <ErrorState error={list.error} onRetry={list.reload} />
          ) : list.rows.length === 0 ? (
            <EmptyState
              icon={Paperclip}
              title={list.filters.claim ? 'No evidence on that claim yet' : 'No evidence recorded'}
              message="Attach photos or scans to a claim and they appear here. Only the account that uploaded a file, or an administrator, can remove it."
            />
          ) : (
            <>
              <Table
                columns={[
                  { key: 'claim_label', header: 'Claim', render: (d) => <span className="text-sm text-forest-800">{d.claim_label}</span> },
                  {
                    key: 'label',
                    header: 'Document',
                    render: (d) => (
                      <div className="min-w-0">
                        <p className="truncate font-medium text-forest-900">{d.label || d.file_name || '—'}</p>
                        <p className="text-xs text-forest-500">
                          {d.file_name}
                          {d.file_size != null ? ` · ${num(d.file_size / 1024, 0)} KB` : ''}
                        </p>
                      </div>
                    ),
                  },
                  { key: 'uploaded_by_name', header: 'Uploaded by', render: (d) => d.uploaded_by_name || <span className="text-forest-400">system</span> },
                  { key: 'uploaded_at', header: 'Uploaded', render: (d) => <span title={dateTime(d.uploaded_at)}>{relativeTime(d.uploaded_at)}</span> },
                ]}
                rows={list.rows}
                actions={(d) =>
                  d.can_delete ? (
                    <span className="inline-flex justify-end">
                      <Button variant="danger" icon={Trash2} onClick={() => setConfirm(d)}>Delete</Button>
                    </span>
                  ) : (
                    <Badge tone="neutral">Uploader only</Badge>
                  )
                }
              />
              <Pagination page={list.page} next={list.next} previous={list.previous} onPage={list.setPage} count={list.count} />
            </>
          )}
        </Card>
      </div>

      <p className="mt-2 flex items-center gap-2 text-xs leading-relaxed text-forest-500">
        <AlertTriangle size={13} aria-hidden="true" />
        Files are stored privately against the claim; AgriSathi does not host a public link and does not verify a document is genuine. Uploading evidence is not itself a claim — the claim and its status live on the Claims page.
      </p>

      <ConfirmDialog
        open={Boolean(confirm)}
        title={confirm ? `Remove “${confirm.label || confirm.file_name}”?` : ''}
        message="This deletes the evidence file and logs its removal on the claim’s history. The claim itself is untouched. This cannot be undone."
        confirmLabel="Remove file"
        loading={busy}
        onConfirm={() => confirm && remove(confirm)}
        onCancel={() => setConfirm(null)}
      />
    </div>
  )
}
