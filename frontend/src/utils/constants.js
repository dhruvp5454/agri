export const LANGUAGES = [
  { value: 'en', label: 'English' },
  { value: 'hi', label: 'हिन्दी (Hindi)' },
  { value: 'gu', label: 'ગુજરાતી (Gujarati)' },
  { value: 'mr', label: 'मराठी (Marathi)' },
]

export const SOIL_TYPES = [
  'loamy', 'clay', 'sandy', 'silty', 'red', 'black', 'alluvial', 'laterite', 'other',
].map((v) => ({ value: v, label: v[0].toUpperCase() + v.slice(1) }))

export const AREA_UNITS = [
  { value: 'acre', label: 'Acre' },
  { value: 'hectare', label: 'Hectare' },
  { value: 'guntha', label: 'Guntha' },
  { value: 'bigha', label: 'Bigha' },
  { value: 'ground', label: 'Ground' },
  { value: 'cent', label: 'Cent' },
]

export const IRRIGATION_METHODS = [
  { value: 'canal', label: 'Canal' },
  { value: 'borewell', label: 'Borewell / Tube well' },
  { value: 'drip', label: 'Drip' },
  { value: 'sprinkler', label: 'Sprinkler' },
  { value: 'rainfed', label: 'Rain-fed' },
  { value: 'river', label: 'River / Pond' },
  { value: 'other', label: 'Other' },
]

export const CROP_SEASONS = [
  { value: 'kharif', label: 'Kharif' },
  { value: 'rabi', label: 'Rabi' },
  { value: 'zayed', label: 'Zayed (Summer)' },
  { value: 'perennial', label: 'Perennial' },
  { value: 'other', label: 'Other' },
]

export const CROP_STATUSES = [
  { value: 'planned', label: 'Planned' },
  { value: 'active', label: 'Active' },
  { value: 'harvested', label: 'Harvested' },
  { value: 'cancelled', label: 'Cancelled' },
]

export const TASK_TYPES = [
  { value: 'sowing', label: 'Sowing' },
  { value: 'irrigation', label: 'Irrigation' },
  { value: 'fertilizing', label: 'Fertilizing' },
  { value: 'pest_monitoring', label: 'Pest monitoring' },
  { value: 'harvesting', label: 'Harvesting' },
  { value: 'other', label: 'Other' },
]

export const TASK_STATUSES = [
  { value: 'pending', label: 'Pending' },
  { value: 'in_progress', label: 'In progress' },
  { value: 'completed', label: 'Completed' },
]

export const PRIORITIES = [
  { value: 'low', label: 'Low' },
  { value: 'medium', label: 'Medium' },
  { value: 'high', label: 'High' },
]

export const TRANSACTION_TYPES = [
  { value: 'income', label: 'Income' },
  { value: 'expense', label: 'Expense' },
]

export const INCOME_CATEGORIES = [
  { value: 'crop_sale', label: 'Crop sale' },
  { value: 'other_income', label: 'Other income' },
]

export const EXPENSE_CATEGORIES = [
  { value: 'seed', label: 'Seed' },
  { value: 'fertilizer', label: 'Fertilizer' },
  { value: 'labor', label: 'Labor' },
  { value: 'equipment', label: 'Equipment' },
  { value: 'irrigation', label: 'Irrigation' },
  { value: 'transport', label: 'Transport' },
  { value: 'rent', label: 'Rent' },
  { value: 'other', label: 'Other' },
]

export const QUANTITY_UNITS = [
  { value: 'kg', label: 'Kilogram (kg)' },
  { value: 'quintal', label: 'Quintal (100 kg)' },
  { value: 'ton', label: 'Ton' },
]

export const LISTING_STATUSES = [
  { value: 'available', label: 'Available' },
  { value: 'partially_sold', label: 'Partially sold' },
  { value: 'sold_out', label: 'Sold out' },
  { value: 'removed', label: 'Removed' },
]

export const ORDER_STATUSES = [
  { value: 'pending', label: 'Pending' },
  { value: 'accepted', label: 'Accepted' },
  { value: 'rejected', label: 'Rejected' },
  { value: 'completed', label: 'Completed' },
  { value: 'cancelled', label: 'Cancelled' },
]

export const EQUIPMENT_CATEGORIES = [
  { value: 'tractor', label: 'Tractor' },
  { value: 'power_tiller', label: 'Power tiller' },
  { value: 'sprayer', label: 'Sprayer' },
  { value: 'pump', label: 'Water pump' },
  { value: 'harvester', label: 'Harvester' },
  { value: 'drip_kit', label: 'Drip kit' },
  { value: 'other', label: 'Other' },
]

export const COMMUNITY_CATEGORIES = [
  { value: 'question', label: 'Question' },
  { value: 'showcase', label: 'Farm showcase' },
  { value: 'price_discussion', label: 'Price discussion' },
  { value: 'pest_alert', label: 'Pest alert' },
  { value: 'general', label: 'General' },
]

export const LEARNING_CATEGORIES = [
  { value: 'crop_management', label: 'Crop management' },
  { value: 'soil', label: 'Soil' },
  { value: 'irrigation', label: 'Irrigation' },
  { value: 'pest_management', label: 'Pest management' },
  { value: 'sustainable_farming', label: 'Sustainable farming' },
  { value: 'post_harvest', label: 'Post harvest' },
  { value: 'economics', label: 'Economics' },
]

export const SCHEME_CATEGORIES = [
  { value: 'credit', label: 'Credit' },
  { value: 'subsidy', label: 'Subsidy' },
  { value: 'insurance', label: 'Insurance' },
  { value: 'income_support', label: 'Income support' },
  { value: 'marketing', label: 'Marketing' },
  { value: 'irrigation', label: 'Irrigation' },
  { value: 'soil', label: 'Soil' },
  { value: 'other', label: 'Other' },
]

export const NOTIFICATION_CATEGORIES = [
  { value: 'general', label: 'General' },
  { value: 'task', label: 'Task' },
  { value: 'order', label: 'Order' },
  { value: 'booking', label: 'Booking' },
  { value: 'weather', label: 'Weather' },
  { value: 'planner', label: 'Planner' },
  { value: 'system', label: 'System' },
]

export function optionsOf(source) {
  return source
}
