import { useEffect, useState } from 'react'
import {
  ShieldAlert,
  UploadCloud,
  CheckCircle2,
  Clock,
  Sparkles,
  AlertTriangle,
  FileText,
  BadgeIndianRupee,
  Camera,
  Image as ImageIcon,
  Building2,
  Handshake,
  Check,
  ChevronRight,
  ArrowRight,
  HelpCircle,
  PhoneCall,
  X,
} from 'lucide-react'
import { intake } from '../../services'
import { normalizeError, resolveMediaUrl } from '../../services/api'
import { useAuth } from '../../context/AuthContext'
import { loadIntakeRefs, rememberIntakeRef } from '../../utils/intakeRefs'

const DAMAGE_CAUSES = [
  { id: 'heavy_rain', label: 'Unseasonal Heavy Rain / Cloudburst (बेमौसम भारी बारिश)', icon: '🌧️', govtScheme: 'SDRF Flood Assistance' },
  { id: 'hailstorm', label: 'Severe Hailstorm (ओलावृष्टि)', icon: '🧊', govtScheme: 'PMFBY 72h Local Calamity' },
  { id: 'flood', label: 'River Flood & Long Waterlogging (बाढ़ और जलभराव)', icon: '🌊', govtScheme: 'NDRF Disaster Fund' },
  { id: 'drought', label: 'Prolonged Drought & Heatwave (सूखा व अत्यधिक गर्मी)', icon: '☀️', govtScheme: 'Drought Input Subsidy' },
  { id: 'pest_outbreak', label: 'Severe Pest & Insect Attack (कीट प्रकोप - टिड्डी / इल्ली)', icon: '🐛', govtScheme: 'Crop Protection Contingency' },
  { id: 'disease_pandemic', label: 'Widespread Plant Blight / Fungus Disease (महामारी रोग)', icon: '🍂', govtScheme: 'KVK Emergency Agro Support' },
]

const RELIEF_STATUS_BADGE = {
  submitted: 'bg-blue-100 text-blue-800 border-blue-300 dark:bg-blue-950 dark:text-blue-200',
  survey_completed: 'bg-amber-100 text-amber-800 border-amber-300 dark:bg-amber-950 dark:text-amber-200',
  sanctioned: 'bg-teal-100 text-teal-800 border-teal-300 dark:bg-teal-950 dark:text-teal-200',
  disbursed: 'bg-emerald-100 text-emerald-800 border-emerald-300 dark:bg-emerald-950 dark:text-emerald-200',
}

function mapReliefRow(row) {
  return {
    id: row.reference_code,
    crop: row.crop_name,
    cause: row.damage_cause_label || row.damage_cause,
    affectedAcreage: `${row.damaged_acres} Acres (${row.damage_percentage}% loss)`,
    date: row.incident_date || (row.created_at ? new Date(row.created_at).toLocaleDateString('en-IN') : ''),
    status: row.status_label || row.status,
    statusColor: RELIEF_STATUS_BADGE[row.status] || RELIEF_STATUS_BADGE.submitted,
    step: row.step || 1,
    sanctionedRelief: `₹${Number(row.govt_compensation_estimate || 0).toLocaleString()} (SDRF Est.)`,
    privateAssistance: row.private_assistance || 'Emergency Seed & Agronomy Kit Queued',
    photos: row.photos || [],
  }
}

export default function DestroyedCropRelief() {
  const { user, isAuthenticated } = useAuth()
  const [activeTab, setActiveTab] = useState('report') // 'report' | 'tracker'

  // Form State
  const fullName = user ? `${user.first_name || ''} ${user.last_name || ''}`.trim() || user.username : ''
  const [farmerName, setFarmerName] = useState(fullName)
  const [phone, setPhone] = useState('')
  const [cropName, setCropName] = useState('Cotton (कपास)')
  const [totalAcres, setTotalAcres] = useState(4)
  const [damagedAcres, setDamagedAcres] = useState(3.5)
  const [selectedCause, setSelectedCause] = useState('hailstorm')
  const [damagePct, setDamagePct] = useState(85)
  const [incidentDate, setIncidentDate] = useState(() => new Date().toISOString().slice(0, 10))
  const [description, setDescription] = useState('')
  const [photoItems, setPhotoItems] = useState([]) // [{ file, previewUrl }]
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [submitError, setSubmitError] = useState('')
  const [reliefClaimSuccess, setReliefClaimSuccess] = useState(null)

  // Tracked claims loaded from Django DB
  const [claimsList, setClaimsList] = useState([])
  const [loadingClaims, setLoadingClaims] = useState(true)

  useEffect(() => {
    if (fullName && !farmerName) setFarmerName(fullName)
  }, [fullName, farmerName])

  useEffect(() => {
    let cancelled = false
    setLoadingClaims(true)
    intake.cropRelief
      .list(loadIntakeRefs('crop_relief'))
      .then((rows) => {
        if (!cancelled) setClaimsList(rows.map(mapReliefRow))
      })
      .catch(() => {
        if (!cancelled) setClaimsList([])
      })
      .finally(() => {
        if (!cancelled) setLoadingClaims(false)
      })
    return () => {
      cancelled = true
    }
  }, [isAuthenticated])

  // Calculated Loss & Relief
  const lossAssessment = {
    estimatedMarketValueLoss: Math.round(damagedAcres * 35000 * (damagePct / 100)),
    govtCompensationEstimate: Math.round(damagedAcres * 13500), // SDRF avg ~₹13,500 per acre
    insuranceClaimEstimate: Math.round(damagedAcres * 38000 * (damagePct / 100)),
  }

  const handlePhotoSelect = (e) => {
    const files = Array.from(e.target.files || [])
    if (!files.length) return
    const next = files.slice(0, Math.max(0, 6 - photoItems.length)).map((file) => ({
      file,
      previewUrl: URL.createObjectURL(file),
    }))
    setPhotoItems((prev) => [...prev, ...next])
    e.target.value = ''
  }

  const removePhoto = (index) => {
    setPhotoItems((prev) => {
      const target = prev[index]
      if (target?.previewUrl) URL.revokeObjectURL(target.previewUrl)
      return prev.filter((_, i) => i !== index)
    })
  }

  const handleFormSubmit = async (e) => {
    e.preventDefault()
    if (isSubmitting) return
    setIsSubmitting(true)
    setSubmitError('')

    const causeObj = DAMAGE_CAUSES.find((c) => c.id === selectedCause)
    try {
      const created = await intake.cropRelief.submit(
        {
          farmer_name: farmerName.trim(),
          phone: phone.trim(),
          crop_name: cropName.trim(),
          incident_date: incidentDate,
          damage_cause: selectedCause,
          damage_cause_label: causeObj?.label || 'Crop Disaster',
          total_acres: totalAcres,
          damaged_acres: damagedAcres,
          damage_percentage: damagePct,
          description: description.trim(),
          estimated_market_loss: lossAssessment.estimatedMarketValueLoss,
          govt_compensation_estimate: lossAssessment.govtCompensationEstimate,
          insurance_claim_estimate: lossAssessment.insuranceClaimEstimate,
        },
        photoItems.map((p) => p.file),
      )

      rememberIntakeRef('crop_relief', created.reference_code)
      photoItems.forEach((p) => p.previewUrl && URL.revokeObjectURL(p.previewUrl))
      setPhotoItems([])
      setDescription('')
      setClaimsList((prev) => [mapReliefRow(created), ...prev])
      setReliefClaimSuccess(created.reference_code)
    } catch (err) {
      setSubmitError(normalizeError(err).message)
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <div className="space-y-6">
      {/* Hero Banner */}
      <div className="rounded-2xl bg-gradient-to-r from-red-950 via-forest-900 to-emerald-950 p-6 md:p-8 text-white shadow-lg">
        <div className="max-w-3xl">
          <span className="inline-flex items-center gap-1.5 rounded-full bg-red-500/20 px-3 py-1 text-xs font-semibold text-red-300 backdrop-blur-xs">
            <ShieldAlert size={14} />
            Emergency Disaster Relief & Crop Damage Portal
          </span>
          <h1 className="mt-3 text-2xl md:text-3xl font-extrabold tracking-tight">
            Destroyed Crop Relief & Compensation 🌾🆘
          </h1>
          <p className="mt-2 text-sm md:text-base text-forest-100/90 leading-relaxed">
            If your standing crop was damaged or destroyed by unseasonal rain, hailstorms, flood, or pests — upload photos immediately. We report your loss to the Government SDRF/PMFBY portal within 72 hours and connect you with private NGO seed packages and emergency financial aid.
          </p>
        </div>
      </div>

      {/* Top Tabs */}
      <div className="flex border-b border-forest-200 dark:border-forest-800 text-sm font-semibold">
        <button
          type="button"
          onClick={() => setActiveTab('report')}
          className={`flex items-center gap-2 border-b-2 px-5 py-3 transition ${
            activeTab === 'report'
              ? 'border-red-600 text-red-700 dark:border-red-400 dark:text-red-300'
              : 'border-transparent text-forest-600 hover:text-forest-900 dark:text-forest-400 dark:hover:text-white'
          }`}
        >
          <Camera size={16} />
          Report Destroyed Crop & Upload Photos
        </button>
        <button
          type="button"
          onClick={() => setActiveTab('tracker')}
          className={`flex items-center gap-2 border-b-2 px-5 py-3 transition ${
            activeTab === 'tracker'
              ? 'border-emerald-600 text-emerald-700 dark:border-emerald-400 dark:text-emerald-300'
              : 'border-transparent text-forest-600 hover:text-forest-900 dark:text-forest-400 dark:hover:text-white'
          }`}
        >
          <Clock size={16} />
          Track Relief Claims ({claimsList.length})
        </button>
      </div>

      {activeTab === 'report' ? (
        /* Report Form & Photo Upload */
        <div className="grid gap-6 lg:grid-cols-12">
          {/* Left Form: Crop & Incident Details (7 cols) */}
          <div className="space-y-6 lg:col-span-7">
            {reliefClaimSuccess ? (
              <div className="rounded-xl border border-emerald-300 bg-white p-6 shadow-sm dark:border-forest-700 dark:bg-forest-900 text-center space-y-4">
                <div className="mx-auto flex h-16 w-16 items-center justify-center rounded-full bg-emerald-100 text-emerald-600 dark:bg-emerald-950 dark:text-emerald-300">
                  <CheckCircle2 size={40} />
                </div>
                <div>
                  <h3 className="text-xl font-bold text-forest-900 dark:text-white">
                    Crop Disaster Intimation Lodged!
                  </h3>
                  <p className="text-xs text-forest-600 dark:text-forest-400 mt-1">
                    Your claim for <strong>{cropName}</strong> damage has been registered with the District Disaster Management Authority and PMFBY portal.
                  </p>
                </div>

                <div className="rounded-xl border border-dashed border-emerald-400 bg-emerald-50/60 p-4 font-mono text-center dark:bg-emerald-950/30">
                  <p className="text-xs text-emerald-800 dark:text-emerald-300 font-bold">
                    RELIEF TRACKING NUMBER
                  </p>
                  <p className="text-xl font-black text-emerald-900 dark:text-emerald-100 mt-0.5">
                    {reliefClaimSuccess}
                  </p>
                  <p className="text-[11px] text-forest-600 dark:text-forest-400 mt-1">
                    Survey team assigned. Status tracked under 'Track Relief Claims'.
                  </p>
                </div>

                <button
                  type="button"
                  onClick={() => {
                    setReliefClaimSuccess(null)
                    setActiveTab('tracker')
                  }}
                  className="rounded-xl bg-emerald-600 px-6 py-2.5 text-xs font-bold text-white shadow-md hover:bg-emerald-700"
                >
                  View Relief Tracker →
                </button>
              </div>
            ) : (
              <form onSubmit={handleFormSubmit} className="rounded-xl border border-forest-200 bg-white p-5 shadow-xs dark:border-forest-800 dark:bg-forest-900 space-y-4">
                <h2 className="text-base font-bold text-forest-900 dark:text-white flex items-center gap-2 border-b border-forest-100 pb-3 dark:border-forest-800">
                  <ShieldAlert size={18} className="text-red-600" />
                  Crop Damage Intimation Form (फसल क्षति सूचना)
                </h2>

                {/* Farmer Contact */}
                <div className="grid grid-cols-2 gap-3 text-xs">
                  <div>
                    <label className="block font-semibold text-forest-700 dark:text-forest-300 mb-1">
                      Farmer Name
                    </label>
                    <input
                      type="text"
                      required
                      placeholder="e.g. Ramesh Patel"
                      value={farmerName}
                      onChange={(e) => setFarmerName(e.target.value)}
                      className="w-full rounded-lg border border-forest-200 bg-white p-2 text-xs text-forest-900 dark:border-forest-700 dark:bg-forest-950 dark:text-white"
                    />
                  </div>
                  <div>
                    <label className="block font-semibold text-forest-700 dark:text-forest-300 mb-1">
                      Mobile Number
                    </label>
                    <input
                      type="tel"
                      required
                      placeholder="+91 98765 43210"
                      value={phone}
                      onChange={(e) => setPhone(e.target.value)}
                      className="w-full rounded-lg border border-forest-200 bg-white p-2 text-xs text-forest-900 dark:border-forest-700 dark:bg-forest-950 dark:text-white"
                    />
                  </div>
                </div>

                {/* Crop Name & Incident Date */}
                <div className="grid grid-cols-2 gap-3 text-xs">
                  <div>
                    <label className="block font-semibold text-forest-700 dark:text-forest-300 mb-1">
                      Damaged Crop
                    </label>
                    <input
                      type="text"
                      required
                      value={cropName}
                      onChange={(e) => setCropName(e.target.value)}
                      className="w-full rounded-lg border border-forest-200 bg-white p-2 text-xs text-forest-900 dark:border-forest-700 dark:bg-forest-950 dark:text-white"
                    />
                  </div>
                  <div>
                    <label className="block font-semibold text-forest-700 dark:text-forest-300 mb-1">
                      Date of Calamity / Damage
                    </label>
                    <input
                      type="date"
                      required
                      value={incidentDate}
                      onChange={(e) => setIncidentDate(e.target.value)}
                      className="w-full rounded-lg border border-forest-200 bg-white p-2 text-xs text-forest-900 dark:border-forest-700 dark:bg-forest-950 dark:text-white"
                    />
                  </div>
                </div>

                {/* Cause of Damage Selection */}
                <div>
                  <label className="block text-xs font-semibold text-forest-700 dark:text-forest-300 mb-1.5">
                    Cause of Damage (नुकसान का कारण)
                  </label>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                    {DAMAGE_CAUSES.map((cause) => (
                      <button
                        key={cause.id}
                        type="button"
                        onClick={() => setSelectedCause(cause.id)}
                        className={`rounded-lg border p-2 text-left transition-all ${
                          selectedCause === cause.id
                            ? 'border-red-600 bg-red-50 text-red-900 ring-1 ring-red-500 dark:bg-red-950/40 dark:text-red-200 dark:border-red-500'
                            : 'border-forest-200 bg-white text-forest-700 hover:border-forest-300 dark:border-forest-700 dark:bg-forest-950 dark:text-forest-300'
                        }`}
                      >
                        <p className="text-xs font-bold flex items-center gap-1.5">
                          <span>{cause.icon}</span>
                          <span>{cause.label}</span>
                        </p>
                        <p className="text-[10px] text-forest-500 dark:text-forest-400 mt-0.5">
                          Mapped scheme: {cause.govtScheme}
                        </p>
                      </button>
                    ))}
                  </div>
                </div>

                {/* Acreage & Severity */}
                <div className="grid grid-cols-2 gap-3 text-xs">
                  <div>
                    <label className="block font-semibold text-forest-700 dark:text-forest-300 mb-1">
                      Total Sown Area (Acres)
                    </label>
                    <input
                      type="number"
                      step="0.5"
                      value={totalAcres}
                      onChange={(e) => setTotalAcres(Number(e.target.value))}
                      className="w-full rounded-lg border border-forest-200 bg-white p-2 text-xs text-forest-900 dark:border-forest-700 dark:bg-forest-950 dark:text-white"
                    />
                  </div>
                  <div>
                    <label className="block font-semibold text-forest-700 dark:text-forest-300 mb-1">
                      Damaged Area (Acres)
                    </label>
                    <input
                      type="number"
                      step="0.5"
                      value={damagedAcres}
                      onChange={(e) => setDamagedAcres(Number(e.target.value))}
                      className="w-full rounded-lg border border-forest-200 bg-white p-2 text-xs text-forest-900 dark:border-forest-700 dark:bg-forest-950 dark:text-white"
                    />
                  </div>
                </div>

                {/* Severity Slider */}
                <div>
                  <div className="flex items-center justify-between text-xs font-semibold text-forest-800 dark:text-forest-200 mb-1">
                    <span>Estimated Damage Percentage (नुकसान का प्रतिशत)</span>
                    <span className="rounded-md bg-red-100 px-2 py-0.5 text-xs font-bold text-red-800 dark:bg-red-950 dark:text-red-200">
                      {damagePct}% Crop Destroyed
                    </span>
                  </div>
                  <input
                    type="range"
                    min="10"
                    max="100"
                    step="5"
                    value={damagePct}
                    onChange={(e) => setDamagePct(Number(e.target.value))}
                    className="w-full accent-red-600 cursor-pointer"
                  />
                  <div className="flex justify-between text-[10px] text-forest-400">
                    <span>10% (Minor)</span>
                    <span>50% (Substantial)</span>
                    <span>80%+ (Total Loss)</span>
                  </div>
                </div>

                {/* Damage Photo Upload Box */}
                <div>
                  <label className="block text-xs font-bold text-forest-800 dark:text-forest-200 mb-1.5">
                    Upload Damage Photos from Farm (max 6 photos, JPG/PNG/WEBP, 5 MB each):
                  </label>
                  <div className="rounded-xl border-2 border-dashed border-forest-300 bg-forest-50/50 p-4 text-center dark:border-forest-700 dark:bg-forest-950">
                    <div className="grid grid-cols-3 gap-2 mb-3">
                      {photoItems.map((item, idx) => (
                        <div key={idx} className="relative h-20 rounded-lg overflow-hidden border border-forest-200 dark:border-forest-700">
                          <img src={item.previewUrl} alt={`damage-${idx}`} className="h-full w-full object-cover" />
                          <button
                            type="button"
                            onClick={() => removePhoto(idx)}
                            aria-label="Remove photo"
                            className="absolute top-1 right-1 rounded-full bg-black/75 p-0.5 text-white hover:bg-red-600"
                          >
                            <X size={11} />
                          </button>
                          <span className="absolute bottom-1 left-1 rounded-sm bg-black/70 px-1 text-[9px] text-white truncate max-w-[90%]">
                            {item.file.name}
                          </span>
                        </div>
                      ))}
                      {photoItems.length < 6 && (
                        <label className="flex flex-col items-center justify-center h-20 rounded-lg border border-dashed border-forest-300 bg-white dark:bg-forest-900 text-forest-500 cursor-pointer hover:bg-forest-50">
                          <Camera size={20} className="text-emerald-600 mb-1" />
                          <span className="text-[10px] font-semibold">+ Add Photo</span>
                          <input
                            type="file"
                            accept="image/jpeg,image/png,image/webp"
                            multiple
                            onChange={handlePhotoSelect}
                            className="sr-only"
                          />
                        </label>
                      )}
                    </div>
                    <p className="text-[11px] text-forest-500">
                      Select real photos from your device showing damaged stems, snapped crops, or standing flood water.
                    </p>
                  </div>
                </div>

                {/* Damage Description */}
                <div>
                  <label className="block text-xs font-semibold text-forest-700 dark:text-forest-300 mb-1">
                    Describe Condition & Immediate Field Situation
                  </label>
                  <textarea
                    rows={2}
                    placeholder="e.g. Sudden hailstorm damaged stems and standing crop across 3 acres..."
                    value={description}
                    onChange={(e) => setDescription(e.target.value)}
                    className="w-full rounded-lg border border-forest-200 bg-white p-2 text-xs text-forest-900 dark:border-forest-700 dark:bg-forest-950 dark:text-white"
                  />
                </div>

                {submitError && (
                  <p className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700" role="alert">
                    {submitError}
                  </p>
                )}

                {/* 72 Hour Alert Notice */}
                <div className="rounded-lg bg-amber-50 p-3 text-xs text-amber-900 dark:bg-amber-950/40 dark:text-amber-200 border border-amber-200 dark:border-amber-800 flex items-start gap-2">
                  <AlertTriangle size={16} className="mt-0.5 shrink-0 text-amber-600" />
                  <span>
                    <strong>72-Hour Rule:</strong> As per PMFBY & SDRF norms, damage intimation must be submitted within 72 hours of the calamity for fast-track 25% on-account relief disbursement.
                  </span>
                </div>

                <button
                  type="submit"
                  disabled={isSubmitting}
                  className="w-full rounded-xl bg-red-600 py-3 text-xs font-bold text-white shadow-md hover:bg-red-700 transition disabled:opacity-50"
                >
                  {isSubmitting ? 'Uploading Geo-photos & Registering Claim…' : 'Submit Disaster Loss Intimation Now 🚨'}
                </button>
              </form>
            )}
          </div>

          {/* Right Column: Estimated Financial Loss & Relief Packages (5 cols) */}
          <div className="space-y-6 lg:col-span-5">
            {/* Loss Assessment Card */}
            <div className="rounded-xl border border-red-300 bg-gradient-to-b from-white via-red-50/20 to-white p-5 shadow-sm dark:border-forest-700 dark:bg-forest-900 space-y-4">
              <div className="flex items-center gap-2 border-b border-forest-100 pb-3 dark:border-forest-800">
                <BadgeIndianRupee size={18} className="text-red-600" />
                <h3 className="font-bold text-forest-900 dark:text-white text-base">
                  Disaster Relief & Aid Package Estimate
                </h3>
              </div>

              <div className="rounded-lg bg-red-50 p-3 text-xs text-red-900 dark:bg-red-950/40 dark:text-red-200 space-y-1">
                <span className="text-[10px] text-red-600 dark:text-red-400 uppercase font-bold tracking-wide">
                  Calculated Agricultural Loss
                </span>
                <p className="text-2xl font-black">
                  ₹{lossAssessment.estimatedMarketValueLoss.toLocaleString()}
                </p>
                <p className="text-[11px] text-forest-600 dark:text-forest-400">
                  Based on {damagedAcres} acres of {cropName} ({damagePct}% crop destruction)
                </p>
              </div>

              {/* Multi-Channel Relief Breakdown */}
              <div className="space-y-3">
                <h4 className="text-xs font-bold text-forest-800 dark:text-forest-200">
                  Assistance Channels You Are Eligible For:
                </h4>

                {/* 1. Government SDRF / NDRF */}
                <div className="rounded-xl border border-forest-200 bg-white p-3.5 dark:border-forest-700 dark:bg-forest-950 space-y-1.5">
                  <div className="flex items-center justify-between text-xs font-bold text-forest-900 dark:text-white">
                    <span className="flex items-center gap-1.5">
                      <Building2 size={15} className="text-emerald-600" />
                      1. State Disaster Relief Fund (SDRF)
                    </span>
                    <span className="text-emerald-700 dark:text-emerald-400">
                      ≈ ₹{lossAssessment.govtCompensationEstimate.toLocaleString()}
                    </span>
                  </div>
                  <p className="text-[11px] text-forest-600 dark:text-forest-400">
                    Direct government input subsidy grant deposited directly to farmer bank account without deductions.
                  </p>
                </div>

                {/* 2. PMFBY Crop Insurance */}
                <div className="rounded-xl border border-forest-200 bg-white p-3.5 dark:border-forest-700 dark:bg-forest-950 space-y-1.5">
                  <div className="flex items-center justify-between text-xs font-bold text-forest-900 dark:text-white">
                    <span className="flex items-center gap-1.5">
                      <ShieldAlert size={15} className="text-blue-600" />
                      2. PMFBY Crop Insurance Claim
                    </span>
                    <span className="text-blue-700 dark:text-blue-400">
                      Up to ₹{lossAssessment.insuranceClaimEstimate.toLocaleString()}
                    </span>
                  </div>
                  <p className="text-[11px] text-forest-600 dark:text-forest-400">
                    25% immediate on-account payment upon survey confirmation; balance post yield assessment.
                  </p>
                </div>

                {/* 3. Private & NGO Agro Support */}
                <div className="rounded-xl border border-forest-200 bg-white p-3.5 dark:border-forest-700 dark:bg-forest-950 space-y-1.5">
                  <div className="flex items-center justify-between text-xs font-bold text-forest-900 dark:text-white">
                    <span className="flex items-center gap-1.5">
                      <Handshake size={15} className="text-amber-600" />
                      3. Private NGO & Seed Replacement
                    </span>
                    <span className="text-amber-700 dark:text-amber-400 font-bold">Free Seed Kit</span>
                  </div>
                  <p className="text-[11px] text-forest-600 dark:text-forest-400">
                    Free certified short-duration seeds (Mustard, Pulses, Vegetables) provided by partner seed companies for immediate re-sowing.
                  </p>
                </div>
              </div>

              {/* 24/7 Helpline */}
              <div className="rounded-xl bg-forest-50 p-3 text-xs text-forest-700 dark:bg-forest-950 dark:text-forest-300 border border-forest-200 dark:border-forest-800 flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <PhoneCall size={16} className="text-emerald-600" />
                  <div>
                    <span className="block font-bold">Kisan Disaster Helpline</span>
                    <span className="text-[10px] text-forest-500">Toll-free 24x7 Support</span>
                  </div>
                </div>
                <span className="font-mono font-bold text-emerald-700 dark:text-emerald-400">
                  1800-180-1551
                </span>
              </div>
            </div>
          </div>
        </div>
      ) : (
        /* Relief Claim Tracker Tab */
        <div className="space-y-4">
          <div className="rounded-xl border border-forest-200 bg-white p-5 shadow-xs dark:border-forest-800 dark:bg-forest-900 space-y-4">
            <h2 className="text-base font-bold text-forest-900 dark:text-white">
              Live Crop Damage Relief Claims & Compensation Tracker
            </h2>

            <div className="space-y-4">
              {loadingClaims ? (
                <p className="py-6 text-center text-xs text-forest-500">Loading your submitted claims…</p>
              ) : claimsList.length === 0 ? (
                <div className="rounded-xl border border-dashed border-forest-200 bg-forest-50/40 p-6 text-center text-xs text-forest-600 dark:border-forest-700 dark:bg-forest-950 dark:text-forest-400">
                  No relief claims filed yet. Submit a crop damage report with farm photos to track status here.
                </div>
              ) : claimsList.map((claim) => (
                <div
                  key={claim.id}
                  className="rounded-xl border border-forest-200 bg-forest-50/40 p-4 dark:border-forest-700 dark:bg-forest-950 space-y-3"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <span className="font-mono text-xs font-bold text-forest-500">{claim.id}</span>
                      <h3 className="font-bold text-forest-900 dark:text-white text-sm">
                        {claim.crop} · <span className="font-normal text-forest-600 dark:text-forest-400">{claim.cause}</span>
                      </h3>
                      <p className="text-xs text-forest-500">Reported on: {claim.date} · Extent: {claim.affectedAcreage}</p>
                    </div>

                    <div className="text-right">
                      <span className={`inline-flex rounded-full border px-3 py-1 text-xs font-bold ${claim.statusColor}`}>
                        {claim.status}
                      </span>
                      <p className="mt-1 text-xs font-bold text-emerald-700 dark:text-emerald-400">
                        {claim.sanctionedRelief}
                      </p>
                    </div>
                  </div>

                  {/* 4-Stage Relief Timeline */}
                  <div className="pt-2">
                    <div className="grid grid-cols-4 gap-2 text-center text-[11px] font-semibold">
                      <div className={claim.step >= 1 ? 'text-red-700 dark:text-red-400' : 'text-forest-400'}>
                        1. Photo Intimation
                      </div>
                      <div className={claim.step >= 2 ? 'text-amber-700 dark:text-amber-400' : 'text-forest-400'}>
                        2. Krishi Officer Survey
                      </div>
                      <div className={claim.step >= 3 ? 'text-blue-700 dark:text-blue-400' : 'text-forest-400'}>
                        3. Relief Sanctioned
                      </div>
                      <div className={claim.step >= 4 ? 'text-emerald-700 dark:text-emerald-400' : 'text-forest-400'}>
                        4. DBT Bank Credit
                      </div>
                    </div>
                    <div className="relative mt-2 h-2 rounded-full bg-forest-200 dark:bg-forest-800 overflow-hidden">
                      <div
                        className="h-full bg-emerald-600 transition-all duration-500"
                        style={{ width: `${(claim.step / 4) * 100}%` }}
                      />
                    </div>
                  </div>

                  {/* Uploaded Photos from DB */}
                  {claim.photos?.length > 0 && (
                    <div className="flex flex-wrap gap-2 pt-1">
                      {claim.photos.map((p) => (
                        <a
                          key={p.id}
                          href={resolveMediaUrl(p.image_url)}
                          target="_blank"
                          rel="noreferrer"
                          className="h-14 w-20 overflow-hidden rounded-lg border border-forest-200 dark:border-forest-700 block"
                        >
                          <img src={resolveMediaUrl(p.image_url)} alt="Uploaded damage proof" className="h-full w-full object-cover" />
                        </a>
                      ))}
                    </div>
                  )}

                  {/* Private assistance delivered */}
                  <div className="mt-2 rounded-lg bg-emerald-50/60 p-2 text-xs text-emerald-800 dark:bg-forest-900 dark:text-emerald-300 border border-emerald-200 dark:border-forest-800 flex items-center justify-between">
                    <span>🌱 Private Agro Consortium Aid: <strong>{claim.privateAssistance}</strong></span>
                    <span className="text-[10px] font-bold text-emerald-700 dark:text-emerald-400">Active ✓</span>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
