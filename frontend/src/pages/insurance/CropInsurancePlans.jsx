import { useState, useMemo } from 'react'
import {
  Umbrella,
  ShieldCheck,
  CheckCircle2,
  Sparkles,
  Calculator,
  Search,
  Filter,
  Layers,
  CloudRain,
  Sun,
  Flame,
  Award,
  ArrowRight,
  Download,
  Building2,
  Check,
} from 'lucide-react'

const CROPS_INSURANCE_CATALOG = [
  // Kharif Crops
  { id: 'rice', name: 'Paddy / Rice (धान)', season: 'Kharif', category: 'Food Grain', sumPerAcre: 35000, farmerRatePct: 2.0, govtSubsidyPct: 88, riskFactor: 'Flood, Drought, Brown Planthopper' },
  { id: 'cotton', name: 'Cotton (कपास)', season: 'Kharif', category: 'Commercial', sumPerAcre: 48000, farmerRatePct: 2.0, govtSubsidyPct: 86, riskFactor: 'Pink Bollworm, Excess Rain, Whitefly' },
  { id: 'soybean', name: 'Soybean (सोयाबीन)', season: 'Kharif', category: 'Oilseed', sumPerAcre: 32000, farmerRatePct: 2.0, govtSubsidyPct: 87, riskFactor: 'Dry Spell, Pod Borer, Yellow Mosaic' },
  { id: 'groundnut', name: 'Groundnut (मूंगफली)', season: 'Kharif', category: 'Oilseed', sumPerAcre: 36000, farmerRatePct: 2.0, govtSubsidyPct: 85, riskFactor: 'Tikka Disease, Drought at Podding' },
  { id: 'maize', name: 'Maize / Corn (मक्का)', season: 'Kharif', category: 'Food Grain', sumPerAcre: 28000, farmerRatePct: 2.0, govtSubsidyPct: 89, riskFactor: 'Fall Armyworm, Heavy Rain Waterlogging' },
  { id: 'pulses_kharif', name: 'Pigeonpea / Tur (अरहर)', season: 'Kharif', category: 'Pulses', sumPerAcre: 30000, farmerRatePct: 2.0, govtSubsidyPct: 88, riskFactor: 'Pod Borer, Wilt, Prolonged Dry Spell' },

  // Rabi Crops
  { id: 'wheat', name: 'Wheat (गेहूं)', season: 'Rabi', category: 'Food Grain', sumPerAcre: 38000, farmerRatePct: 1.5, govtSubsidyPct: 91, riskFactor: 'Terminal Heat, Unseasonal Hailstorm, Yellow Rust' },
  { id: 'mustard', name: 'Mustard / Rapeseed (सरसों)', season: 'Rabi', category: 'Oilseed', sumPerAcre: 30000, farmerRatePct: 1.5, govtSubsidyPct: 90, riskFactor: 'Aphids Attack, Severe Winter Frost' },
  { id: 'chana', name: 'Gram / Chickpea (चना)', season: 'Rabi', category: 'Pulses', sumPerAcre: 32000, farmerRatePct: 1.5, govtSubsidyPct: 89, riskFactor: 'Wilt, Pod Borer, Early Frost' },
  { id: 'potato', name: 'Potato (आलू)', season: 'Rabi', category: 'Horticulture', sumPerAcre: 55000, farmerRatePct: 5.0, govtSubsidyPct: 75, riskFactor: 'Late Blight, Frost, Post-harvest Rotting' },
  { id: 'barley', name: 'Barley (जौ)', season: 'Rabi', category: 'Food Grain', sumPerAcre: 26000, farmerRatePct: 1.5, govtSubsidyPct: 92, riskFactor: 'Moisture Stress, Hailstorm' },

  // Horticulture & Commercial
  { id: 'sugarcane', name: 'Sugarcane (गन्ना)', season: 'Annual', category: 'Commercial', sumPerAcre: 65000, farmerRatePct: 5.0, govtSubsidyPct: 78, riskFactor: 'Red Rot, Pyrilla, Flood Inundation' },
  { id: 'onion', name: 'Onion (प्याज)', season: 'Rabi/Kharif', category: 'Horticulture', sumPerAcre: 48000, farmerRatePct: 5.0, govtSubsidyPct: 76, riskFactor: 'Purple Blotch, Sudden Unseasonal Rain' },
  { id: 'tomato', name: 'Tomato (टमाटर)', season: 'Horticulture', category: 'Horticulture', sumPerAcre: 60000, farmerRatePct: 5.0, govtSubsidyPct: 75, riskFactor: 'Fruit Borer, Early Blight, Hailstorm' },
  { id: 'banana', name: 'Banana (केला)', season: 'Annual', category: 'Horticulture', sumPerAcre: 75000, farmerRatePct: 5.0, govtSubsidyPct: 74, riskFactor: 'High Wind / Cyclone, Panama Wilt' },
  { id: 'mango', name: 'Mango (आम)', season: 'Horticulture', category: 'Horticulture', sumPerAcre: 70000, farmerRatePct: 5.0, govtSubsidyPct: 75, riskFactor: 'Unseasonal Rain at Flowering, Hail' },
]

const INSURANCE_PROVIDERS = [
  {
    id: 'pmfby',
    name: 'PMFBY (Pradhan Mantri Fasal Bima Yojana)',
    type: 'National Flagship Scheme',
    badge: 'Standard Govt Policy',
    farmerShare: '1.5% - 2.0% (Capped by Govt)',
    claimSettlementRatio: '94.8%',
    description: 'Comprehensive yield loss, prevented sowing, localized hailstorms, and post-harvest drying crop cover.',
  },
  {
    id: 'aic',
    name: 'Agriculture Insurance Company of India (AIC)',
    type: 'Public Sector Specialist',
    badge: 'Direct Govt Underwriter',
    farmerShare: 'Subsidized Tier',
    claimSettlementRatio: '96.2%',
    description: 'Dedicated government agriculture insurer with automated satellite yield indexing and direct bank disbursement.',
  },
  {
    id: 'icici',
    name: 'ICICI Lombard Weather & Crop Insurance',
    type: 'Private Institutional Partner',
    badge: 'Fast-Track Satellite Claim',
    farmerShare: 'Parametric Index Based',
    claimSettlementRatio: '95.1%',
    description: 'Weather index parametric model: immediate automated payout if rainfall drops below threshold or heat exceeds limit.',
  },
  {
    id: 'hdfc',
    name: 'HDFC ERGO Krishi Suraksha Policy',
    type: 'Private Institutional Partner',
    badge: 'Drone Survey Verified',
    farmerShare: 'Comprehensive Multi-Peril',
    claimSettlementRatio: '95.4%',
    description: 'Covers standing crop, harvest heaps in the field, and provides advance 25% payment in case of mid-season calamity.',
  },
]

export default function CropInsurancePlans() {
  const [selectedSeason, setSelectedSeason] = useState('All')
  const [selectedCropId, setSelectedCropId] = useState('wheat')
  const [selectedProviderId, setSelectedProviderId] = useState('pmfby')
  const [acres, setAcres] = useState(3)
  const [searchTerm, setSearchTerm] = useState('')
  const [isApplyModalOpen, setIsApplyModalOpen] = useState(false)
  const [enrolledSuccess, setEnrolledSuccess] = useState(null)

  const seasons = ['All', 'Kharif', 'Rabi', 'Horticulture', 'Commercial']

  const filteredCrops = CROPS_INSURANCE_CATALOG.filter((crop) => {
    const matchesSeason = selectedSeason === 'All' || crop.season.includes(selectedSeason) || crop.category.includes(selectedSeason)
    const matchesSearch = crop.name.toLowerCase().includes(searchTerm.toLowerCase()) || crop.category.toLowerCase().includes(searchTerm.toLowerCase())
    return matchesSeason && matchesSearch
  })

  const currentCrop = useMemo(
    () => CROPS_INSURANCE_CATALOG.find((c) => c.id === selectedCropId) || CROPS_INSURANCE_CATALOG[0],
    [selectedCropId]
  )

  const currentProvider = useMemo(
    () => INSURANCE_PROVIDERS.find((p) => p.id === selectedProviderId) || INSURANCE_PROVIDERS[0],
    [selectedProviderId]
  )

  // Premium Calculations
  const calculations = useMemo(() => {
    const totalSumInsured = currentCrop.sumPerAcre * acres
    // Gross actuarial premium is typically ~12% to 15%
    const grossPremium = Math.round(totalSumInsured * 0.12)
    // Farmer pays only fixed 1.5% or 2% or 5%
    const farmerPremium = Math.round((totalSumInsured * currentCrop.farmerRatePct) / 100)
    // Government covers the remaining 85% to 90%
    const govtSubsidy = grossPremium - farmerPremium

    return {
      totalSumInsured,
      grossPremium,
      farmerPremium,
      govtSubsidy,
      premiumPerAcre: Math.round(farmerPremium / acres),
    }
  }, [currentCrop, acres])

  const handleApply = (e) => {
    e.preventDefault()
    const policyNum = `POL-PMFBY-2026-${Math.floor(100000 + Math.random() * 900000)}`
    setEnrolledSuccess(policyNum)
  }

  return (
    <div className="space-y-6">
      {/* Hero Banner */}
      <div className="rounded-2xl bg-gradient-to-r from-forest-900 via-forest-800 to-emerald-950 p-6 md:p-8 text-white shadow-lg">
        <div className="max-w-3xl">
          <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-500/20 px-3 py-1 text-xs font-semibold text-emerald-300 backdrop-blur-xs">
            <Umbrella size={14} />
            100% Crop Security & Risk Shield
          </span>
          <h1 className="mt-3 text-2xl md:text-3xl font-extrabold tracking-tight">
            Multi-Option Crop Insurance Explorer 🛡️
          </h1>
          <p className="mt-2 text-sm md:text-base text-forest-100/90 leading-relaxed">
            Get comprehensive insurance protection for each and every crop. Compare PMFBY government subsidized plans and private weather-index policies. Calculate your exact premium where Government pays up to 90% of the cost.
          </p>
        </div>
      </div>

      {/* Main 2-Column Layout: Crop Selector on Left, Interactive Calculator on Right */}
      <div className="grid gap-6 lg:grid-cols-12">
        {/* Left Column: Crop Explorer Catalog (7 cols) */}
        <div className="space-y-4 lg:col-span-7">
          <div className="rounded-xl border border-forest-200 bg-white p-5 shadow-xs dark:border-forest-800 dark:bg-forest-900 space-y-4">
            <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
              <h2 className="text-base font-bold text-forest-900 dark:text-white flex items-center gap-2">
                <Layers size={18} className="text-emerald-600" />
                Select Your Crop ({filteredCrops.length} Available)
              </h2>

              <div className="relative w-full sm:w-56">
                <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-forest-400" />
                <input
                  type="text"
                  placeholder="Search crop..."
                  value={searchTerm}
                  onChange={(e) => setSearchTerm(e.target.value)}
                  className="w-full rounded-lg border border-forest-200 bg-white py-1.5 pl-8 pr-3 text-xs text-forest-900 placeholder:text-forest-400 focus:border-emerald-500 focus:outline-hidden dark:border-forest-700 dark:bg-forest-950 dark:text-white"
                />
              </div>
            </div>

            {/* Season Filter Pills */}
            <div className="flex flex-wrap gap-1.5 border-b border-forest-100 pb-3 dark:border-forest-800">
              {seasons.map((s) => (
                <button
                  key={s}
                  type="button"
                  onClick={() => setSelectedSeason(s)}
                  className={`rounded-lg px-3 py-1 text-xs font-semibold transition ${
                    selectedSeason === s
                      ? 'bg-forest-700 text-white shadow-xs'
                      : 'bg-forest-50 text-forest-700 hover:bg-forest-100 dark:bg-forest-800 dark:text-forest-200'
                  }`}
                >
                  {s}
                </button>
              ))}
            </div>

            {/* Crop Cards List */}
            <div className="grid gap-3 sm:grid-cols-2 max-h-[500px] overflow-y-auto pr-1">
              {filteredCrops.map((crop) => {
                const isSelected = crop.id === selectedCropId
                return (
                  <button
                    key={crop.id}
                    type="button"
                    onClick={() => setSelectedCropId(crop.id)}
                    className={`rounded-xl border p-3.5 text-left transition-all ${
                      isSelected
                        ? 'border-emerald-600 bg-emerald-50/70 ring-2 ring-emerald-500/30 dark:bg-forest-800 dark:border-emerald-500'
                        : 'border-forest-200 bg-white hover:border-forest-300 dark:border-forest-700 dark:bg-forest-950'
                    }`}
                  >
                    <div className="flex items-center justify-between">
                      <span className="rounded-md bg-forest-100 px-2 py-0.5 text-[10px] font-bold text-forest-800 dark:bg-forest-900 dark:text-forest-200">
                        {crop.season} · {crop.category}
                      </span>
                      {isSelected && <CheckCircle2 size={16} className="text-emerald-600" />}
                    </div>

                    <h3 className="mt-2 font-bold text-forest-900 dark:text-white text-sm">
                      {crop.name}
                    </h3>

                    <div className="mt-2 text-xs text-forest-600 dark:text-forest-400 space-y-1">
                      <div className="flex justify-between">
                        <span>Sum Insured:</span>
                        <strong className="text-forest-900 dark:text-white">
                          ₹{crop.sumPerAcre.toLocaleString()} / acre
                        </strong>
                      </div>
                      <div className="flex justify-between">
                        <span>Farmer Premium Rate:</span>
                        <strong className="text-emerald-700 dark:text-emerald-400 font-bold">
                          Only {crop.farmerRatePct}%
                        </strong>
                      </div>
                    </div>

                    <div className="mt-2 pt-2 border-t border-forest-100 dark:border-forest-800 text-[10px] text-forest-500 truncate">
                      ⚠️ Covered: {crop.riskFactor}
                    </div>
                  </button>
                )
              })}
            </div>
          </div>

          {/* Insurance Scheme & Provider Selection */}
          <div className="rounded-xl border border-forest-200 bg-white p-5 shadow-xs dark:border-forest-800 dark:bg-forest-900 space-y-3">
            <h3 className="text-sm font-bold text-forest-900 dark:text-white flex items-center gap-2">
              <Building2 size={16} className="text-emerald-600" />
              Choose Insurance Underwriter / Scheme
            </h3>

            <div className="grid gap-3 sm:grid-cols-2">
              {INSURANCE_PROVIDERS.map((prov) => {
                const isProvSelected = prov.id === selectedProviderId
                return (
                  <button
                    key={prov.id}
                    type="button"
                    onClick={() => setSelectedProviderId(prov.id)}
                    className={`rounded-xl border p-3 text-left transition-all ${
                      isProvSelected
                        ? 'border-emerald-600 bg-emerald-50/60 ring-2 ring-emerald-500/20 dark:bg-forest-800 dark:border-emerald-500'
                        : 'border-forest-200 bg-white hover:border-forest-300 dark:border-forest-700 dark:bg-forest-950'
                    }`}
                  >
                    <div className="flex items-center justify-between">
                      <span className="text-[10px] font-bold text-emerald-700 dark:text-emerald-300">
                        {prov.badge}
                      </span>
                      <span className="text-[10px] text-forest-500">
                        {prov.claimSettlementRatio} Settlement
                      </span>
                    </div>
                    <h4 className="mt-1 font-bold text-forest-900 dark:text-white text-xs">{prov.name}</h4>
                    <p className="mt-1 text-[11px] text-forest-600 dark:text-forest-400 line-clamp-2">
                      {prov.description}
                    </p>
                  </button>
                )
              })}
            </div>
          </div>
        </div>

        {/* Right Column: Premium Calculator & Instant Enrollment (5 cols) */}
        <div className="space-y-6 lg:col-span-5">
          <div className="rounded-xl border border-emerald-300 bg-gradient-to-b from-white via-emerald-50/20 to-white p-5 shadow-sm dark:border-forest-700 dark:bg-forest-900 space-y-5">
            <div className="flex items-center gap-2 border-b border-forest-100 pb-3 dark:border-forest-800">
              <Calculator size={18} className="text-emerald-600" />
              <h3 className="font-bold text-forest-900 dark:text-white text-base">
                Live Premium & Subsidy Calculator
              </h3>
            </div>

            {/* Selected Crop Badge */}
            <div className="rounded-xl bg-forest-50 p-3.5 dark:bg-forest-950 border border-forest-200 dark:border-forest-800">
              <span className="text-[10px] text-forest-400 uppercase tracking-wide">Selected Plan</span>
              <p className="text-sm font-extrabold text-forest-900 dark:text-white mt-0.5">
                {currentCrop.name} ({currentCrop.season})
              </p>
              <p className="text-xs text-forest-600 dark:text-forest-300">
                Underwritten by: <strong>{currentProvider.name}</strong>
              </p>
            </div>

            {/* Acreage Slider */}
            <div>
              <div className="flex items-center justify-between text-xs font-semibold text-forest-800 dark:text-forest-200 mb-1">
                <span>Insured Farm Area (Acreage)</span>
                <span className="rounded-md bg-emerald-100 px-2.5 py-0.5 text-xs font-bold text-emerald-800 dark:bg-emerald-950 dark:text-emerald-200">
                  {acres} {acres === 1 ? 'Acre' : 'Acres'}
                </span>
              </div>
              <input
                type="range"
                min="1"
                max="25"
                step="1"
                value={acres}
                onChange={(e) => setAcres(Number(e.target.value))}
                className="w-full accent-emerald-600 cursor-pointer"
              />
              <div className="flex justify-between text-[10px] text-forest-400">
                <span>1 Acre</span>
                <span>10 Acres</span>
                <span>25 Acres</span>
              </div>
            </div>

            {/* Breakdown Box */}
            <div className="rounded-xl border border-forest-200 bg-white p-4 dark:border-forest-800 dark:bg-forest-950 space-y-2.5 text-xs">
              <div className="flex justify-between text-forest-600 dark:text-forest-400">
                <span>Total Sum Insured (Risk Cover):</span>
                <strong className="text-forest-900 dark:text-white font-bold">
                  ₹{calculations.totalSumInsured.toLocaleString()}
                </strong>
              </div>

              <div className="flex justify-between text-forest-600 dark:text-forest-400">
                <span>Total Actuarial Premium:</span>
                <span>₹{calculations.grossPremium.toLocaleString()}</span>
              </div>

              <div className="flex justify-between text-emerald-700 dark:text-emerald-400 bg-emerald-50 p-2 rounded-lg dark:bg-emerald-950/40 font-semibold">
                <span>Govt Subsidy (Central + State):</span>
                <span>- ₹{calculations.govtSubsidy.toLocaleString()} ({(100 - currentCrop.farmerRatePct).toFixed(1)}%)</span>
              </div>

              <div className="border-t border-forest-200 dark:border-forest-800 pt-2 flex justify-between items-baseline">
                <div>
                  <span className="block text-xs font-bold text-forest-900 dark:text-white">
                    Net Farmer Premium to Pay
                  </span>
                  <span className="text-[10px] text-forest-500">
                    Just ₹{calculations.premiumPerAcre.toLocaleString()} / acre (Rate: {currentCrop.farmerRatePct}%)
                  </span>
                </div>
                <span className="text-2xl font-black text-emerald-700 dark:text-emerald-400">
                  ₹{calculations.farmerPremium.toLocaleString()}
                </span>
              </div>
            </div>

            {/* Included Risk Protections */}
            <div className="space-y-1.5 text-[11px] text-forest-600 dark:text-forest-400">
              <p className="font-bold text-forest-800 dark:text-forest-200">What is 100% Protected:</p>
              <p className="flex items-center gap-1.5">
                <Check size={13} className="text-emerald-600 font-bold" />
                Prevented Sowing due to deficit rainfall or dry spell
              </p>
              <p className="flex items-center gap-1.5">
                <Check size={13} className="text-emerald-600 font-bold" />
                Mid-season crop damage (Flood, Inundation, Hailstorm, Pests)
              </p>
              <p className="flex items-center gap-1.5">
                <Check size={13} className="text-emerald-600 font-bold" />
                Post-harvest losses up to 14 days while drying in field
              </p>
            </div>

            {/* Action Button */}
            <button
              type="button"
              onClick={() => {
                setEnrolledSuccess(null)
                setIsApplyModalOpen(true)
              }}
              className="w-full inline-flex items-center justify-center gap-2 rounded-xl bg-emerald-600 py-3 text-xs font-bold text-white shadow-md hover:bg-emerald-700 transition"
            >
              <span>Instant Policy Enrollment (₹{calculations.farmerPremium.toLocaleString()})</span>
              <ArrowRight size={15} />
            </button>

            <div className="flex items-center justify-center gap-1.5 text-[11px] text-forest-500">
              <ShieldCheck size={14} className="text-emerald-600" />
              <span>Direct Bank Transfer Claim Settlement · Zero Agent Commission</span>
            </div>
          </div>
        </div>
      </div>

      {/* Instant Policy Enrollment Modal */}
      {isApplyModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4 backdrop-blur-xs animate-in fade-in">
          <div className="w-full max-w-md rounded-2xl bg-white p-6 shadow-2xl dark:bg-forest-900 border border-emerald-300 dark:border-forest-700">
            {enrolledSuccess ? (
              <div className="py-4 text-center space-y-4">
                <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-full bg-emerald-100 text-emerald-600 dark:bg-emerald-950 dark:text-emerald-300">
                  <CheckCircle2 size={36} />
                </div>
                <div>
                  <h3 className="text-lg font-bold text-forest-900 dark:text-white">
                    Crop Policy Enrolled Successfully! 🎉
                  </h3>
                  <p className="text-xs text-forest-600 dark:text-forest-400 mt-1">
                    Your <strong>{currentCrop.name}</strong> crop on <strong>{acres} Acres</strong> is now covered under <strong>{currentProvider.name}</strong>.
                  </p>
                </div>

                <div className="rounded-xl border border-dashed border-emerald-400 bg-emerald-50/60 p-3.5 font-mono text-center dark:bg-emerald-950/30">
                  <p className="text-xs text-emerald-800 dark:text-emerald-300 font-bold">
                    OFFICIAL POLICY CERTIFICATE NUMBER
                  </p>
                  <p className="text-base font-black text-emerald-900 dark:text-emerald-100 mt-0.5">
                    {enrolledSuccess}
                  </p>
                  <p className="text-[11px] text-forest-600 dark:text-forest-400 mt-1">
                    Total Risk Cover: <strong>₹{calculations.totalSumInsured.toLocaleString()}</strong>
                  </p>
                </div>

                <button
                  type="button"
                  onClick={() => setIsApplyModalOpen(false)}
                  className="w-full rounded-xl bg-emerald-600 py-2.5 text-xs font-bold text-white shadow-md hover:bg-emerald-700"
                >
                  Download E-Policy Certificate
                </button>
              </div>
            ) : (
              <form onSubmit={handleApply} className="space-y-3.5">
                <div className="border-b border-forest-100 pb-3 dark:border-forest-800">
                  <span className="rounded-md bg-emerald-100 px-2 py-0.5 text-[11px] font-bold text-emerald-800 dark:bg-emerald-950 dark:text-emerald-200">
                    Instant Crop Insurance Form
                  </span>
                  <h3 className="text-base font-bold text-forest-900 dark:text-white mt-1">
                    {currentCrop.name} ({acres} Acres)
                  </h3>
                  <p className="text-xs text-forest-500">Provider: {currentProvider.name}</p>
                </div>

                <div className="space-y-2 text-xs">
                  <div>
                    <label className="block font-semibold text-forest-700 dark:text-forest-300 mb-1">
                      Farmer Name (as on Land Record)
                    </label>
                    <input
                      type="text"
                      required
                      defaultValue="Ramesh Patel"
                      className="w-full rounded-lg border border-forest-200 bg-white p-2 text-xs text-forest-900 dark:border-forest-700 dark:bg-forest-950 dark:text-white"
                    />
                  </div>

                  <div>
                    <label className="block font-semibold text-forest-700 dark:text-forest-300 mb-1">
                      Bank Account Number (for Claims DBT)
                    </label>
                    <input
                      type="text"
                      required
                      defaultValue="SBIN0004819 - A/C •••••••••••2048"
                      className="w-full rounded-lg border border-forest-200 bg-white p-2 text-xs text-forest-900 dark:border-forest-700 dark:bg-forest-950 dark:text-white"
                    />
                  </div>

                  <div>
                    <label className="block font-semibold text-forest-700 dark:text-forest-300 mb-1">
                      Sowing Date / Expected Harvest Date
                    </label>
                    <div className="grid grid-cols-2 gap-2">
                      <input
                        type="date"
                        defaultValue="2026-11-10"
                        className="rounded-lg border border-forest-200 bg-white p-2 text-xs text-forest-900 dark:border-forest-700 dark:bg-forest-950 dark:text-white"
                      />
                      <input
                        type="date"
                        defaultValue="2027-03-25"
                        className="rounded-lg border border-forest-200 bg-white p-2 text-xs text-forest-900 dark:border-forest-700 dark:bg-forest-950 dark:text-white"
                      />
                    </div>
                  </div>
                </div>

                <div className="rounded-lg bg-emerald-50 p-3 text-xs text-emerald-900 dark:bg-forest-950 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-800">
                  <div className="flex justify-between font-bold">
                    <span>Farmer Premium Due:</span>
                    <span>₹{calculations.farmerPremium.toLocaleString()}</span>
                  </div>
                  <span className="text-[10px] text-forest-500 block mt-0.5">
                    (Government covers ₹{calculations.govtSubsidy.toLocaleString()})
                  </span>
                </div>

                <div className="flex justify-end gap-2 pt-2 border-t border-forest-100 dark:border-forest-800">
                  <button
                    type="button"
                    onClick={() => setIsApplyModalOpen(false)}
                    className="rounded-lg border border-forest-200 px-4 py-2 text-xs font-semibold text-forest-700 dark:border-forest-700 dark:text-forest-300"
                  >
                    Cancel
                  </button>
                  <button
                    type="submit"
                    className="rounded-lg bg-emerald-600 px-5 py-2 text-xs font-semibold text-white shadow-xs hover:bg-emerald-700"
                  >
                    Confirm & Enroll Policy
                  </button>
                </div>
              </form>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
