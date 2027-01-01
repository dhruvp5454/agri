import { useState, useMemo } from 'react'
import {
  Warehouse,
  Thermometer,
  Layers,
  Wrench,
  Zap,
  Calculator,
  ShieldCheck,
  CheckCircle2,
  Clock,
  Sparkles,
  ArrowRight,
  Sun,
  MapPin,
  Package,
  CalendarCheck,
  AlertTriangle,
  Building2,
} from 'lucide-react'
import { intake } from '../../services'
import { normalizeError } from '../../services/api'
import { useAuth } from '../../context/AuthContext'
import { rememberIntakeRef } from '../../utils/intakeRefs'

const NEARBY_COLD_STORAGES = [
  {
    id: 'cs-1',
    name: 'Kisan Fresh Cold Chain & Multi-Commodity Hub',
    location: 'APMC Market Bypass, Anand (8.5 km away)',
    tempRange: '0°C to 4°C · 90% RH',
    bestFor: 'Potatoes, Tomatoes, Apples, Vegetables',
    totalCapacity: '2,500 MT',
    availableSpace: '320 MT Available',
    ratePerBagMonth: '₹28 / 50kg bag / month',
    ratePerCrateDay: '₹1.50 / crate / day',
    contact: '+91 98251 12345',
    image: 'https://images.unsplash.com/photo-1586528116311-ad8dd3c8310d?auto=format&fit=crop&w=600&q=80',
    facilities: ['Electronic Warehouse Receipt (e-NWR)', 'Bank Pledge Loan Facility', 'Reefer Truck Unloading Bay'],
  },
  {
    id: 'cs-2',
    name: 'Sahyadri Agro Cold Room & Ripening Facility',
    location: 'National Highway 48, Kheda District (18 km away)',
    tempRange: '8°C to 15°C · Ethylene Chamber',
    bestFor: 'Banana, Mango, Papaya, Onion, Garlic',
    totalCapacity: '1,800 MT',
    availableSpace: '190 MT Available',
    ratePerBagMonth: '₹32 / bag / month',
    ratePerCrateDay: '₹2.00 / crate / day',
    contact: '+91 98252 67890',
    image: 'https://images.unsplash.com/photo-1542838132-92c53300491e?auto=format&fit=crop&w=600&q=80',
    facilities: ['Ethylene Gas Ripening', 'Pre-cooling chamber (within 2 hours)', 'Cold Transport Pickup'],
  },
  {
    id: 'cs-3',
    name: 'Gramin FPO Ambient & Cold Godown',
    location: 'Taluka Cooperative Yard, Borsad (14 km away)',
    tempRange: '2°C to 8°C · Moisture Controlled',
    bestFor: 'Pulses, Seeds, Spices, Carrots, Green Chilly',
    totalCapacity: '1,200 MT',
    availableSpace: '410 MT Available',
    ratePerBagMonth: '₹22 / bag / month',
    ratePerCrateDay: '₹1.20 / crate / day',
    contact: '+91 98253 98765',
    image: 'https://images.unsplash.com/photo-1600585154340-be6161a56a0c?auto=format&fit=crop&w=600&q=80',
    facilities: ['FPO Member 20% Discount', 'Direct Mandi Trader Buyer Network', 'Weight Bridge on-site'],
  },
]

export default function ColdStorageSolutions() {
  const { user } = useAuth()
  const [activeTab, setActiveTab] = useState('builder') // 'builder' | 'booking'

  // Cold Room Builder Parameters
  const [length, setLength] = useState(16) // feet
  const [width, setWidth] = useState(12) // feet
  const [height, setHeight] = useState(10) // feet
  const [targetCrop, setTargetCrop] = useState('potato_veg') // 'potato_veg' | 'fruits_horti' | 'onion_garlic'
  const [solarHybrid, setSolarHybrid] = useState(true)

  // Contact fields for Turnkey Cold Room Request
  const defaultName = user ? `${user.first_name || ''} ${user.last_name || ''}`.trim() || user.username : ''
  const [builderName, setBuilderName] = useState(defaultName)
  const [builderPhone, setBuilderPhone] = useState('')
  const [builderLocation, setBuilderLocation] = useState('')
  const [builderBusy, setBuilderBusy] = useState(false)
  const [builderError, setBuilderError] = useState('')
  const [turnkeyQuoteRef, setTurnkeyQuoteRef] = useState(null)

  // Commercial Cold Storage Booking Modal
  const [selectedStorage, setSelectedStorage] = useState(null)
  const [bookingFarmerName, setBookingFarmerName] = useState(defaultName)
  const [bookingPhone, setBookingPhone] = useState('')
  const [bookingCrop, setBookingCrop] = useState('Potato (Kufri Jyoti)')
  const [bookingQty, setBookingQty] = useState('200')
  const [bookingDuration, setBookingDuration] = useState('1 Month (Short)')
  const [bookingArrivalDate, setBookingArrivalDate] = useState(() => new Date().toISOString().slice(0, 10))
  const [bookingBusy, setBookingBusy] = useState(false)
  const [bookingError, setBookingError] = useState('')
  const [bookingSuccess, setBookingSuccess] = useState(null)

  // Turnkey Calculations
  const calculations = useMemo(() => {
    const volumeCuFt = length * width * height
    // Approximately 1 Metric Ton (MT) storage requires 110-120 cubic feet including aisle space
    const storageCapacityMT = Math.max(1, Math.round(volumeCuFt / 115))
    // Standard 20kg plastic crates: 1 MT = 50 crates
    const standardCrates = storageCapacityMT * 50
    // Standard 50kg jute bags
    const standardBags = storageCapacityMT * 20

    // Surface Area for PUF Panels: Floor, Ceiling, 4 Walls
    const wallArea = 2 * (length * height + width * height)
    const floorCeilingArea = 2 * (length * width)
    const totalPanelSqFt = wallArea + floorCeilingArea

    // PUF panel cost (~₹160 per sq ft for 100mm high density panels)
    const pufPanelsCost = Math.round(totalPanelSqFt * 165)
    const insulatedDoorCost = 35000 // Heavy hermetic sliding cold room door with safety inside handle
    const floorInsulationCost = Math.round(length * width * 95) // XPS high-density floor insulation

    // Refrigeration Unit: HP calculation based on room volume and produce
    let compressorHp = 2.0
    if (storageCapacityMT > 10) compressorHp = 3.5
    if (storageCapacityMT > 20) compressorHp = 5.0
    if (storageCapacityMT > 35) compressorHp = 7.5

    const refrigerationMachineryCost = Math.round(compressorHp * 38000 + 45000) // Compressor + Evaporator + Digital controller

    // Solar hybrid battery/inverter setup if checked
    const solarCost = solarHybrid ? Math.round(compressorHp * 32000 + 30000) : 0

    // Labour, Installation & Gas Charging
    const installationLabourCost = Math.round(pufPanelsCost * 0.18 + 25000)

    const totalGrossPackage = pufPanelsCost + insulatedDoorCost + floorInsulationCost + refrigerationMachineryCost + solarCost + installationLabourCost

    // Government Capital Subsidy (National Horticulture Board - NHB / MIDH provides 35% to 50% subsidy on on-farm packhouses and cold rooms)
    const subsidyAmount = Math.round(totalGrossPackage * 0.40)
    const netFarmerPayable = totalGrossPackage - subsidyAmount

    return {
      volumeCuFt,
      storageCapacityMT,
      standardCrates,
      standardBags,
      compressorHp,
      pufPanelsCost: pufPanelsCost + insulatedDoorCost + floorInsulationCost,
      refrigerationMachineryCost,
      solarCost,
      installationLabourCost,
      totalGrossPackage,
      subsidyAmount,
      netFarmerPayable,
    }
  }, [length, width, height, targetCrop, solarHybrid])

  const handleBookDeposit = async (e) => {
    e.preventDefault()
    if (!selectedStorage || bookingBusy) return
    setBookingBusy(true)
    setBookingError('')
    try {
      const created = await intake.infrastructure.submit({
        request_type: 'cold_storage_booking',
        farmer_name: (bookingFarmerName || 'Farmer').trim(),
        phone: bookingPhone.trim(),
        location: selectedStorage.location,
        summary: `${selectedStorage.name} · ${bookingCrop} (${bookingQty} bags/crates)`,
        details: {
          facility_id: selectedStorage.id,
          facility_name: selectedStorage.name,
          commodity: bookingCrop.trim(),
          quantity_bags: Number(bookingQty) || 0,
          duration: bookingDuration,
          arrival_date: bookingArrivalDate,
        },
      })
      rememberIntakeRef('infrastructure', created.reference_code)
      setBookingSuccess(created.reference_code)
    } catch (err) {
      setBookingError(normalizeError(err).message)
    } finally {
      setBookingBusy(false)
    }
  }

  const handleTurnkeyRequest = async (e) => {
    e.preventDefault()
    if (builderBusy) return
    setBuilderBusy(true)
    setBuilderError('')
    try {
      const created = await intake.infrastructure.submit({
        request_type: 'cold_room',
        farmer_name: builderName.trim(),
        phone: builderPhone.trim(),
        location: builderLocation.trim(),
        summary: `${length}×${width}×${height}ft On-Farm Cold Room (${calculations.storageCapacityMT} MT)`,
        estimated_cost: calculations.netFarmerPayable,
        details: {
          length_ft: length,
          width_ft: width,
          height_ft: height,
          target_crop: targetCrop,
          solar_hybrid: solarHybrid,
          capacity_mt: calculations.storageCapacityMT,
          compressor_hp: calculations.compressorHp,
          gross_package: calculations.totalGrossPackage,
          subsidy_amount: calculations.subsidyAmount,
        },
      })
      rememberIntakeRef('infrastructure', created.reference_code)
      setTurnkeyQuoteRef(created.reference_code)
    } catch (err) {
      setBuilderError(normalizeError(err).message)
    } finally {
      setBuilderBusy(false)
    }
  }

  return (
    <div className="space-y-6">
      {/* Hero Banner */}
      <div className="rounded-2xl bg-gradient-to-r from-forest-900 via-forest-800 to-teal-950 p-6 md:p-8 text-white shadow-lg">
        <div className="max-w-3xl">
          <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-500/20 px-3 py-1 text-xs font-semibold text-emerald-300 backdrop-blur-xs">
            <Warehouse size={14} />
            Post-Harvest Preservation & Rotting Prevention
          </span>
          <h1 className="mt-3 text-2xl md:text-3xl font-extrabold tracking-tight">
            Cold Storage & Crop Storage Solutions ❄️
          </h1>
          <p className="mt-2 text-sm md:text-base text-forest-100/90 leading-relaxed">
            Never sell your crops at throwaway distress prices or watch unsold harvest decay. Build your own on-farm turnkey mini cold storage with full material & labour packages, or instantly book chamber space in verified nearby cold stores.
          </p>
        </div>
      </div>

      {/* Top Toggle: Build On-Farm Cold Storage vs Book Nearby Storage */}
      <div className="flex border-b border-forest-200 dark:border-forest-800 text-sm font-semibold">
        <button
          type="button"
          onClick={() => setActiveTab('builder')}
          className={`flex items-center gap-2 border-b-2 px-5 py-3 transition ${
            activeTab === 'builder'
              ? 'border-emerald-600 text-emerald-700 dark:border-emerald-400 dark:text-emerald-300'
              : 'border-transparent text-forest-600 hover:text-forest-900 dark:text-forest-400 dark:hover:text-white'
          }`}
        >
          <Calculator size={16} />
          Build On-Farm Mini Cold Room (Turnkey Package)
        </button>
        <button
          type="button"
          onClick={() => setActiveTab('booking')}
          className={`flex items-center gap-2 border-b-2 px-5 py-3 transition ${
            activeTab === 'booking'
              ? 'border-emerald-600 text-emerald-700 dark:border-emerald-400 dark:text-emerald-300'
              : 'border-transparent text-forest-600 hover:text-forest-900 dark:text-forest-400 dark:hover:text-white'
          }`}
        >
          <Building2 size={16} />
          Book Nearby Commercial Cold Storage ({NEARBY_COLD_STORAGES.length})
        </button>
      </div>

      {activeTab === 'builder' ? (
        /* On-Farm Cold Storage Builder */
        <div className="grid gap-6 lg:grid-cols-12">
          {/* Left Form: Dimensions & Crop Specification (5 cols) */}
          <div className="space-y-6 lg:col-span-5">
            <div className="rounded-xl border border-forest-200 bg-white p-5 shadow-xs dark:border-forest-800 dark:bg-forest-900 space-y-4">
              <h2 className="text-base font-bold text-forest-900 dark:text-white flex items-center gap-2 border-b border-forest-100 pb-3 dark:border-forest-800">
                <Calculator size={18} className="text-emerald-600" />
                Cold Room Dimensions & Setup
              </h2>

              {/* Length Slider */}
              <div>
                <div className="flex items-center justify-between text-xs font-semibold text-forest-800 dark:text-forest-200 mb-1">
                  <span>Room Length (लंबाई)</span>
                  <span className="rounded-md bg-emerald-100 px-2 py-0.5 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-200">
                    {length} Feet ({(length * 0.3048).toFixed(1)} m)
                  </span>
                </div>
                <input
                  type="range"
                  min="10"
                  max="30"
                  step="2"
                  value={length}
                  onChange={(e) => setLength(Number(e.target.value))}
                  className="w-full accent-emerald-600 cursor-pointer"
                />
                <div className="flex justify-between text-[10px] text-forest-400">
                  <span>10 ft</span>
                  <span>20 ft</span>
                  <span>30 ft</span>
                </div>
              </div>

              {/* Width Slider */}
              <div>
                <div className="flex items-center justify-between text-xs font-semibold text-forest-800 dark:text-forest-200 mb-1">
                  <span>Room Width (चौड़ाई)</span>
                  <span className="rounded-md bg-emerald-100 px-2 py-0.5 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-200">
                    {width} Feet ({(width * 0.3048).toFixed(1)} m)
                  </span>
                </div>
                <input
                  type="range"
                  min="8"
                  max="24"
                  step="2"
                  value={width}
                  onChange={(e) => setWidth(Number(e.target.value))}
                  className="w-full accent-emerald-600 cursor-pointer"
                />
                <div className="flex justify-between text-[10px] text-forest-400">
                  <span>8 ft</span>
                  <span>16 ft</span>
                  <span>24 ft</span>
                </div>
              </div>

              {/* Height Slider */}
              <div>
                <div className="flex items-center justify-between text-xs font-semibold text-forest-800 dark:text-forest-200 mb-1">
                  <span>Ceiling Height (ऊंचाई)</span>
                  <span className="rounded-md bg-emerald-100 px-2 py-0.5 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-200">
                    {height} Feet
                  </span>
                </div>
                <input
                  type="range"
                  min="8"
                  max="14"
                  step="1"
                  value={height}
                  onChange={(e) => setHeight(Number(e.target.value))}
                  className="w-full accent-emerald-600 cursor-pointer"
                />
                <div className="flex justify-between text-[10px] text-forest-400">
                  <span>8 ft (Standard)</span>
                  <span>10 ft</span>
                  <span>14 ft (Multi-tier)</span>
                </div>
              </div>

              {/* Crop Target Selection */}
              <div>
                <label className="block text-xs font-semibold text-forest-800 dark:text-forest-200 mb-1.5">
                  Target Produce Category (फसल प्रकार)
                </label>
                <div className="grid grid-cols-3 gap-2">
                  {[
                    { id: 'potato_veg', label: 'Potato & Vegetables', temp: '2°C to 6°C' },
                    { id: 'fruits_horti', label: 'Fruits & Berries', temp: '0°C to 4°C' },
                    { id: 'onion_garlic', label: 'Onion & Dry Crops', temp: '10°C to 15°C' },
                  ].map((item) => (
                    <button
                      key={item.id}
                      type="button"
                      onClick={() => setTargetCrop(item.id)}
                      className={`rounded-lg border p-2 text-left transition-all ${
                        targetCrop === item.id
                          ? 'border-emerald-600 bg-emerald-50 text-emerald-900 ring-1 ring-emerald-500 dark:bg-forest-800 dark:text-white'
                          : 'border-forest-200 bg-white text-forest-700 dark:border-forest-700 dark:bg-forest-950 dark:text-forest-300'
                      }`}
                    >
                      <p className="text-[11px] font-bold">{item.label}</p>
                      <p className="text-[9px] text-forest-500 dark:text-forest-400">{item.temp}</p>
                    </button>
                  ))}
                </div>
              </div>

              {/* Solar Hybrid Power Toggle */}
              <div className="rounded-lg border border-forest-200 bg-forest-50 p-3 dark:border-forest-700 dark:bg-forest-950">
                <label className="flex items-center justify-between text-xs font-semibold text-forest-800 dark:text-forest-200 cursor-pointer">
                  <span>Add Solar Rooftop Hybrid Integration?</span>
                  <input
                    type="checkbox"
                    checked={solarHybrid}
                    onChange={(e) => setSolarHybrid(e.target.checked)}
                    className="h-4 w-4 rounded-sm border-forest-300 text-emerald-600 focus:ring-emerald-500"
                  />
                </label>
                {solarHybrid && (
                  <p className="mt-1 text-[11px] text-emerald-700 dark:text-emerald-400">
                    Includes Solar PV panels + Hybrid Inverter to run cooling 24/7 during rural power cuts.
                  </p>
                )}
              </div>
            </div>
          </div>

          {/* Right Column: Calculated Storage Capacity, Raw Materials & Turnkey Package (7 cols) */}
          <div className="space-y-6 lg:col-span-7">
            {/* Storage Capacity Banner */}
            <div className="rounded-xl border border-teal-300 bg-gradient-to-r from-teal-700 to-forest-800 p-6 text-white shadow-md">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-3">
                  <div className="flex h-12 w-12 items-center justify-center rounded-full bg-white/20 backdrop-blur-xs">
                    <Thermometer size={26} className="text-white" />
                  </div>
                  <div>
                    <h3 className="text-xs font-semibold text-teal-100 uppercase tracking-wide">
                      Total Storage Capacity (भंडारण क्षमता)
                    </h3>
                    <p className="text-3xl font-black">{calculations.storageCapacityMT} Metric Tonnes (MT)</p>
                  </div>
                </div>

                <div className="text-right">
                  <span className="rounded-full bg-white/20 px-3 py-1 text-xs font-bold backdrop-blur-xs">
                    {calculations.standardCrates.toLocaleString()} Standard Crates
                  </span>
                  <p className="mt-1 text-xs text-teal-100">
                    or <strong>{calculations.standardBags.toLocaleString()} Jute Bags</strong> (50kg each)
                  </p>
                </div>
              </div>

              <div className="mt-4 grid grid-cols-3 gap-2 border-t border-white/20 pt-3 text-xs text-teal-100">
                <div>
                  <span className="block opacity-80">Room Volume:</span>
                  <strong className="text-white">{calculations.volumeCuFt.toLocaleString()} cu. ft</strong>
                </div>
                <div>
                  <span className="block opacity-80">Compressor Rating:</span>
                  <strong className="text-white">{calculations.compressorHp} HP Unit</strong>
                </div>
                <div>
                  <span className="block opacity-80">Lifespan:</span>
                  <strong className="text-white">15+ Years Turnkey</strong>
                </div>
              </div>
            </div>

            {/* Turnkey Package Inclusions Breakdown */}
            <div className="grid gap-4 sm:grid-cols-2">
              {/* 1. Structural Raw Materials */}
              <div className="rounded-xl border border-forest-200 bg-white p-4 shadow-xs dark:border-forest-800 dark:bg-forest-900">
                <h4 className="text-xs font-bold text-forest-900 dark:text-white flex items-center gap-1.5 border-b border-forest-100 pb-2 dark:border-forest-800">
                  <Layers size={15} className="text-emerald-600" />
                  Structural & Insulation Materials
                </h4>
                <ul className="mt-3 space-y-2 text-xs text-forest-700 dark:text-forest-300">
                  <li className="flex items-start gap-1.5">
                    <span className="text-emerald-600 font-bold">✓</span>
                    <span>100mm PUF Sandwich Panels (B1 Fire Retardant, PPGS Sheet)</span>
                  </li>
                  <li className="flex items-start gap-1.5">
                    <span className="text-emerald-600 font-bold">✓</span>
                    <span>Heavy Insulated Hermetic Sliding Door with Safety Inside Release</span>
                  </li>
                  <li className="flex items-start gap-1.5">
                    <span className="text-emerald-600 font-bold">✓</span>
                    <span>XPS High-Density Subfloor Thermal Insulation</span>
                  </li>
                  <li className="flex items-start gap-1.5">
                    <span className="text-emerald-600 font-bold">✓</span>
                    <span>Coving & Food-Grade Silicone Joint Seals</span>
                  </li>
                </ul>
              </div>

              {/* 2. Machinery & Labour */}
              <div className="rounded-xl border border-forest-200 bg-white p-4 shadow-xs dark:border-forest-800 dark:bg-forest-900">
                <h4 className="text-xs font-bold text-forest-900 dark:text-white flex items-center gap-1.5 border-b border-forest-100 pb-2 dark:border-forest-800">
                  <Wrench size={15} className="text-emerald-600" />
                  Machinery, Solar & Labour Charges
                </h4>
                <ul className="mt-3 space-y-2 text-xs text-forest-700 dark:text-forest-300">
                  <li className="flex items-start gap-1.5">
                    <span className="text-emerald-600 font-bold">✓</span>
                    <span>{calculations.compressorHp} HP Copeland/Bitzer Scroll Condensing Unit</span>
                  </li>
                  <li className="flex items-start gap-1.5">
                    <span className="text-emerald-600 font-bold">✓</span>
                    <span>Ceiling-Mounted Evaporator Coil + Digital Microprocessor Temp Controller</span>
                  </li>
                  <li className="flex items-start gap-1.5">
                    <span className="text-emerald-600 font-bold">✓</span>
                    <span>Complete Erection, Refrigerant Gas Charging & Leak Testing Labour</span>
                  </li>
                  {solarHybrid && (
                    <li className="flex items-start gap-1.5 text-emerald-700 dark:text-emerald-400 font-medium">
                      <span className="font-bold">✓</span>
                      <span>Solar Hybrid Inverter + PV Panels for uninterrupted cooling</span>
                    </li>
                  )}
                </ul>
              </div>
            </div>

            {/* Financial Summary & Subsidy */}
            <div className="rounded-xl border border-forest-200 bg-white p-5 shadow-xs dark:border-forest-800 dark:bg-forest-900 space-y-3">
              <h4 className="text-sm font-bold text-forest-900 dark:text-white">
                Turnkey Investment & National Horticulture Mission (MIDH) Subsidy
              </h4>

              <div className="space-y-1.5 text-xs">
                <div className="flex justify-between text-forest-600 dark:text-forest-400">
                  <span>Turnkey Materials + Machinery + Installation:</span>
                  <span className="font-semibold text-forest-900 dark:text-white">
                    ₹{calculations.totalGrossPackage.toLocaleString()}
                  </span>
                </div>
                <div className="flex justify-between text-emerald-700 dark:text-emerald-400 bg-emerald-50 p-2 rounded-lg dark:bg-emerald-950/40 font-semibold">
                  <span>NHB / MIDH Cold Room Subsidy (40% Capital Grant):</span>
                  <span>- ₹{calculations.subsidyAmount.toLocaleString()}</span>
                </div>
                <div className="border-t border-forest-200 dark:border-forest-800 pt-2 flex justify-between items-baseline">
                  <div>
                    <span className="block text-sm font-extrabold text-forest-900 dark:text-white">
                      Net Farmer Contribution
                    </span>
                    <span className="text-[11px] text-forest-500">
                      Stores {calculations.storageCapacityMT} MT · Prevents 100% Post-harvest crop loss
                    </span>
                  </div>
                  <span className="text-2xl font-black text-emerald-700 dark:text-emerald-400">
                    ₹{calculations.netFarmerPayable.toLocaleString()}
                  </span>
                </div>
              </div>

              {turnkeyQuoteRef ? (
                <div className="rounded-xl bg-emerald-100 p-4 text-center dark:bg-emerald-950 border border-emerald-300 dark:border-emerald-700 space-y-1.5">
                  <CheckCircle2 size={26} className="mx-auto text-emerald-700" />
                  <p className="text-xs font-bold text-emerald-900 dark:text-emerald-200">
                    Turnkey Cold Storage Request Booked! Reference: <span className="font-mono">{turnkeyQuoteRef}</span>
                  </p>
                  <p className="text-[11px] text-forest-600 dark:text-forest-400">
                    Saved in AgriSathi database. Our cold chain engineer will reach out with CAD layout and NHB subsidy DPR.
                  </p>
                  <button
                    type="button"
                    onClick={() => setTurnkeyQuoteRef(null)}
                    className="mt-1 text-[11px] font-bold text-emerald-700 underline"
                  >
                    Submit another specification
                  </button>
                </div>
              ) : (
                <form onSubmit={handleTurnkeyRequest} className="space-y-3 pt-1">
                  <div className="grid gap-2 sm:grid-cols-3 text-xs">
                    <input
                      type="text"
                      required
                      placeholder="Farmer Name *"
                      value={builderName}
                      onChange={(e) => setBuilderName(e.target.value)}
                      className="rounded-lg border border-forest-200 bg-white p-2 text-xs text-forest-900 dark:border-forest-700 dark:bg-forest-950 dark:text-white"
                    />
                    <input
                      type="tel"
                      required
                      placeholder="Phone (+91) *"
                      value={builderPhone}
                      onChange={(e) => setBuilderPhone(e.target.value)}
                      className="rounded-lg border border-forest-200 bg-white p-2 text-xs text-forest-900 dark:border-forest-700 dark:bg-forest-950 dark:text-white"
                    />
                    <input
                      type="text"
                      required
                      placeholder="Village / District *"
                      value={builderLocation}
                      onChange={(e) => setBuilderLocation(e.target.value)}
                      className="rounded-lg border border-forest-200 bg-white p-2 text-xs text-forest-900 dark:border-forest-700 dark:bg-forest-950 dark:text-white"
                    />
                  </div>
                  {builderError && (
                    <p className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700" role="alert">
                      {builderError}
                    </p>
                  )}
                  <button
                    type="submit"
                    disabled={builderBusy}
                    className="w-full inline-flex items-center justify-center gap-2 rounded-xl bg-emerald-600 py-3 text-xs font-bold text-white shadow-md hover:bg-emerald-700 transition disabled:opacity-50"
                  >
                    <span>{builderBusy ? 'Submitting Request…' : 'Request Free Cold Room Engineering Blueprint & Quotation'}</span>
                    <ArrowRight size={15} />
                  </button>
                </form>
              )}
            </div>
          </div>
        </div>
      ) : (
        /* Emergency Nearby Cold Storage Booking Tab */
        <div className="space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-bold text-forest-900 dark:text-white">
              Verified Nearby Commercial Cold Storages Available for Immediate Booking
            </h2>
            <span className="text-xs text-forest-500">Deposit unsold produce within 24 hours to prevent decay</span>
          </div>

          <div className="grid gap-5 md:grid-cols-3">
            {NEARBY_COLD_STORAGES.map((cs) => (
              <div
                key={cs.id}
                className="flex flex-col justify-between overflow-hidden rounded-xl border border-forest-200 bg-white shadow-xs transition hover:shadow-md dark:border-forest-800 dark:bg-forest-900"
              >
                <div>
                  <div className="relative h-44 overflow-hidden bg-forest-950">
                    <img src={cs.image} alt={cs.name} className="h-full w-full object-cover opacity-90" />
                    <span className="absolute top-3 left-3 rounded-md bg-emerald-600 px-2 py-0.5 text-xs font-bold text-white">
                      {cs.availableSpace}
                    </span>
                    <span className="absolute bottom-2 right-2 rounded-md bg-black/60 px-2 py-0.5 text-[10px] text-white">
                      Capacity: {cs.totalCapacity}
                    </span>
                  </div>

                  <div className="p-4 space-y-2.5">
                    <h3 className="text-base font-bold text-forest-900 dark:text-white">
                      {cs.name}
                    </h3>

                    <div className="flex items-center gap-1 text-xs text-forest-600 dark:text-forest-400">
                      <MapPin size={13} className="text-emerald-600 shrink-0" />
                      <span>{cs.location}</span>
                    </div>

                    <div className="rounded-lg bg-teal-50/70 p-2 text-xs dark:bg-forest-950 text-teal-900 dark:text-teal-300 border border-teal-200 dark:border-forest-800">
                      <span className="font-bold">Temperature:</span> {cs.tempRange}
                      <p className="text-[11px] text-forest-600 dark:text-forest-400 mt-0.5">
                        Ideal for: {cs.bestFor}
                      </p>
                    </div>

                    <div className="text-xs text-forest-700 dark:text-forest-300 space-y-1">
                      <div className="flex justify-between">
                        <span>Bag Storage Rate:</span>
                        <strong className="text-forest-900 dark:text-white font-bold">{cs.ratePerBagMonth}</strong>
                      </div>
                      <div className="flex justify-between">
                        <span>Crate Daily Rate:</span>
                        <strong className="text-forest-900 dark:text-white font-bold">{cs.ratePerCrateDay}</strong>
                      </div>
                    </div>

                    {/* Facilities list */}
                    <div className="pt-2 border-t border-forest-100 dark:border-forest-800 space-y-1 text-[11px] text-forest-600 dark:text-forest-400">
                      {cs.facilities.map((f, idx) => (
                        <p key={idx} className="flex items-center gap-1">
                          <span className="text-emerald-600 font-bold">✓</span> {f}
                        </p>
                      ))}
                    </div>
                  </div>
                </div>

                <div className="border-t border-forest-100 bg-forest-50/50 p-4 dark:border-forest-800 dark:bg-forest-950 flex items-center justify-between">
                  <span className="text-xs text-forest-600 dark:text-forest-400 font-mono">
                    {cs.contact}
                  </span>

                  <button
                    type="button"
                    onClick={() => {
                      setSelectedStorage(cs)
                      setBookingSuccess(null)
                      setBookingError('')
                    }}
                    className="rounded-lg bg-emerald-600 px-3.5 py-1.5 text-xs font-semibold text-white shadow-xs hover:bg-emerald-700"
                  >
                    Reserve Space
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Immediate Space Booking Modal */}
      {selectedStorage && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4 backdrop-blur-xs animate-in fade-in">
          <div className="w-full max-w-md rounded-2xl bg-white p-6 shadow-2xl dark:bg-forest-900 border border-emerald-300 dark:border-forest-700">
            {bookingSuccess ? (
              <div className="py-4 text-center space-y-3">
                <CheckCircle2 size={40} className="mx-auto text-emerald-600 mb-1" />
                <h3 className="text-base font-bold text-forest-900 dark:text-white">
                  Chamber Space Reserved!
                </h3>
                <p className="text-xs text-forest-600 dark:text-forest-400">
                  Reference Token: <strong>{bookingSuccess}</strong>
                </p>
                <div className="rounded-lg bg-forest-50 p-3 text-xs text-forest-700 dark:bg-forest-950 dark:text-forest-300 text-left">
                  <p>Facility: <strong>{selectedStorage.name}</strong></p>
                  <p>Address: {selectedStorage.location}</p>
                  <p className="mt-1 text-emerald-700 dark:text-emerald-400 font-semibold">
                    ✓ Present this token code at the unloading gate for immediate entry.
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => setSelectedStorage(null)}
                  className="rounded-lg bg-emerald-600 px-5 py-2 text-xs font-semibold text-white"
                >
                  Done
                </button>
              </div>
            ) : (
              <form onSubmit={handleBookDeposit} className="space-y-3.5">
                <div className="border-b border-forest-100 pb-3 dark:border-forest-800">
                  <h3 className="text-base font-bold text-forest-900 dark:text-white">
                    Book Produce Storage Space
                  </h3>
                  <p className="text-xs text-forest-600 dark:text-forest-400">{selectedStorage.name}</p>
                </div>

                <div className="space-y-2 text-xs">
                  <div className="grid grid-cols-2 gap-2">
                    <div>
                      <label className="block font-semibold text-forest-700 dark:text-forest-300 mb-1">
                        Farmer Name
                      </label>
                      <input
                        type="text"
                        required
                        placeholder="e.g. Ramesh Patel"
                        value={bookingFarmerName}
                        onChange={(e) => setBookingFarmerName(e.target.value)}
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
                        value={bookingPhone}
                        onChange={(e) => setBookingPhone(e.target.value)}
                        className="w-full rounded-lg border border-forest-200 bg-white p-2 text-xs text-forest-900 dark:border-forest-700 dark:bg-forest-950 dark:text-white"
                      />
                    </div>
                  </div>

                  <div>
                    <label className="block font-semibold text-forest-700 dark:text-forest-300 mb-1">
                      Crop / Commodity to Store
                    </label>
                    <input
                      type="text"
                      required
                      value={bookingCrop}
                      onChange={(e) => setBookingCrop(e.target.value)}
                      className="w-full rounded-lg border border-forest-200 bg-white p-2 text-xs text-forest-900 dark:border-forest-700 dark:bg-forest-950 dark:text-white"
                    />
                  </div>

                  <div className="grid grid-cols-2 gap-2">
                    <div>
                      <label className="block font-semibold text-forest-700 dark:text-forest-300 mb-1">
                        Quantity (Bags / Crates)
                      </label>
                      <input
                        type="number"
                        required
                        value={bookingQty}
                        onChange={(e) => setBookingQty(e.target.value)}
                        className="w-full rounded-lg border border-forest-200 bg-white p-2 text-xs text-forest-900 dark:border-forest-700 dark:bg-forest-950 dark:text-white"
                      />
                    </div>
                    <div>
                      <label className="block font-semibold text-forest-700 dark:text-forest-300 mb-1">
                        Estimated Duration
                      </label>
                      <select
                        value={bookingDuration}
                        onChange={(e) => setBookingDuration(e.target.value)}
                        className="w-full rounded-lg border border-forest-200 bg-white p-2 text-xs text-forest-900 dark:border-forest-700 dark:bg-forest-950 dark:text-white"
                      >
                        <option>1 Month (Short)</option>
                        <option>3 Months (Medium)</option>
                        <option>6 Months (Long)</option>
                      </select>
                    </div>
                  </div>

                  <div>
                    <label className="block font-semibold text-forest-700 dark:text-forest-300 mb-1">
                      Vehicle / Arrival Date
                    </label>
                    <input
                      type="date"
                      value={bookingArrivalDate}
                      onChange={(e) => setBookingArrivalDate(e.target.value)}
                      className="w-full rounded-lg border border-forest-200 bg-white p-2 text-xs text-forest-900 dark:border-forest-700 dark:bg-forest-950 dark:text-white"
                    />
                  </div>
                </div>

                {bookingError && (
                  <p className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700" role="alert">
                    {bookingError}
                  </p>
                )}

                <div className="flex justify-end gap-2 pt-2 border-t border-forest-100 dark:border-forest-800">
                  <button
                    type="button"
                    onClick={() => setSelectedStorage(null)}
                    className="rounded-lg border border-forest-200 px-4 py-2 text-xs font-semibold text-forest-700 dark:border-forest-700 dark:text-forest-300"
                  >
                    Cancel
                  </button>
                  <button
                    type="submit"
                    disabled={bookingBusy}
                    className="rounded-lg bg-emerald-600 px-5 py-2 text-xs font-semibold text-white shadow-xs hover:bg-emerald-700 disabled:opacity-50"
                  >
                    {bookingBusy ? 'Reserving…' : 'Confirm Chamber Slot'}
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
