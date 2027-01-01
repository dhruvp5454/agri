import { useEffect, useMemo, useState } from 'react'
import { CloudRain, CloudSun, RefreshCw, Wind } from 'lucide-react'
import { farms, weather } from '../services'
import { useApi } from '../hooks/useApi'
import {
  Badge,
  Button,
  Card,
  EmptyState,
  ErrorState,
  Field,
  LinkButton,
  Loading,
  PageHeader,
  Select,
  Table,
} from '../components/ui'
import { dateOnly, dateTime, num, relativeTime } from '../utils/format'

function value(v, unit) {
  return v === null || v === undefined ? '—' : `${num(v, 1)}${unit ? ` ${unit}` : ''}`
}

export default function Weather() {
  const [farmId, setFarmId] = useState('')

  const farmsRes = useApi(() => farms.list({ page_size: 100 }), [])
  const farmOptions = useMemo(
    () => (farmsRes.data?.results ?? []).map((f) => ({ value: String(f.id), label: f.name, farm: f })),
    [farmsRes.data],
  )

  // Default to the first farm that has coordinates (weather needs them), else the first farm.
  useEffect(() => {
    if (farmId || farmOptions.length === 0) return
    const withCoords = farmOptions.find((o) => o.farm.latitude != null && o.farm.longitude != null)
    const chosen = withCoords || farmOptions[0]
    setFarmId(chosen.value)
  }, [farmOptions, farmId])

  const selected = farmOptions.find((o) => o.value === farmId) || null
  const fetchable = Boolean(farmId && selected && selected.farm.latitude != null && selected.farm.longitude != null)

  const currentRes = useApi(() => weather.current(farmId), [farmId], { skip: !fetchable })
  const forecastRes = useApi(() => weather.forecast(farmId), [farmId], { skip: !fetchable })

  const payload = currentRes.data || forecastRes.data
  const current = forecastRes.data?.current ?? currentRes.data?.current
  const daily = Array.isArray(forecastRes.data?.daily) ? forecastRes.data.daily : []

  function retryBoth() {
    currentRes.reload()
    forecastRes.reload()
  }

  return (
    <div>
      <PageHeader
        title="Weather"
        description="Current conditions and multi-day forecast for your farm, from the latest cached provider reading."
        breadcrumbs={[{ label: 'Farm', to: '/dashboard' }, { label: 'Weather' }]}
        actions={
          <Button variant="secondary" icon={RefreshCw} onClick={retryBoth} disabled={!farmId}>
            Refresh
          </Button>
        }
      />

      <Card title="Choose a farm" className="mb-6">
        {farmsRes.loading ? (
          <Loading label="Loading your farms…" rows={1} />
        ) : farmsRes.error ? (
          <ErrorState error={farmsRes.error} onRetry={farmsRes.reload} />
        ) : farmOptions.length === 0 ? (
          <EmptyState
            icon={CloudSun}
            title="No farms yet"
            message="Weather is fetched per farm location. Add a farm (ideally with latitude/longitude) to see conditions here."
            action={
              <LinkButton to="/farms">
                Go to My Farms
              </LinkButton>
            }
          />
        ) : (
          <>
            <div className="max-w-sm">
              <Field label="Farm" htmlFor="farm" hint="Farms without saved coordinates cannot show weather — add latitude/longitude on the farm record.">
                <Select
                  id="farm"
                  value={farmId}
                  onChange={(e) => setFarmId(e.target.value)}
                  options={farmOptions.map((o) => ({
                    value: o.value,
                    label:
                      o.farm.latitude != null && o.farm.longitude != null
                        ? o.label
                        : `${o.label} (no coordinates)`,
                  }))}
                />
              </Field>
            </div>
            {selected && selected.farm.latitude == null && (
              <p className="mt-2 text-sm font-medium text-harvest-600">
                {selected.farm.name} has no latitude/longitude saved, so weather cannot be fetched
                for it. Add coordinates in the farm record.
              </p>
            )}
          </>
        )}
      </Card>

      {farmId && selected && selected.farm.latitude != null && (
        <>
          <Card
            title="Current conditions"
            subtitle={
              payload
                ? `Updated ${relativeTime(payload.fetched_at)} · fetched ${dateTime(payload.fetched_at)}${
                    payload.from_cache ? ` · cached (up to ${payload.cache_minutes} min old)` : ' · fresh from provider'
                  }`
                : undefined
            }
            className="mb-6"
          >
            {currentRes.loading || forecastRes.loading ? (
              <Loading label="Loading weather…" rows={2} />
            ) : currentRes.error || forecastRes.error ? (
              <ErrorState error={currentRes.error || forecastRes.error} onRetry={retryBoth} />
            ) : current ? (
              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
                <div className="rounded-xl2 bg-forest-50 p-4">
                  <p className="text-xs font-semibold uppercase tracking-wide text-forest-500">Conditions</p>
                  <p className="mt-1 text-lg font-bold text-forest-900">{current.weather_text || '—'}</p>
                  <p className="mt-0.5 text-xs text-forest-500">
                    {payload?.farm_name} · {num(payload?.latitude, 4)}°, {num(payload?.longitude, 4)}°
                  </p>
                </div>
                <div className="rounded-xl2 bg-forest-50 p-4">
                  <p className="flex items-center gap-1 text-xs font-semibold uppercase tracking-wide text-forest-500">
                    <CloudSun size={14} aria-hidden="true" /> Temperature
                  </p>
                  <p className="mt-1 text-lg font-bold text-forest-900">{value(current.temp_c, '°C')}</p>
                </div>
                <div className="rounded-xl2 bg-forest-50 p-4">
                  <p className="text-xs font-semibold uppercase tracking-wide text-forest-500">Humidity</p>
                  <p className="mt-1 text-lg font-bold text-forest-900">{value(current.humidity_pct, '%')}</p>
                </div>
                <div className="rounded-xl2 bg-forest-50 p-4">
                  <p className="flex items-center gap-1 text-xs font-semibold uppercase tracking-wide text-forest-500">
                    <CloudRain size={14} aria-hidden="true" /> Rain now
                  </p>
                  <p className="mt-1 text-lg font-bold text-forest-900">{value(current.precip_mm, 'mm')}</p>
                </div>
                <div className="rounded-xl2 bg-forest-50 p-4">
                  <p className="flex items-center gap-1 text-xs font-semibold uppercase tracking-wide text-forest-500">
                    <Wind size={14} aria-hidden="true" /> Wind
                  </p>
                  <p className="mt-1 text-lg font-bold text-forest-900">{value(current.wind_kmh, 'km/h')}</p>
                </div>
              </div>
            ) : payload ? (
              <p className="text-sm text-forest-500">
                The provider returned no current-conditions block for this reading. Nothing is invented — try refreshing.
              </p>
            ) : null}
          </Card>

          <Card
            title="Multi-day forecast"
            subtitle="Model forecast, not measured observations — plan, but verify critical operations in the field."
          >
            {forecastRes.loading ? (
              <Loading label="Loading forecast…" rows={3} />
            ) : forecastRes.error ? (
              <ErrorState error={forecastRes.error} onRetry={forecastRes.reload} />
            ) : daily.length === 0 ? (
              <EmptyState
                icon={CloudSun}
                title="No forecast days returned"
                message="The provider response contained no daily entries. Try refreshing; if it persists, weather is unavailable right now."
                action={
                  <Button variant="secondary" icon={RefreshCw} onClick={forecastRes.reload}>
                    Retry
                  </Button>
                }
              />
            ) : (
              <>
                <Table
                  columns={[
                    { key: 'date', header: 'Date', render: (d) => dateOnly(d.date) },
                    { key: 'weather_text', header: 'Conditions', render: (d) => d.weather_text || '—' },
                    {
                      key: 'temp',
                      header: 'High / Low',
                      align: 'right',
                      render: (d) => `${value(d.temp_max_c, '°C')} / ${value(d.temp_min_c, '°C')}`,
                    },
                    { key: 'precip_mm', header: 'Rain (mm)', align: 'right', render: (d) => value(d.precip_mm) },
                  ]}
                  rows={daily}
                  rowKey={(d, i) => d.date || i}
                />
                <div className="mt-3 flex flex-wrap items-center gap-2">
                  <Badge tone="neutral">
                    Source: {forecastRes.data?.source || 'forecast-model (not an official emergency warning)'}
                  </Badge>
                  <span className="text-xs text-forest-500">
                    Units: °C temperature, mm rain, km/h wind.
                  </span>
                </div>
              </>
            )}
          </Card>
        </>
      )}
    </div>
  )
}
