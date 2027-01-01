import { useMemo, useState } from 'react'
import { Download, FileText, RefreshCw, Sheet } from 'lucide-react'
import { farms, reports } from '../services'
import { useApi } from '../hooks/useApi'
import { useToast } from '../context/ToastContext'
import {
  Badge,
  Button,
  Card,
  EmptyState,
  ErrorState,
  Field,
  Loading,
  PageHeader,
  Select,
  Table,
  TextInput,
} from '../components/ui'
import { dateOnly, dateTime, errorMessage, num, toDateInputValue } from '../utils/format'

// Each entry maps a UI choice to the real backend report endpoint slug
// (see backend/reports/urls.py) and the audit report_type stored on a run.
const REPORT_TYPES = [
  {
    slug: 'farm-summary',
    reportType: 'farm_summary',
    label: 'Farm Summary',
    description: 'Every farm with area, total crops and active crop counts.',
    usesFarm: false,
  },
  {
    slug: 'financial',
    reportType: 'financial',
    label: 'Financial Ledger',
    description: 'Full transaction ledger for the period with income / expense / net totals.',
    usesFarm: true,
  },
  {
    slug: 'crop-performance',
    reportType: 'crop_performance',
    label: 'Crop Performance',
    description: 'Per-crop income, expense, net and a return-on-expense margin note.',
    usesFarm: false,
  },
]

const REPORT_TYPE_TO_SLUG = REPORT_TYPES.reduce((acc, r) => ({ ...acc, [r.reportType]: r.slug }), {})

// The report list endpoint can return an error as a Blob (responseType: 'blob').
// Try to read a real DRF message out of it, otherwise fall back to a generic note.
async function resolveError(err) {
  const data = err?.response?.data
  if (data instanceof Blob) {
    try {
      const text = await data.text()
      const parsed = JSON.parse(text)
      return parsed?.error?.message || parsed?.detail || err?.friendly?.message || 'The report could not be generated.'
    } catch {
      return 'The report could not be generated.'
    }
  }
  return errorMessage(err)
}

function periodFor(params = {}) {
  const from = params.date_from
  const to = params.date_to
  if (!from && !to) return 'All time'
  return `${from ? dateOnly(from) : 'Beginning'} → ${to ? dateOnly(to) : 'Today'}`
}

export default function Reports() {
  const toast = useToast()
  const [typeSlug, setTypeSlug] = useState(REPORT_TYPES[0].slug)
  const [dateFrom, setDateFrom] = useState('')
  const [dateTo, setDateTo] = useState('')
  const [farmFilter, setFarmFilter] = useState('')
  const [downloading, setDownloading] = useState(null) // `${slug}:${format}`
  const [historyType, setHistoryType] = useState('')

  const farmsRes = useApi(() => farms.list({ page_size: 100 }), [])
  const farmOptions = farmsRes.data?.results ?? []

  const selected = useMemo(() => REPORT_TYPES.find((r) => r.slug === typeSlug) || REPORT_TYPES[0], [typeSlug])

  const historyParams = useMemo(() => ({ report_type: historyType || undefined, page_size: 25 }), [historyType])
  const historyRes = useApi(() => reports.list(historyParams), [historyParams])
  const historyRows = historyRes.data?.results ?? []

  async function download(slug, format, opts = {}) {
    const key = `${slug}:${format}`
    setDownloading(key)
    try {
      const cfg = REPORT_TYPES.find((r) => r.slug === slug)
      const blob = await reports.download(slug, {
        format,
        date_from: opts.dateFrom || undefined,
        date_to: opts.dateTo || undefined,
        farm: cfg?.usesFarm ? opts.farm || undefined : undefined,
      })
      reports.triggerDownload(blob, `agrisathi_${slug}.${format}`)
      toast.success(`${cfg?.label || slug} ${format.toUpperCase()} downloaded.`)
      historyRes.reload()
    } catch (err) {
      toast.error(await resolveError(err))
    } finally {
      setDownloading(null)
    }
  }

  function downloadCurrent(format) {
    return download(selected.slug, format, { dateFrom, dateTo, farm: farmFilter })
  }

  function redownload(run, format) {
    const slug = REPORT_TYPE_TO_SLUG[run.report_type]
    if (!slug) {
      toast.error('This report type can no longer be generated.')
      return
    }
    return download(slug, format, {
      dateFrom: run.params?.date_from || '',
      dateTo: run.params?.date_to || '',
      farm: run.params?.farm || '',
    })
  }

  return (
    <div>
      <PageHeader
        title="Reports"
        description="Generate farm, finance and crop reports as CSV or PDF. Every export is built live from your own data and logged in your history."
        breadcrumbs={[{ label: 'Farm', to: '/dashboard' }, { label: 'Reports' }]}
        actions={
          <Button variant="secondary" icon={RefreshCw} onClick={historyRes.reload}>
            Refresh history
          </Button>
        }
      />

      <Card title="Generate a report" className="mb-6">
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <Field label="Report type" htmlFor="report_type" className="lg:col-span-3">
            <Select
              id="report_type"
              value={typeSlug}
              onChange={(e) => setTypeSlug(e.target.value)}
              options={REPORT_TYPES.map((r) => ({ value: r.slug, label: r.label }))}
            />
          </Field>
          <p className="lg:col-span-3 -mt-2 text-sm text-forest-500">{selected.description}</p>
          <Field label="From date" htmlFor="date_from" hint="Leave blank to include everything from the start.">
            <TextInput id="date_from" type="date" value={dateFrom} onChange={(e) => setDateFrom(toDateInputValue(e.target.value))} />
          </Field>
          <Field label="To date" htmlFor="date_to" hint="Leave blank to include up to today.">
            <TextInput id="date_to" type="date" value={dateTo} onChange={(e) => setDateTo(toDateInputValue(e.target.value))} />
          </Field>
          <Field
            label="Farm"
            htmlFor="farm_filter"
            hint={selected.usesFarm ? 'Limits the Financial Ledger to one farm.' : 'Farm filter applies only to the Financial Ledger report.'}
          >
            <Select
              id="farm_filter"
              value={farmFilter}
              onChange={(e) => setFarmFilter(e.target.value)}
              placeholder="All farms"
              disabled={!selected.usesFarm}
              options={farmOptions.map((f) => ({ value: String(f.id), label: f.name }))}
            />
          </Field>
        </div>

        <div className="mt-5 flex flex-wrap gap-2">
          <Button icon={Sheet} loading={downloading === `${selected.slug}:csv`} onClick={() => downloadCurrent('csv')}>
            Download CSV
          </Button>
          <Button variant="secondary" icon={FileText} loading={downloading === `${selected.slug}:pdf`} onClick={() => downloadCurrent('pdf')}>
            Download PDF
          </Button>
        </div>
      </Card>

      <Card
        title="Report history"
        subtitle="Your recent report runs, newest first."
        action={
          <Field label="Report type" className="mb-0">
            <Select
              value={historyType}
              onChange={(e) => setHistoryType(e.target.value)}
              placeholder="All reports"
              options={REPORT_TYPES.map((r) => ({ value: r.reportType, label: r.label }))}
            />
          </Field>
        }
      >
        {historyRes.loading ? (
          <Loading label="Loading report history…" />
        ) : historyRes.error ? (
          <ErrorState error={historyRes.error} onRetry={historyRes.reload} />
        ) : historyRows.length === 0 ? (
          <EmptyState
            icon={Download}
            title="No reports generated yet"
            message="Use the form above to download your first report. Each generation is recorded here."
          />
        ) : (
          <Table
            columns={[
              {
                key: 'report_type',
                header: 'Report',
                render: (run) => (
                  <div>
                    <p className="font-semibold text-forest-900">{run.report_type_display || run.report_type}</p>
                    <p className="mt-0.5 text-xs text-forest-500">{periodFor(run.params)}</p>
                  </div>
                ),
              },
              { key: 'format', header: 'Format', render: (run) => <Badge tone="info">{(run.format || '').toUpperCase()}</Badge> },
              { key: 'row_count', header: 'Rows', align: 'right', render: (run) => num(run.row_count, 0) },
              { key: 'created_at', header: 'Generated', render: (run) => dateTime(run.created_at) },
            ]}
            rows={historyRows}
            actions={(run) => (
              <span className="inline-flex gap-2">
                <Button
                  variant="ghost"
                  icon={Sheet}
                  loading={downloading === `${REPORT_TYPE_TO_SLUG[run.report_type]}:csv`}
                  onClick={() => redownload(run, 'csv')}
                  disabled={!REPORT_TYPE_TO_SLUG[run.report_type]}
                >
                  CSV
                </Button>
                <Button
                  variant="ghost"
                  icon={FileText}
                  loading={downloading === `${REPORT_TYPE_TO_SLUG[run.report_type]}:pdf`}
                  onClick={() => redownload(run, 'pdf')}
                  disabled={!REPORT_TYPE_TO_SLUG[run.report_type]}
                >
                  PDF
                </Button>
              </span>
            )}
          />
        )}
      </Card>
    </div>
  )
}
