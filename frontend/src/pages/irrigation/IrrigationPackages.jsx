import { useState, useMemo } from 'react'
import {
  Droplets,
  Zap,
  Wrench,
  Layers,
  Calculator,
  ShieldCheck,
  CheckCircle2,
  Sparkles,
  ArrowRight,
  Sun,
  FileCheck2,
  BadgeIndianRupee,
  PhoneCall,
  Clock,
} from 'lucide-react'
import { intake } from '../../services'
import { normalizeError } from '../../services/api'
import { useAuth } from '../../context/AuthContext'
import { rememberIntakeRef } from '../../utils/intakeRefs'

const IRRIGATION_METHODS = [
  {
    id: 'drip-inline',
    name: 'Inline Drip Irrigation (टपक सिंचाई)',
    tagline: 'Best for Row Crops, Cotton, Sugarcane, Vegetables & Banana',
    waterSaving: '60% - 70%',
    yieldIncrease: '30% - 40%',
    badge: 'Most Popular',
    badgeColor: 'bg-emerald-600 text-white',
    image: 'https://images.unsplash.com/photo-1563514227147-6d2ff665a6a0?auto=format&fit=crop&w=800&q=80',
    basePerAcre: 38000,
    packages: {
      basic: {
        title: 'Basic Manual Drip Kit',
        pricePerAcre: 32000,
        rawMaterials: [
          '63mm / 75mm PVC Main & Submain line (120 meters)',
          '16mm Class II UV Stabilized Lateral Tubes (3,800 meters)',
          'Inbuilt Emitters (0.4m or 0.6m spacing, 2.4 LPH flow)',
          'Screen Filter (20 m³/hr capacity)',
          'Manual Ball Valves & Flush Valves set',
        ],
        labour: 'Trench excavation (1.5 ft depth), pipe laying, punching, and leak test (approx. ₹5,500/acre included)',
        waterSetup: 'Borewell or Canal pump suction assembly with Non-Return Valve (NRV)',
        electricitySetup: 'Connection to existing electric motor starter panel with manual overload fuse',
      },
      standard: {
        title: 'Standard Fertigation Drip Kit',
        pricePerAcre: 42000,
        rawMaterials: [
          'Heavy Duty ISI Mark 75mm PVC Mainlines (140 meters)',
          '16mm Cylindrical Dripline with Clog-Resistant Emitters (4,200 meters)',
          'Dual Disc Filter (25 m³/hr capacity with backwash manifold)',
          'Venturi Fertilizer Injector Unit (2-inch manifold with suction tube)',
          'Vacuum & Air Release Safety Valves set',
        ],
        labour: 'Complete turnkey installation, trench digging, pressure testing and 1-year calibration (₹7,500/acre included)',
        waterSetup: 'Integrated intake with Sand Separator hydrocyclone filter & heavy header unit',
        electricitySetup: 'Heavy-duty digital electric starter with dry-run protection and phase-preventer',
      },
      smartIot: {
        title: 'Smart Solar IoT Automated Drip',
        pricePerAcre: 68000,
        rawMaterials: [
          'Premium Virgin Grade 16mm Pressure-Compensating Dripline (4,500 meters)',
          'Automatic Self-Cleaning Screen & Media Filter assembly',
          'Motorized Solenoid Section Valves (4 zones)',
          'LoRa Wireless Soil Moisture & Temperature Probes (2 units/acre)',
          'Fertigation Dosing Pump with EC/pH sensor integration',
        ],
        labour: 'Specialist agronomy engineer survey, IoT node calibration, turnkey trenching & app setup (₹11,000/acre included)',
        waterSetup: 'Automated pressure regulating valve unit with ultrasonic water flow meter',
        electricitySetup: 'Solar DC Dual-Drive controller with hybrid grid switch & smartphone GSM remote on/off pump controller',
      },
    },
  },
  {
    id: 'sprinkler-portable',
    name: 'Overhead Sprinkler System (फव्वारा सिंचाई)',
    tagline: 'Best for Wheat, Mustard, Gram, Groundnut, Soybean & Pulses',
    waterSaving: '40% - 50%',
    yieldIncrease: '20% - 25%',
    badge: 'High Field Coverage',
    badgeColor: 'bg-teal-700 text-white',
    image: 'https://images.unsplash.com/photo-1589923188900-85dae523342b?auto=format&fit=crop&w=800&q=80',
    basePerAcre: 24000,
    packages: {
      basic: {
        title: 'Portable HDPE Sprinkler Kit',
        pricePerAcre: 22000,
        rawMaterials: [
          '63mm Quick-Coupler HDPE Pipes (30 pipes of 6 meters = 180m)',
          'Brass Rotary Impact Sprinkler Nozzles (12 nozzles, 12m radius)',
          'Riser pipes with Foot Batten stabilizers (12 units)',
          'Quick Bend, Tee, End Cap, and Rubber Ring seals set',
        ],
        labour: 'Field assembly demonstration and alignment (₹3,000/acre included)',
        waterSetup: 'Quick-fit flange adapter to existing farm pump outlet (2.5 to 3 kg/cm² pressure)',
        electricitySetup: 'Connects with existing 5HP or 7.5HP agriculture electric motor pump',
      },
      standard: {
        title: 'Semi-Permanent High-Uniformity Kit',
        pricePerAcre: 29000,
        rawMaterials: [
          '75mm Class 1 ISI HDPE Sprinkler Pipes (36 pipes = 216m)',
          'Heavy Duty Dual-Nozzle Impact Sprinklers (16 units with 14m radius)',
          'Galvanized MS Riser Pipes (1.2m height) for tall crops',
          'Pressure Relief Valve & T-clamp connectors',
        ],
        labour: 'Pipeline layout planning, pressure calibration and fitting (₹4,500/acre included)',
        waterSetup: 'High-pressure booster manifold with glycerin-filled pressure gauge',
        electricitySetup: 'Direct starter integration with auto-cut timer for nocturnal irrigation',
      },
      smartIot: {
        title: 'Automated Zone Sprinkler with Solar Pump',
        pricePerAcre: 49000,
        rawMaterials: [
          'Underground PVC Submain + Pop-up Riser Sprinklers',
          'Solenoid Valves for alternating quadrant irrigation (reduces pump load)',
          'High efficiency Nelson-type rotary nozzles (18m spray circle)',
          'Micro-weather wind & rain sensor (prevents spraying in heavy wind)',
        ],
        labour: 'Underground trenching, electro-fusion pipe joints, automation commissioning (₹8,000/acre included)',
        waterSetup: 'Automated 2-way valve shifting unit between zones',
        electricitySetup: 'Solar pump VFD integration with automated cycle scheduler on mobile phone',
      },
    },
  },
  {
    id: 'raingun',
    name: 'High-Pressure Rain Gun System (रेन गन)',
    tagline: 'Best for Sugarcane, Maize, Fodder & Large Open Acreages',
    waterSaving: '45% - 55%',
    yieldIncrease: '25% - 30%',
    badge: 'Covers 1.5 Acre Per Gun',
    badgeColor: 'bg-emerald-800 text-white',
    image: 'https://images.unsplash.com/photo-1500937386664-56d1dfef3854?auto=format&fit=crop&w=800&q=80',
    basePerAcre: 28000,
    packages: {
      basic: {
        title: 'Single 1.5-inch Heavy Rain Gun Kit',
        pricePerAcre: 25000,
        rawMaterials: [
          '1.5-inch Gear-Driven Rain Gun (30-35 meter spray radius, 360° or sector)',
          'Heavy MS Tripod Stand with leveling stakes',
          '75mm Quick-Coupler High Pressure HDPE Pipes (20 pipes = 120m)',
          'Brass quick-latch connection coupling and hose',
        ],
        labour: 'Tripod assembly, nozzle selection and pressure check (₹3,500 included)',
        waterSetup: 'Connects to minimum 5HP pump delivery port (requires 3 to 4.5 kg/cm² pressure)',
        electricitySetup: 'Standard star-delta starter panel connection with voltage indicator',
      },
      standard: {
        title: 'Twin Rain Gun Dual-Shift Package',
        pricePerAcre: 35000,
        rawMaterials: [
          'Two 1.5-inch Dual Nozzle Rain Guns with adjustable stream breaker',
          '2 Heavy Duty Wheeled Trolley Stands for effortless 1-person shifting',
          '90mm High-Pressure Delivery Pipes (180 meters)',
          'High Pressure Butterfly Valve with pressure dial',
        ],
        labour: 'High pressure line assembly and spray trajectory balancing (₹5,000 included)',
        waterSetup: 'Dual port header with quick release camlock fittings',
        electricitySetup: 'Heavy 7.5HP/10HP motor starter with thermal overload relay',
      },
      smartIot: {
        title: 'Automated Solar Rain Gun System',
        pricePerAcre: 58000,
        rawMaterials: [
          'Two Automated Sector Rain Guns with electronic angle indexing',
          'Subsurface 90mm HDPE pipeline with underground hydrants',
          'Auto-sequencing wireless valves for sequential quadrant operation',
        ],
        labour: 'Full excavation, underground line laying, and telemetry setup (₹9,500 included)',
        waterSetup: 'Dedicated pressure sustain valve and automatic backwash filtration unit',
        electricitySetup: 'Solar VFD controller with automatic start at peak sun irradiance',
      },
    },
  },
  {
    id: 'subsurface-drip',
    name: 'Sub-Surface Drip Irrigation - SDI (भूमिगत ड्रिप)',
    tagline: 'Permanent Underground Drip for Sugarcane, Cotton & Orchard Crops',
    waterSaving: '75% - 85%',
    yieldIncrease: '35% - 50%',
    badge: 'Zero Evaporation Loss',
    badgeColor: 'bg-green-800 text-white',
    image: 'https://images.unsplash.com/photo-1595974482597-4b8da8879bc5?auto=format&fit=crop&w=800&q=80',
    basePerAcre: 52000,
    packages: {
      basic: {
        title: 'Root-Zone Subsurface Basic',
        pricePerAcre: 46000,
        rawMaterials: [
          'Anti-Root Intrusion Copper-Shield Dripline (depth 20-30cm, 4,000m)',
          '75mm Underground PVC Mainline & Submain with Flush manifold',
          'Continuous Air Release Vacuum Breaker valves',
          'Screen Filter with pressure differential gauge',
        ],
        labour: 'Subsurface tractor ripper laying, soil compaction, and flow validation (₹8,000 included)',
        waterSetup: 'Direct connection with secondary disc filter to ensure zero underground clogging',
        electricitySetup: 'Dedicated control panel with dry-run protection sensor',
      },
      standard: {
        title: 'Commercial SDI Fertigation Package',
        pricePerAcre: 58000,
        rawMaterials: [
          'Rootguard Anti-Siphon Anti-Root 16mm Dripline (4,500m)',
          'Automatic Disc Filter (30 m³/hr) with backflush valve',
          'Chemical & Acid Treatment Injection Manifold for periodic flushing',
          'Soil moisture tensiometer for root-zone moisture tracking',
        ],
        labour: 'Laser-guided depth laying, pressure testing, soil calibration (₹10,000 included)',
        waterSetup: 'Hydrocyclone sand separator + secondary disc filter with automatic flush',
        electricitySetup: 'Smart controller panel with auto-flushing timer and low pressure warning',
      },
      smartIot: {
        title: 'Smart AI Precision Root-Zone Irrigation',
        pricePerAcre: 84000,
        rawMaterials: [
          'Multi-depth telemetry sensors (15cm, 30cm, 60cm soil depth profile)',
          'Variable Rate Automated Drip distribution manifold',
          'Solar DC Powered booster pump integration',
          'AgriSathi AI Twin Cloud link for automated transpiration-based watering',
        ],
        labour: 'Turnkey agronomy engineering, sensor calibration, and 2-year warranty support (₹14,000 included)',
        waterSetup: 'Precision pressure compensating station with ultrasonic flow measurement',
        electricitySetup: 'Hybrid Solar-Grid automated inverter panel with mobile app dashboard',
      },
    },
  },
]

export default function IrrigationPackages() {
  const { user } = useAuth()
  const [selectedMethodId, setSelectedMethodId] = useState('drip-inline')
  const [selectedTier, setSelectedTier] = useState('standard')
  const [acres, setAcres] = useState(2)
  const [hasWaterSource, setHasWaterSource] = useState(true)
  const [solarPumpNeeded, setSolarPumpNeeded] = useState(false)
  const [isQuotationModalOpen, setIsQuotationModalOpen] = useState(false)
  const [farmerName, setFarmerName] = useState(() =>
    user ? `${user.first_name || ''} ${user.last_name || ''}`.trim() || user.username : '',
  )
  const [phone, setPhone] = useState('')
  const [village, setVillage] = useState('')
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [submitError, setSubmitError] = useState('')
  const [quoteRef, setQuoteRef] = useState(null)

  const currentMethod = useMemo(
    () => IRRIGATION_METHODS.find((m) => m.id === selectedMethodId) || IRRIGATION_METHODS[0],
    [selectedMethodId]
  )

  const currentPackage = currentMethod.packages[selectedTier] || currentMethod.packages.standard

  // Calculation Breakdown
  const calculations = useMemo(() => {
    const baseCost = currentPackage.pricePerAcre * acres
    const waterExtra = hasWaterSource ? 0 : 25000 // new borewell hookup/pump if needed
    const solarExtra = solarPumpNeeded ? 55000 : 0 // subsidized solar pump hookup
    const totalGross = baseCost + waterExtra + solarExtra

    // Govt Subsidy (PM Krishi Sinchayee Yojana - 55% for small/marginal farmers)
    const subsidyAmount = Math.round(baseCost * 0.55)
    const netFarmerPayable = totalGross - subsidyAmount

    return {
      baseCost,
      waterExtra,
      solarExtra,
      totalGross,
      subsidyAmount,
      netFarmerPayable,
      rawMaterialShare: Math.round(baseCost * 0.65),
      labourShare: Math.round(baseCost * 0.18),
      electricalWaterShare: Math.round(baseCost * 0.17) + waterExtra + solarExtra,
    }
  }, [currentPackage, acres, hasWaterSource, solarPumpNeeded])

  const handleBookSurvey = async (e) => {
    e.preventDefault()
    if (isSubmitting) return
    setIsSubmitting(true)
    setSubmitError('')
    try {
      const created = await intake.infrastructure.submit({
        request_type: 'irrigation',
        farmer_name: farmerName.trim(),
        phone: phone.trim(),
        location: village.trim(),
        summary: `${currentMethod.name} (${currentPackage.title}) · ${acres} Acres`,
        estimated_cost: calculations.netFarmerPayable,
        details: {
          method_id: selectedMethodId,
          package_tier: selectedTier,
          acres,
          has_water_source: hasWaterSource,
          solar_pump_needed: solarPumpNeeded,
          gross_cost: calculations.totalGross,
          subsidy_amount: calculations.subsidyAmount,
        },
      })
      rememberIntakeRef('infrastructure', created.reference_code)
      setQuoteRef(created.reference_code)
    } catch (err) {
      setSubmitError(normalizeError(err).message)
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <div className="space-y-6">
      {/* Hero Banner */}
      <div className="rounded-2xl bg-gradient-to-r from-forest-900 via-forest-800 to-teal-900 p-6 md:p-8 text-white shadow-lg">
        <div className="max-w-3xl">
          <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-500/20 px-3 py-1 text-xs font-semibold text-emerald-300 backdrop-blur-xs">
            <Droplets size={14} />
            Turnkey Smart Irrigation Solution
          </span>
          <h1 className="mt-3 text-2xl md:text-3xl font-extrabold tracking-tight">
            Complete Irrigation Methods & Turnkey Packages 🌱
          </h1>
          <p className="mt-2 text-sm md:text-base text-forest-100/90 leading-relaxed">
            Get all irrigation methods in one place with 100% complete turnkey packages — from raw materials (ISI pipes, filters, emitters) to skilled labour, water source setup, and electricity/solar pump connections with up to 55% - 70% PMKSY government subsidy.
          </p>
        </div>
      </div>

      {/* Method Selection Tabs */}
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {IRRIGATION_METHODS.map((method) => {
          const isSelected = method.id === selectedMethodId
          return (
            <button
              key={method.id}
              type="button"
              onClick={() => setSelectedMethodId(method.id)}
              className={`flex flex-col text-left rounded-xl border p-4 transition-all ${
                isSelected
                  ? 'border-emerald-600 bg-emerald-50/70 dark:bg-forest-900 dark:border-emerald-500 shadow-md ring-2 ring-emerald-500/30'
                  : 'border-forest-200 bg-white hover:border-forest-300 dark:border-forest-800 dark:bg-forest-950'
              }`}
            >
              <div className="flex items-center justify-between w-full">
                <span className={`rounded-md px-2 py-0.5 text-[11px] font-bold ${method.badgeColor}`}>
                  {method.badge}
                </span>
                <span className="text-xs font-semibold text-emerald-700 dark:text-emerald-400">
                  Save {method.waterSaving} Water
                </span>
              </div>
              <h3 className="mt-2 font-bold text-forest-900 dark:text-white text-sm line-clamp-1">
                {method.name}
              </h3>
              <p className="mt-1 text-xs text-forest-600 dark:text-forest-400 line-clamp-2">
                {method.tagline}
              </p>
              <div className="mt-3 pt-2 border-t border-forest-100 dark:border-forest-800 flex items-center justify-between text-xs">
                <span className="text-forest-500">From ₹{method.basePerAcre.toLocaleString()}/acre</span>
                <span className={`font-semibold ${isSelected ? 'text-emerald-700 dark:text-emerald-400' : 'text-forest-400'}`}>
                  {isSelected ? 'Selected ✓' : 'Explore →'}
                </span>
              </div>
            </button>
          )
        })}
      </div>

      {/* Main Package Configurator & Breakdown */}
      <div className="grid gap-6 lg:grid-cols-3">
        {/* Left Column: Method Details & Package Tier Picker (2 cols) */}
        <div className="space-y-6 lg:col-span-2">
          {/* Method Overview Card */}
          <div className="overflow-hidden rounded-xl border border-forest-200 bg-white shadow-xs dark:border-forest-800 dark:bg-forest-900">
            <div className="relative h-48 overflow-hidden bg-forest-950">
              <img
                src={currentMethod.image}
                alt={currentMethod.name}
                className="h-full w-full object-cover opacity-85"
              />
              <div className="absolute inset-0 bg-gradient-to-t from-forest-950 via-forest-950/40 to-transparent" />
              <div className="absolute bottom-4 left-4 right-4 text-white">
                <span className="rounded-md bg-emerald-600 px-2.5 py-0.5 text-xs font-bold">
                  {currentMethod.badge}
                </span>
                <h2 className="mt-1 text-xl font-bold">{currentMethod.name}</h2>
                <p className="text-xs text-forest-200">{currentMethod.tagline}</p>
              </div>
            </div>

            {/* Package Tier Selector */}
            <div className="p-5">
              <h3 className="text-sm font-bold text-forest-900 dark:text-white mb-3">
                Select Package Level for {currentMethod.name}:
              </h3>

              <div className="grid gap-3 sm:grid-cols-3">
                {[
                  { key: 'basic', label: 'Basic Economy', badge: 'Entry Level', desc: 'Standard valves & screen filter' },
                  { key: 'standard', label: 'Standard Fertigation', badge: 'Recommended', desc: 'Disc filter + venturi fertilizer manifold' },
                  { key: 'smartIot', label: 'Smart Solar IoT', badge: 'Fully Automated', desc: 'Solenoid valves + sensors + mobile app' },
                ].map((tier) => {
                  const isTierActive = selectedTier === tier.key
                  const tierData = currentMethod.packages[tier.key]
                  return (
                    <button
                      key={tier.key}
                      type="button"
                      onClick={() => setSelectedTier(tier.key)}
                      className={`relative flex flex-col justify-between rounded-xl border p-4 text-left transition-all ${
                        isTierActive
                          ? 'border-emerald-600 bg-emerald-50/60 ring-2 ring-emerald-500/30 dark:border-emerald-500 dark:bg-forest-800'
                          : 'border-forest-200 bg-white hover:border-forest-300 dark:border-forest-700 dark:bg-forest-950'
                      }`}
                    >
                      <div>
                        <div className="flex items-center justify-between">
                          <span className="text-[11px] font-bold text-emerald-700 dark:text-emerald-300">
                            {tier.badge}
                          </span>
                          {isTierActive && <CheckCircle2 size={16} className="text-emerald-600" />}
                        </div>
                        <h4 className="mt-1 font-bold text-forest-900 dark:text-white text-sm">{tier.label}</h4>
                        <p className="mt-1 text-[11px] text-forest-600 dark:text-forest-400">{tier.desc}</p>
                      </div>
                      <div className="mt-3 pt-2 border-t border-forest-100 dark:border-forest-700">
                        <span className="text-xs font-extrabold text-forest-900 dark:text-white">
                          ₹{tierData.pricePerAcre.toLocaleString()}{' '}
                          <span className="text-[10px] font-normal text-forest-500">/ acre</span>
                        </span>
                      </div>
                    </button>
                  )
                })}
              </div>

              {/* What is Included in this Package (Full 4-Part Breakdown) */}
              <div className="mt-6 space-y-4">
                <h4 className="text-sm font-bold text-forest-900 dark:text-white flex items-center gap-1.5">
                  <Layers size={16} className="text-emerald-600" />
                  Turnkey Package Inclusions ({currentPackage.title}):
                </h4>

                <div className="grid gap-3 sm:grid-cols-2">
                  {/* 1. Raw Materials */}
                  <div className="rounded-xl border border-forest-200 bg-forest-50/50 p-4 dark:border-forest-700 dark:bg-forest-950">
                    <div className="flex items-center gap-2 text-forest-900 dark:text-white font-bold text-xs mb-2">
                      <span className="flex h-5 w-5 items-center justify-center rounded-full bg-emerald-600 text-[10px] text-white">1</span>
                      Raw Materials Package (सामग्री)
                    </div>
                    <ul className="space-y-1.5 text-xs text-forest-700 dark:text-forest-300">
                      {currentPackage.rawMaterials.map((item, idx) => (
                        <li key={idx} className="flex items-start gap-1.5">
                          <span className="text-emerald-600 font-bold">•</span>
                          <span>{item}</span>
                        </li>
                      ))}
                    </ul>
                  </div>

                  {/* 2. Labour & Installation */}
                  <div className="rounded-xl border border-forest-200 bg-forest-50/50 p-4 dark:border-forest-700 dark:bg-forest-950">
                    <div className="flex items-center gap-2 text-forest-900 dark:text-white font-bold text-xs mb-2">
                      <span className="flex h-5 w-5 items-center justify-center rounded-full bg-emerald-600 text-[10px] text-white">2</span>
                      Labour Charges & Installation (मजदूरी)
                    </div>
                    <p className="text-xs text-forest-700 dark:text-forest-300 leading-relaxed">
                      {currentPackage.labour}
                    </p>
                    <div className="mt-3 rounded-lg bg-white p-2 text-[11px] font-medium text-forest-600 dark:bg-forest-900 dark:text-forest-300 border border-forest-100 dark:border-forest-800">
                      ✓ Zero hassle for farmer — certified team brings trenchers and fittings.
                    </div>
                  </div>

                  {/* 3. Water Source Connection */}
                  <div className="rounded-xl border border-forest-200 bg-forest-50/50 p-4 dark:border-forest-700 dark:bg-forest-950">
                    <div className="flex items-center gap-2 text-forest-900 dark:text-white font-bold text-xs mb-2">
                      <span className="flex h-5 w-5 items-center justify-center rounded-full bg-emerald-600 text-[10px] text-white">3</span>
                      Water Source Connection (पानी कनेक्शन)
                    </div>
                    <p className="text-xs text-forest-700 dark:text-forest-300 leading-relaxed">
                      {currentPackage.waterSetup}
                    </p>
                    <p className="mt-2 text-[11px] text-emerald-700 dark:text-emerald-400 font-semibold">
                      ✓ Fits Borewell, Open Well (Kuvo), Canal or Farm Pond.
                    </p>
                  </div>

                  {/* 4. Electricity & Solar Setup */}
                  <div className="rounded-xl border border-forest-200 bg-forest-50/50 p-4 dark:border-forest-700 dark:bg-forest-950">
                    <div className="flex items-center gap-2 text-forest-900 dark:text-white font-bold text-xs mb-2">
                      <span className="flex h-5 w-5 items-center justify-center rounded-full bg-emerald-600 text-[10px] text-white">4</span>
                      Electricity & Solar Connection (बिजली/सोलर)
                    </div>
                    <p className="text-xs text-forest-700 dark:text-forest-300 leading-relaxed">
                      {currentPackage.electricitySetup}
                    </p>
                    <p className="mt-2 text-[11px] text-emerald-700 dark:text-emerald-400 font-semibold">
                      ✓ Compatible with Grid 3-Phase, Single Phase or PM-KUSUM Solar.
                    </p>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>

        {/* Right Column: Live Turnkey Cost Estimator & Quote Form */}
        <div className="space-y-6">
          <div className="rounded-xl border border-emerald-300 bg-gradient-to-b from-white via-emerald-50/20 to-white p-5 shadow-sm dark:border-forest-700 dark:bg-forest-900">
            <div className="flex items-center gap-2 border-b border-forest-100 pb-3 dark:border-forest-800">
              <Calculator size={18} className="text-emerald-600" />
              <h3 className="font-bold text-forest-900 dark:text-white text-base">
                Custom Farm Cost Calculator
              </h3>
            </div>

            <div className="mt-4 space-y-4">
              {/* Acreage Slider */}
              <div>
                <div className="flex items-center justify-between text-xs font-semibold text-forest-800 dark:text-forest-200 mb-1">
                  <span>Farm Size (Acreage)</span>
                  <span className="rounded-md bg-emerald-100 px-2 py-0.5 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-200">
                    {acres} {acres === 1 ? 'Acre' : 'Acres'} ({acres * 40} Guntha)
                  </span>
                </div>
                <input
                  type="range"
                  min="0.5"
                  max="15"
                  step="0.5"
                  value={acres}
                  onChange={(e) => setAcres(Number(e.target.value))}
                  className="w-full accent-emerald-600 cursor-pointer"
                />
                <div className="flex justify-between text-[10px] text-forest-400">
                  <span>0.5 Acre</span>
                  <span>5 Acres</span>
                  <span>10 Acres</span>
                  <span>15 Acres</span>
                </div>
              </div>

              {/* Water connection toggle */}
              <div className="rounded-lg border border-forest-200 bg-forest-50 p-3 dark:border-forest-800 dark:bg-forest-950">
                <label className="flex items-center justify-between text-xs font-semibold text-forest-800 dark:text-forest-200 cursor-pointer">
                  <span>Have existing working well/pump?</span>
                  <input
                    type="checkbox"
                    checked={hasWaterSource}
                    onChange={(e) => setHasWaterSource(e.target.checked)}
                    className="h-4 w-4 rounded-sm border-forest-300 text-emerald-600 focus:ring-emerald-500"
                  />
                </label>
                {!hasWaterSource && (
                  <p className="mt-1 text-[11px] text-amber-700 dark:text-amber-400">
                    + ₹25,000 added for new intake suction pipeline & check valve assembly.
                  </p>
                )}
              </div>

              {/* Solar pump package toggle */}
              <div className="rounded-lg border border-forest-200 bg-forest-50 p-3 dark:border-forest-800 dark:bg-forest-950">
                <label className="flex items-center justify-between text-xs font-semibold text-forest-800 dark:text-forest-200 cursor-pointer">
                  <span>Add Solar DC Controller Integration?</span>
                  <input
                    type="checkbox"
                    checked={solarPumpNeeded}
                    onChange={(e) => setSolarPumpNeeded(e.target.checked)}
                    className="h-4 w-4 rounded-sm border-forest-300 text-emerald-600 focus:ring-emerald-500"
                  />
                </label>
                {solarPumpNeeded && (
                  <p className="mt-1 text-[11px] text-emerald-700 dark:text-emerald-400">
                    + ₹55,000 for Solar VFD, lightning arrester & automated morning start drive.
                  </p>
                )}
              </div>

              {/* Cost Summary Breakdown */}
              <div className="rounded-xl border border-forest-200 bg-white p-4 dark:border-forest-800 dark:bg-forest-950 space-y-2 text-xs">
                <div className="flex justify-between text-forest-600 dark:text-forest-400">
                  <span>Raw Materials (Pipes, Emitters, Filters)</span>
                  <span className="font-semibold text-forest-900 dark:text-white">
                    ₹{calculations.rawMaterialShare.toLocaleString()}
                  </span>
                </div>
                <div className="flex justify-between text-forest-600 dark:text-forest-400">
                  <span>Labour & Trench Digging</span>
                  <span className="font-semibold text-forest-900 dark:text-white">
                    ₹{calculations.labourShare.toLocaleString()}
                  </span>
                </div>
                <div className="flex justify-between text-forest-600 dark:text-forest-400">
                  <span>Water & Electrical Integration</span>
                  <span className="font-semibold text-forest-900 dark:text-white">
                    ₹{calculations.electricalWaterShare.toLocaleString()}
                  </span>
                </div>

                <div className="border-t border-dashed border-forest-200 dark:border-forest-800 pt-2 flex justify-between font-bold text-forest-800 dark:text-forest-200">
                  <span>Total Gross Package Cost</span>
                  <span>₹{calculations.totalGross.toLocaleString()}</span>
                </div>

                <div className="flex justify-between font-semibold text-emerald-700 dark:text-emerald-400 bg-emerald-50 p-2 rounded-lg dark:bg-emerald-950/40">
                  <span>Govt Subsidy (55% PMKSY)</span>
                  <span>- ₹{calculations.subsidyAmount.toLocaleString()}</span>
                </div>

                <div className="border-t border-forest-200 dark:border-forest-800 pt-2 flex justify-between items-baseline">
                  <div>
                    <span className="block text-xs font-bold text-forest-900 dark:text-white">
                      Net Farmer Payable
                    </span>
                    <span className="text-[10px] text-forest-400">with 100% turnkey setup</span>
                  </div>
                  <span className="text-xl font-extrabold text-emerald-700 dark:text-emerald-400">
                    ₹{calculations.netFarmerPayable.toLocaleString()}
                  </span>
                </div>
              </div>

              {/* Action Button */}
              <button
                type="button"
                onClick={() => {
                  setQuoteRef(null)
                  setSubmitError('')
                  setIsQuotationModalOpen(true)
                }}
                className="w-full inline-flex items-center justify-center gap-2 rounded-xl bg-emerald-600 py-3 text-xs font-bold text-white shadow-md hover:bg-emerald-700 transition"
              >
                <span>Book Free Field Survey & Quotation</span>
                <ArrowRight size={15} />
              </button>

              <div className="flex items-center justify-center gap-1.5 text-[11px] text-forest-500">
                <ShieldCheck size={14} className="text-emerald-600" />
                <span>3-Year Warranty + Direct Subsidy Application Support</span>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Survey & Quotation Modal */}
      {isQuotationModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4 backdrop-blur-xs animate-in fade-in">
          <div className="w-full max-w-md rounded-2xl bg-white p-6 shadow-2xl dark:bg-forest-900 border border-emerald-300 dark:border-forest-700">
            <h3 className="text-base font-bold text-forest-900 dark:text-white flex items-center gap-2">
              <Droplets className="text-emerald-600" />
              Book Turnkey Irrigation Site Survey
            </h3>
            <p className="text-xs text-forest-600 dark:text-forest-400 mt-1">
              Package: <strong>{currentMethod.name}</strong> ({currentPackage.title}) for <strong>{acres} Acres</strong>.
            </p>

            {quoteRef ? (
              <div className="my-6 rounded-xl bg-emerald-50 p-4 text-center dark:bg-emerald-950/40 border border-emerald-300 dark:border-emerald-700 space-y-2">
                <CheckCircle2 size={36} className="mx-auto text-emerald-600" />
                <h4 className="font-bold text-emerald-900 dark:text-emerald-200 text-sm">Survey Request Registered!</h4>
                <p className="text-xs text-emerald-700 dark:text-emerald-300">
                  Reference ID: <strong>{quoteRef}</strong>
                </p>
                <p className="text-[11px] text-forest-600 dark:text-forest-400">
                  Saved to AgriSathi database. Our certified irrigation engineer will contact you within 48 hours.
                </p>
                <button
                  type="button"
                  onClick={() => setIsQuotationModalOpen(false)}
                  className="mt-2 rounded-lg bg-emerald-600 px-5 py-2 text-xs font-semibold text-white hover:bg-emerald-700"
                >
                  Done
                </button>
              </div>
            ) : (
              <form onSubmit={handleBookSurvey} className="mt-4 space-y-3">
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
                    Mobile Number (for SMS & WhatsApp)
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
                    Village & District
                  </label>
                  <input
                    type="text"
                    required
                    placeholder="Anand, Gujarat"
                    value={village}
                    onChange={(e) => setVillage(e.target.value)}
                    className="w-full rounded-lg border border-forest-200 bg-white p-2 text-xs text-forest-900 dark:border-forest-700 dark:bg-forest-950 dark:text-white"
                  />
                </div>

                <div className="rounded-lg bg-forest-50 p-3 text-xs text-forest-700 dark:bg-forest-950 dark:text-forest-300 border border-forest-100 dark:border-forest-800">
                  <div className="flex justify-between">
                    <span>Estimated Net Payable:</span>
                    <strong className="text-emerald-700 dark:text-emerald-400">
                      ₹{calculations.netFarmerPayable.toLocaleString()}
                    </strong>
                  </div>
                  <span className="text-[10px] text-forest-500 block mt-0.5">
                    (After ₹{calculations.subsidyAmount.toLocaleString()} PMKSY subsidy approval)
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
                    onClick={() => setIsQuotationModalOpen(false)}
                    className="rounded-lg border border-forest-200 px-4 py-2 text-xs font-semibold text-forest-700 dark:border-forest-700 dark:text-forest-300"
                  >
                    Cancel
                  </button>
                  <button
                    type="submit"
                    disabled={isSubmitting}
                    className="rounded-lg bg-emerald-600 px-5 py-2 text-xs font-semibold text-white shadow-xs hover:bg-emerald-700 disabled:opacity-50"
                  >
                    {isSubmitting ? 'Saving Booking…' : 'Confirm Survey Booking'}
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
