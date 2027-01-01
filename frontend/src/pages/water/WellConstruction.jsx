import { useState, useMemo } from 'react'
import {
  Compass,
  Waves,
  Hammer,
  Clock,
  Layers,
  Calculator,
  ShieldCheck,
  CheckCircle2,
  FileText,
  BadgeIndianRupee,
  PhoneCall,
  Sparkles,
  ArrowRight,
  AlertCircle,
} from 'lucide-react'
import { intake } from '../../services'
import { normalizeError } from '../../services/api'
import { useAuth } from '../../context/AuthContext'
import { rememberIntakeRef } from '../../utils/intakeRefs'

export default function WellConstruction() {
  const { user } = useAuth()
  const [diameter, setDiameter] = useState(15) // feet
  const [depth, setDepth] = useState(40) // feet
  const [constructionType, setConstructionType] = useState('rcc_rings') // 'rcc_rings' | 'brick_masonry' | 'stone_masonry'
  const [soilType, setSoilType] = useState('medium') // 'soft' | 'medium' | 'rocky'
  const [needPumpSetup, setNeedPumpSetup] = useState(true)
  const [isModalOpen, setIsModalOpen] = useState(false)
  const [farmerName, setFarmerName] = useState(() =>
    user ? `${user.first_name || ''} ${user.last_name || ''}`.trim() || user.username : '',
  )
  const [phone, setPhone] = useState('')
  const [farmLocation, setFarmLocation] = useState('')
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [submitError, setSubmitError] = useState('')
  const [bookingRef, setBookingRef] = useState(null)

  // Calculations
  const calculations = useMemo(() => {
    const radius = diameter / 2
    // Volume in cubic feet: V = pi * r^2 * h
    const volumeCuFt = Math.PI * radius * radius * depth
    // 1 cu.ft = 28.3168 Liters
    const totalLiters = Math.round(volumeCuFt * 28.3168)
    const lakhLiters = (totalLiters / 100000).toFixed(2)
    const tankerEquivalent = Math.round(totalLiters / 5000) // 5000L standard tanker

    // Base excavation calculation
    // Excavated soil volume = volumeCuFt
    let excavationRatePerCuFt = 6 // soft
    if (soilType === 'medium') excavationRatePerCuFt = 9
    if (soilType === 'rocky') excavationRatePerCuFt = 16 // requires compressor breaker

    const excavationCost = Math.round(volumeCuFt * excavationRatePerCuFt)

    // Materials & Labour based on Construction Method
    let materialCost = 0
    let masonLabourCost = 0
    let estimatedDays = 0
    let materialsList = []

    if (constructionType === 'rcc_rings') {
      const ringHeight = 2.5 // ft per ring
      const numRings = Math.ceil(depth / ringHeight)
      const costPerRing = diameter <= 12 ? 3200 : diameter <= 16 ? 4800 : 6800
      const totalRingsCost = numRings * costPerRing
      const cementBags = Math.round(numRings * 1.5)
      const sandGravelCost = 14000
      const bottomFilterBed = 9000 // coarse gravel at well base to prevent mud

      materialCost = totalRingsCost + cementBags * 380 + sandGravelCost + bottomFilterBed
      masonLabourCost = numRings * 950 + 12000 // crane + lowering crew
      estimatedDays = soilType === 'rocky' ? 14 : soilType === 'medium' ? 9 : 7

      materialsList = [
        `${numRings} Heavy Precast RCC Well Rings (${diameter} ft dia x 2.5 ft height)`,
        `${cementBags} Cement Bags (PPC 53 Grade for collar joining & plaster)`,
        'Bottom Filter Bed (Coarse river gravel & stone chips 2 truckloads)',
        'RCC Safety Top Parapet & Pulley/Pump mounting beams',
        'Crane & lowering pulley harness setup',
      ]
    } else if (constructionType === 'brick_masonry') {
      const circumference = Math.PI * diameter
      const wallThickness = 1.25 // 15 inches standard circular well wall
      const wallVolumeCuFt = circumference * wallThickness * depth
      const numBricks = Math.round(wallVolumeCuFt * 13.5)
      const cementBags = Math.round(wallVolumeCuFt * 0.22)
      const sandTonne = Math.round(wallVolumeCuFt * 0.04)

      const brickCost = numBricks * 9
      const cementCost = cementBags * 380
      const sandCost = sandTonne * 1400
      materialCost = brickCost + cementCost + sandCost + 12000

      masonLabourCost = Math.round(depth * diameter * 90)
      estimatedDays = soilType === 'rocky' ? 24 : soilType === 'medium' ? 18 : 14

      materialsList = [
        `${numBricks.toLocaleString()} First-Class Red Clay Bricks (Water-resistant baked)`,
        `${cementBags} Bags Cement (53 Grade)`,
        `${sandTonne} Tonnes Washed River Sand for circular mortar joints`,
        'Underground Curb Ring (Reinforced concrete cutting shoe at bottom)',
        'Internal waterproof plastering with Dr. Fixit chemical compound',
      ]
    } else {
      // Stone / Boulder Masonry
      materialCost = Math.round(volumeCuFt * 14) + 20000
      masonLabourCost = Math.round(depth * diameter * 110)
      estimatedDays = soilType === 'rocky' ? 26 : 20
      materialsList = [
        'Dressed Hard Basalt/Granite Building Stones (6 to 8 truckloads)',
        '140 Bags Cement (Heavy Hydraulic mix)',
        '40 Tonnes Coarse River Sand & Crusher metal',
        'Top reinforced RCC Cap beam with stainless steel ladder rungs',
      ]
    }

    const pumpSetupCost = needPumpSetup ? 38000 : 0 // 5HP submersible with delivery pipe & cable
    const totalGrossCost = excavationCost + materialCost + masonLabourCost + pumpSetupCost

    // Government Subsidy Estimate (PMKSY Farm Dugwell / Jal Shakti Mission)
    // Up to 50% or max ₹1,20,000 for dugwells
    const subsidyAmount = Math.min(Math.round(totalGrossCost * 0.45), 120000)
    const netFarmerCost = totalGrossCost - subsidyAmount

    return {
      volumeCuFt: Math.round(volumeCuFt),
      totalLiters,
      lakhLiters,
      tankerEquivalent,
      excavationCost,
      materialCost,
      masonLabourCost,
      pumpSetupCost,
      totalGrossCost,
      subsidyAmount,
      netFarmerCost,
      estimatedDays,
      materialsList,
    }
  }, [diameter, depth, constructionType, soilType, needPumpSetup])

  const handleBooking = async (e) => {
    e.preventDefault()
    if (isSubmitting) return
    setIsSubmitting(true)
    setSubmitError('')
    try {
      const created = await intake.infrastructure.submit({
        request_type: 'well',
        farmer_name: farmerName.trim(),
        phone: phone.trim(),
        location: farmLocation.trim(),
        summary: `${diameter}ft × ${depth}ft Well (${constructionType.replace('_', ' ')})`,
        estimated_cost: calculations.netFarmerCost,
        details: {
          diameter_ft: diameter,
          depth_ft: depth,
          construction_type: constructionType,
          soil_type: soilType,
          need_pump_setup: needPumpSetup,
          total_liters: calculations.totalLiters,
          estimated_days: calculations.estimatedDays,
        },
      })
      rememberIntakeRef('infrastructure', created.reference_code)
      setBookingRef(created.reference_code)
    } catch (err) {
      setSubmitError(normalizeError(err).message)
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <div className="space-y-6">
      {/* Hero Banner */}
      <div className="rounded-2xl bg-gradient-to-r from-forest-900 via-forest-800 to-emerald-950 p-6 md:p-8 text-white shadow-lg">
        <div className="max-w-3xl">
          <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-500/20 px-3 py-1 text-xs font-semibold text-emerald-300 backdrop-blur-xs">
            <Waves size={14} />
            Farm Water Independence (कुआं निर्माण)
          </span>
          <h1 className="mt-3 text-2xl md:text-3xl font-extrabold tracking-tight">
            Well Construction (Kuvo) Estimator & Packages 💧
          </h1>
          <p className="mt-2 text-sm md:text-base text-forest-100/90 leading-relaxed">
            Stop relying on others for irrigation water. Enter your desired well dimensions to instantly calculate total water storage in Litres, exact raw materials required, labour and excavation costs, construction timeline, and available government dugwell subsidies.
          </p>
        </div>
      </div>

      {/* Main Grid: Parameters on Left, Calculated Blueprint on Right */}
      <div className="grid gap-6 lg:grid-cols-12">
        {/* Left Form: Dimension & Soil Selectors (5 cols) */}
        <div className="space-y-6 lg:col-span-5">
          <div className="rounded-xl border border-forest-200 bg-white p-5 shadow-xs dark:border-forest-800 dark:bg-forest-900 space-y-5">
            <h2 className="text-base font-bold text-forest-900 dark:text-white flex items-center gap-2 border-b border-forest-100 pb-3 dark:border-forest-800">
              <Calculator size={18} className="text-emerald-600" />
              Enter Well Specifications
            </h2>

            {/* 1. Diameter Slider */}
            <div>
              <div className="flex items-center justify-between text-xs font-semibold text-forest-800 dark:text-forest-200 mb-1">
                <span>Well Diameter / Width (व्यास)</span>
                <span className="rounded-md bg-emerald-100 px-2 py-0.5 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-200">
                  {diameter} Feet ({(diameter * 0.3048).toFixed(1)} m)
                </span>
              </div>
              <input
                type="range"
                min="10"
                max="30"
                step="1"
                value={diameter}
                onChange={(e) => setDiameter(Number(e.target.value))}
                className="w-full accent-emerald-600 cursor-pointer"
              />
              <div className="flex justify-between text-[10px] text-forest-400">
                <span>10 ft (Compact)</span>
                <span>15 ft (Standard)</span>
                <span>20 ft (Large)</span>
                <span>30 ft (Mega)</span>
              </div>
            </div>

            {/* 2. Depth Slider */}
            <div>
              <div className="flex items-center justify-between text-xs font-semibold text-forest-800 dark:text-forest-200 mb-1">
                <span>Well Depth (गहराई)</span>
                <span className="rounded-md bg-emerald-100 px-2 py-0.5 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-200">
                  {depth} Feet ({(depth * 0.3048).toFixed(1)} m)
                </span>
              </div>
              <input
                type="range"
                min="20"
                max="80"
                step="5"
                value={depth}
                onChange={(e) => setDepth(Number(e.target.value))}
                className="w-full accent-emerald-600 cursor-pointer"
              />
              <div className="flex justify-between text-[10px] text-forest-400">
                <span>20 ft (Shallow)</span>
                <span>40 ft (Standard)</span>
                <span>60 ft (Deep)</span>
                <span>80 ft (Max)</span>
              </div>
            </div>

            {/* 3. Construction Method */}
            <div>
              <label className="block text-xs font-semibold text-forest-800 dark:text-forest-200 mb-2">
                Construction Method (निर्माण प्रकार)
              </label>
              <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
                {[
                  { id: 'rcc_rings', name: 'Precast RCC Rings', sub: 'Fastest & Safest' },
                  { id: 'brick_masonry', name: 'Red Brick Masonry', sub: 'Traditional' },
                  { id: 'stone_masonry', name: 'Stone Masonry', sub: 'For Rocky Areas' },
                ].map((m) => (
                  <button
                    key={m.id}
                    type="button"
                    onClick={() => setConstructionType(m.id)}
                    className={`rounded-lg border p-2.5 text-left transition-all ${
                      constructionType === m.id
                        ? 'border-emerald-600 bg-emerald-50 text-emerald-900 ring-2 ring-emerald-500/30 dark:bg-forest-800 dark:text-white dark:border-emerald-500'
                        : 'border-forest-200 bg-white text-forest-700 hover:border-forest-300 dark:border-forest-700 dark:bg-forest-950 dark:text-forest-300'
                    }`}
                  >
                    <p className="text-xs font-bold leading-tight">{m.name}</p>
                    <p className="text-[10px] text-forest-500 dark:text-forest-400 mt-0.5">{m.sub}</p>
                  </button>
                ))}
              </div>
            </div>

            {/* 4. Soil / Ground Strata */}
            <div>
              <label className="block text-xs font-semibold text-forest-800 dark:text-forest-200 mb-2">
                Soil / Underground Strata (मिट्टी की बनावट)
              </label>
              <div className="grid grid-cols-3 gap-2">
                {[
                  { id: 'soft', label: 'Soft Alluvial / Clay', desc: 'Easy JCB digging' },
                  { id: 'medium', label: 'Murrum / Mixed Gravel', desc: 'Standard digging' },
                  { id: 'rocky', label: 'Hard Basalt Rock', desc: 'Needs breaker/compressor' },
                ].map((s) => (
                  <button
                    key={s.id}
                    type="button"
                    onClick={() => setSoilType(s.id)}
                    className={`rounded-lg border p-2 text-left transition-all ${
                      soilType === s.id
                        ? 'border-emerald-600 bg-emerald-50 text-emerald-900 ring-1 ring-emerald-500 dark:bg-forest-800 dark:text-white'
                        : 'border-forest-200 bg-white text-forest-700 dark:border-forest-700 dark:bg-forest-950 dark:text-forest-300'
                    }`}
                  >
                    <p className="text-[11px] font-bold">{s.label}</p>
                    <p className="text-[9px] text-forest-500 dark:text-forest-400">{s.desc}</p>
                  </button>
                ))}
              </div>
            </div>

            {/* 5. Submersible Pump Package toggle */}
            <div className="rounded-lg border border-forest-200 bg-forest-50 p-3 dark:border-forest-700 dark:bg-forest-950">
              <label className="flex items-center justify-between text-xs font-semibold text-forest-800 dark:text-forest-200 cursor-pointer">
                <span>Include 5HP Open-Well Submersible Pump & Cable?</span>
                <input
                  type="checkbox"
                  checked={needPumpSetup}
                  onChange={(e) => setNeedPumpSetup(e.target.checked)}
                  className="h-4 w-4 rounded-sm border-forest-300 text-emerald-600 focus:ring-emerald-500"
                />
              </label>
              {needPumpSetup && (
                <p className="mt-1 text-[11px] text-emerald-700 dark:text-emerald-400">
                  + ₹38,000 for 5HP stainless steel open-well submersible pump + 3-core copper cable + 2.5-inch column pipe.
                </p>
              )}
            </div>

            {/* Geological Survey Info */}
            <div className="rounded-lg bg-emerald-50/70 p-3 text-xs text-emerald-900 dark:bg-forest-950 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-800 flex items-start gap-2">
              <Sparkles size={16} className="mt-0.5 shrink-0 text-emerald-600" />
              <span>
                <strong>Hydro-Geologist Advice:</strong> A groundwater resistivity survey will be conducted on your farm before excavation to pinpoint the exact underground water vein.
              </span>
            </div>
          </div>
        </div>

        {/* Right Output: Water Storage Capacity, Materials, Time, and Turnkey Quote (7 cols) */}
        <div className="space-y-6 lg:col-span-7">
          {/* Water Storage Card */}
          <div className="rounded-xl border border-emerald-300 bg-gradient-to-r from-emerald-600 to-forest-800 p-6 text-white shadow-md">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <div className="flex h-10 w-10 items-center justify-center rounded-full bg-white/20 backdrop-blur-xs">
                  <Waves size={22} className="text-white" />
                </div>
                <div>
                  <h3 className="text-sm font-semibold text-emerald-100">Calculated Water Storage Capacity</h3>
                  <p className="text-2xl md:text-3xl font-extrabold">{calculations.totalLiters.toLocaleString()} Litres</p>
                </div>
              </div>
              <div className="text-right">
                <span className="rounded-full bg-white/20 px-3 py-1 text-xs font-bold backdrop-blur-xs">
                  ≈ {calculations.lakhLiters} Lakh Litres
                </span>
                <p className="mt-1 text-xs text-emerald-100">
                  Equal to <strong>{calculations.tankerEquivalent} Tankers</strong> (5,000L each)
                </p>
              </div>
            </div>

            <div className="mt-4 grid grid-cols-2 sm:grid-cols-3 gap-2 border-t border-white/20 pt-3 text-xs text-emerald-100">
              <div>
                <span className="block opacity-80">Dimensions:</span>
                <strong className="text-white">{diameter} ft Dia × {depth} ft Depth</strong>
              </div>
              <div>
                <span className="block opacity-80">Excavation Volume:</span>
                <strong className="text-white">{calculations.volumeCuFt.toLocaleString()} cu. ft</strong>
              </div>
              <div>
                <span className="block opacity-80">Estimated Timeline:</span>
                <strong className="text-white">{calculations.estimatedDays} Working Days</strong>
              </div>
            </div>
          </div>

          {/* Raw Materials & Cost Breakdown Grid */}
          <div className="grid gap-4 sm:grid-cols-2">
            {/* Raw Material Requirements */}
            <div className="rounded-xl border border-forest-200 bg-white p-4 shadow-xs dark:border-forest-800 dark:bg-forest-900">
              <h4 className="text-xs font-bold text-forest-900 dark:text-white flex items-center gap-1.5 border-b border-forest-100 pb-2 dark:border-forest-800">
                <Layers size={15} className="text-emerald-600" />
                Required Raw Materials (कच्ची सामग्री)
              </h4>
              <ul className="mt-3 space-y-2 text-xs text-forest-700 dark:text-forest-300">
                {calculations.materialsList.map((item, idx) => (
                  <li key={idx} className="flex items-start gap-1.5">
                    <span className="text-emerald-600 font-bold">✓</span>
                    <span>{item}</span>
                  </li>
                ))}
              </ul>
              <div className="mt-3 pt-2 border-t border-forest-100 dark:border-forest-800 text-xs font-semibold text-forest-800 dark:text-forest-200 flex justify-between">
                <span>Material Cost:</span>
                <span className="text-emerald-700 dark:text-emerald-400">
                  ₹{calculations.materialCost.toLocaleString()}
                </span>
              </div>
            </div>

            {/* Labour & Excavation Breakdown */}
            <div className="rounded-xl border border-forest-200 bg-white p-4 shadow-xs dark:border-forest-800 dark:bg-forest-900">
              <h4 className="text-xs font-bold text-forest-900 dark:text-white flex items-center gap-1.5 border-b border-forest-100 pb-2 dark:border-forest-800">
                <Hammer size={15} className="text-emerald-600" />
                Excavation & Labour Charges (मजदूरी)
              </h4>
              <div className="mt-3 space-y-2 text-xs text-forest-700 dark:text-forest-300">
                <div className="flex justify-between">
                  <span>Excavation ({soilType === 'rocky' ? 'JCB + Rock Breaker' : 'JCB Excavator'}):</span>
                  <span className="font-semibold text-forest-900 dark:text-white">
                    ₹{calculations.excavationCost.toLocaleString()}
                  </span>
                </div>
                <div className="flex justify-between">
                  <span>Mason & Ring Lowering Team:</span>
                  <span className="font-semibold text-forest-900 dark:text-white">
                    ₹{calculations.masonLabourCost.toLocaleString()}
                  </span>
                </div>
                {needPumpSetup && (
                  <div className="flex justify-between">
                    <span>5HP Pump & Electrical Hookup:</span>
                    <span className="font-semibold text-forest-900 dark:text-white">
                      ₹{calculations.pumpSetupCost.toLocaleString()}
                    </span>
                  </div>
                )}
                <div className="flex justify-between items-center pt-2 border-t border-forest-100 dark:border-forest-800">
                  <span className="font-bold text-forest-900 dark:text-white flex items-center gap-1">
                    <Clock size={13} className="text-emerald-600" /> Completion Time:
                  </span>
                  <span className="font-bold text-emerald-700 dark:text-emerald-400">
                    {calculations.estimatedDays} Days
                  </span>
                </div>
              </div>
            </div>
          </div>

          {/* Financial Summary & Turnkey Package Box */}
          <div className="rounded-xl border border-forest-200 bg-white p-5 shadow-xs dark:border-forest-800 dark:bg-forest-900 space-y-3">
            <h4 className="text-sm font-bold text-forest-900 dark:text-white">
              Financial Summary & Government Subsidy
            </h4>

            <div className="space-y-1.5 text-xs">
              <div className="flex justify-between text-forest-600 dark:text-forest-400">
                <span>Total Estimated Project Cost (Gross):</span>
                <span className="font-semibold text-forest-900 dark:text-white">
                  ₹{calculations.totalGrossCost.toLocaleString()}
                </span>
              </div>
              <div className="flex justify-between text-emerald-700 dark:text-emerald-400 bg-emerald-50 p-2 rounded-lg dark:bg-emerald-950/40 font-semibold">
                <span>Govt Dugwell Subsidy (Jal Shakti / PMKSY):</span>
                <span>- ₹{calculations.subsidyAmount.toLocaleString()}</span>
              </div>
              <div className="border-t border-forest-200 dark:border-forest-800 pt-2 flex justify-between items-baseline">
                <div>
                  <span className="block text-sm font-extrabold text-forest-900 dark:text-white">
                    Net Farmer Contribution
                  </span>
                  <span className="text-[11px] text-forest-500">Includes materials, labour, excavation & delivery</span>
                </div>
                <span className="text-2xl font-black text-emerald-700 dark:text-emerald-400">
                  ₹{calculations.netFarmerCost.toLocaleString()}
                </span>
              </div>
            </div>

            <div className="pt-2 flex flex-col sm:flex-row gap-3">
              <button
                type="button"
                onClick={() => {
                  setBookingRef(null)
                  setSubmitError('')
                  setIsModalOpen(true)
                }}
                className="flex-1 inline-flex items-center justify-center gap-2 rounded-xl bg-emerald-600 py-3 text-xs font-bold text-white shadow-md hover:bg-emerald-700 transition"
              >
                <span>Book Free Geological Water Point Survey</span>
                <ArrowRight size={15} />
              </button>
            </div>

            <div className="flex items-center justify-center gap-1.5 text-[11px] text-forest-500">
              <ShieldCheck size={14} className="text-emerald-600" />
              <span>Certified Water Diviner + High-Tensile Concrete Quality Guarantee</span>
            </div>
          </div>
        </div>
      </div>

      {/* Booking Site Survey Modal */}
      {isModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4 backdrop-blur-xs animate-in fade-in">
          <div className="w-full max-w-md rounded-2xl bg-white p-6 shadow-2xl dark:bg-forest-900 border border-emerald-300 dark:border-forest-700">
            <h3 className="text-base font-bold text-forest-900 dark:text-white flex items-center gap-2">
              <Waves className="text-emerald-600" />
              Book Well Construction & Water Point Survey
            </h3>
            <p className="text-xs text-forest-600 dark:text-forest-400 mt-1">
              Well Dimensions: <strong>{diameter} ft Diameter × {depth} ft Depth</strong> ({constructionType.replace('_', ' ').toUpperCase()}).
            </p>

            {bookingRef ? (
              <div className="my-6 rounded-xl bg-emerald-50 p-4 text-center dark:bg-emerald-950/40 border border-emerald-300 dark:border-emerald-700 space-y-2">
                <CheckCircle2 size={36} className="mx-auto text-emerald-600" />
                <h4 className="font-bold text-emerald-900 dark:text-emerald-200 text-sm">Site Survey Scheduled!</h4>
                <p className="text-xs text-emerald-700 dark:text-emerald-300">
                  Survey Ticket: <strong>{bookingRef}</strong>
                </p>
                <p className="text-[11px] text-forest-600 dark:text-forest-400">
                  Saved to AgriSathi database. Our certified groundwater surveyor will contact you to inspect your farm.
                </p>
                <button
                  type="button"
                  onClick={() => setIsModalOpen(false)}
                  className="mt-2 rounded-lg bg-emerald-600 px-5 py-2 text-xs font-semibold text-white hover:bg-emerald-700"
                >
                  Done
                </button>
              </div>
            ) : (
              <form onSubmit={handleBooking} className="mt-4 space-y-3">
                <div>
                  <label className="block text-xs font-semibold text-forest-700 dark:text-forest-300 mb-1">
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
                  <label className="block text-xs font-semibold text-forest-700 dark:text-forest-300 mb-1">
                    Contact Phone Number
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

                <div>
                  <label className="block text-xs font-semibold text-forest-700 dark:text-forest-300 mb-1">
                    Farm Location (Survey No. / Village)
                  </label>
                  <input
                    type="text"
                    required
                    placeholder="Survey No. 42, Anand Taluka"
                    value={farmLocation}
                    onChange={(e) => setFarmLocation(e.target.value)}
                    className="w-full rounded-lg border border-forest-200 bg-white p-2 text-xs text-forest-900 dark:border-forest-700 dark:bg-forest-950 dark:text-white"
                  />
                </div>

                <div className="rounded-lg bg-forest-50 p-3 text-xs text-forest-700 dark:bg-forest-950 dark:text-forest-300 border border-forest-100 dark:border-forest-800">
                  <div className="flex justify-between">
                    <span>Estimated Net Investment:</span>
                    <strong className="text-emerald-700 dark:text-emerald-400">
                      ₹{calculations.netFarmerCost.toLocaleString()}
                    </strong>
                  </div>
                  <span className="text-[10px] text-forest-500 block mt-0.5">
                    Storage: {calculations.totalLiters.toLocaleString()} Litres ({calculations.tankerEquivalent} Tankers)
                  </span>
                </div>

                {submitError && (
                  <p className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700" role="alert">
                    {submitError}
                  </p>
                )}

                <div className="flex justify-end gap-2 pt-2">
                  <button
                    type="button"
                    onClick={() => setIsModalOpen(false)}
                    className="rounded-lg border border-forest-200 px-4 py-2 text-xs font-semibold text-forest-700 dark:border-forest-700 dark:text-forest-300"
                  >
                    Cancel
                  </button>
                  <button
                    type="submit"
                    disabled={isSubmitting}
                    className="rounded-lg bg-emerald-600 px-5 py-2 text-xs font-semibold text-white shadow-xs hover:bg-emerald-700 disabled:opacity-50"
                  >
                    {isSubmitting ? 'Saving Survey Request…' : 'Confirm Survey Appointment'}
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
