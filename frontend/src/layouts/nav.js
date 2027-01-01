import {
  Award,
  BadgeIndianRupee,
  Bell,
  Bot,
  Boxes,
  Building2,
  CalendarCheck,
  CalendarDays,
  CalendarRange,
  ClipboardCheck,
  ClipboardList,
  CloudRain,
  CloudUpload,
  Compass,
  Droplets,
  ExternalLink,
  FileBarChart2,
  FlaskConical,
  GraduationCap,
  Handshake,
  Headset,
  Images,
  LayoutDashboard,
  Leaf,
  Library,
  LifeBuoy,
  Map,
  MapPin,
  MessageCircle,
  Package,
  QrCode,
  ScrollText,
  Settings,
  ShieldAlert,
  ShieldCheck,
  ShoppingBag,
  Sprout,
  Star,
  Store,
  Sun,
  Target,
  TrendingUp,
  Truck,
  Umbrella,
  User,
  Users,
  Wallet,
  Warehouse,
  Wrench,
} from 'lucide-react'

/**
 * One nav per workspace. A user sees only the sections belonging to the dashboard they
 * are currently in; switching requires a role Django has actually granted.
 * `group` drives headings, `items` drive the links, and every `to` is a real route.
 */

const ACCOUNT_SECTION = {
  group: 'Account',
  items: [
    { to: '/notifications', label: 'Notifications', icon: Bell },
    { to: '/addresses', label: 'Delivery Addresses', icon: MapPin },
    { to: '/offline', label: 'Offline Sync', icon: CloudUpload },
    { to: '/help', label: 'Help & Tickets', icon: LifeBuoy },
    { to: '/profile', label: 'My Profile', icon: User },
    { to: '/settings', label: 'Settings', icon: Settings },
  ],
}

const OVERVIEW_SECTION = (path, label) => ({
  group: 'Overview',
  items: [{ to: path, label, icon: LayoutDashboard }],
})

export const WORKSPACES = {
  farmer: {
    role: 'farmer',
    label: 'Farmer',
    tagline: 'Your farming control centre',
    dashboardPath: '/dashboard',
    sections: [
      OVERVIEW_SECTION('/dashboard', 'Farm Dashboard'),
      {
        group: 'Farm',
        items: [
          { to: '/twin', label: 'Farm Digital Twin', icon: Map },
          { to: '/farms', label: 'My Farms', icon: Sprout },
          { to: '/crops', label: 'Crops', icon: Leaf },
          { to: '/tasks', label: 'Calendar & Tasks', icon: CalendarDays },
          { to: '/irrigation-packages', label: 'Smart Irrigation Packages', icon: Droplets },
          { to: '/well-construction', label: 'Well Construction (Kuvo)', icon: Compass },
          { to: '/irrigation', label: 'Telemetry & Devices', icon: Droplets },
          { to: '/soil', label: 'Soil Health', icon: FlaskConical },
        ],
      },
      {
        group: 'Advisory',
        items: [
          { to: '/planner', label: 'AI Action Planner', icon: Target },
          { to: '/copilot', label: 'AI Farm Copilot', icon: Bot },
          { to: '/recommendations', label: 'Crop Recommendation', icon: Sprout },
          { to: '/assistant', label: 'AI Assistant', icon: Headset },
          { to: '/disease-detection', label: 'Disease Detection', icon: Images },
          { to: '/weather', label: 'Weather', icon: Sun },
          { to: '/alerts', label: 'Weather Alerts', icon: CloudRain },
        ],
      },
      {
        group: 'Protect & Plan',
        items: [
          { to: '/crop-relief', label: 'Destroyed Crop Relief', icon: ShieldAlert },
          { to: '/crop-insurance-plans', label: 'Multi-Crop Insurance Plans', icon: Umbrella },
          { to: '/planning', label: 'Risk & Yield Planner', icon: CalendarRange },
          { to: '/insurance', label: 'My Policies', icon: Umbrella },
          { to: '/insurance/claims', label: 'Claim Tracker', icon: ClipboardCheck },
          { to: '/trace', label: 'Crop Traceability', icon: QrCode },
        ],
      },
      {
        group: 'Selling',
        items: [
          { to: '/my-listings', label: 'My Listings', icon: Store },
          { to: '/inquiries', label: 'Product Questions', icon: MessageCircle },
          { to: '/orders', label: 'Purchase Requests', icon: ClipboardList },
          { to: '/mandi', label: 'Mandi Prices', icon: TrendingUp },
          { to: '/equipment', label: 'Rent Equipment', icon: Wrench },
          { to: '/bookings', label: 'My Bookings', icon: CalendarCheck },
        ],
      },
      {
        group: 'Logistics',
        items: [
          { to: '/cold-storage-solutions', label: 'Cold Storage & Builder', icon: Warehouse },
          { to: '/transport/market', label: 'Book Transport', icon: Truck },
          { to: '/storage/market', label: 'Warehouse Market', icon: Warehouse },
          { to: '/transport/trips', label: 'My Trips', icon: CalendarCheck },
          { to: '/storage/bookings', label: 'My Storage', icon: Package },
          { to: '/cooperative/bulk', label: 'Bulk Input Asks', icon: Boxes },
        ],
      },
      {
        group: 'Money',
        items: [
          { to: '/finance', label: 'Farm Finance', icon: Wallet },
          { to: '/analytics', label: 'Profit & Loss', icon: BadgeIndianRupee },
          { to: '/reports', label: 'Reports', icon: FileBarChart2 },
        ],
      },
      {
        group: 'Knowledge',
        items: [
          { to: '/events', label: 'Event Announcements', icon: CalendarDays },
          { to: '/subsidies', label: 'A-to-Z Subsidies Portal', icon: ScrollText },
          { to: '/schemes', label: 'Govt Schemes', icon: ScrollText },
          { to: '/learning', label: 'Learning Center', icon: Library },
          { to: '/community', label: 'Community', icon: MessageCircle },
          { to: '/consultations', label: 'Expert Consultations', icon: Handshake },
        ],
      },
      ACCOUNT_SECTION,
    ],
  },

  buyer: {
    role: 'buyer',
    label: 'Buyer',
    tagline: 'Source produce from registered farmers',
    dashboardPath: '/buyer',
    sections: [
      OVERVIEW_SECTION('/buyer', 'Buyer Dashboard'),
      {
        group: 'Market',
        items: [
          { to: '/marketplace', label: 'Browse Produce', icon: Store },
          { to: '/inquiries', label: 'Product Questions', icon: MessageCircle },
          { to: '/mandi', label: 'Mandi Prices', icon: TrendingUp },
          { to: '/orders', label: 'My Orders', icon: ClipboardList },
          { to: '/transport/market', label: 'Hire Transport', icon: Truck },
          { to: '/cooperative/bulk', label: 'Bulk Lots', icon: Boxes },
        ],
      },
      {
        group: 'Knowledge',
        items: [
          { to: '/learning', label: 'Learning Center', icon: Library },
          { to: '/community', label: 'Community', icon: MessageCircle },
        ],
      },
      ACCOUNT_SECTION,
    ],
  },

  equipment: {
    role: 'equipment',
    label: 'Equipment Provider',
    tagline: 'List machinery and answer booking requests',
    dashboardPath: '/provider',
    sections: [
      OVERVIEW_SECTION('/provider', 'Provider Dashboard'),
      {
        group: 'Rental business',
        items: [
          { to: '/equipment', label: 'My Machinery', icon: Wrench },
          { to: '/bookings', label: 'Booking Requests', icon: CalendarCheck },
          { to: '/provider/maintenance', label: 'Maintenance Log', icon: ClipboardCheck },
          { to: '/provider/reviews', label: 'Rental Reviews', icon: Star },
          { to: '/orders', label: 'Orders', icon: ClipboardList },
        ],
      },
      {
        group: 'Knowledge',
        items: [
          { to: '/learning', label: 'Learning Center', icon: Library },
          { to: '/community', label: 'Community', icon: MessageCircle },
        ],
      },
      ACCOUNT_SECTION,
    ],
  },

  expert: {
    role: 'expert',
    label: 'Agricultural Expert',
    tagline: 'Answer farmers and publish guidance',
    dashboardPath: '/expert',
    sections: [
      OVERVIEW_SECTION('/expert', 'Expert Dashboard'),
      {
        group: 'Farmer requests',
        items: [
          { to: '/consultations', label: 'Consultation Queue', icon: Handshake },
          { to: '/community', label: 'Community Answers', icon: MessageCircle },
        ],
      },
      {
        group: 'Publishing',
        items: [
          { to: '/learning', label: 'Articles', icon: Library },
          { to: '/schemes', label: 'Govt Schemes', icon: ScrollText },
        ],
      },
      {
        group: 'Profile',
        items: [
          { to: '/expert/profile', label: 'My Expert Profile', icon: Award },
        ],
      },
      ACCOUNT_SECTION,
    ],
  },

  transporter: {
    role: 'transporter',
    label: 'Transporter',
    tagline: 'Your fleet, trip requests and loads on the road',
    dashboardPath: '/transport',
    sections: [
      OVERVIEW_SECTION('/transport', 'Transport Dashboard'),
      {
        group: 'Fleet',
        items: [
          { to: '/transport/fleet', label: 'My Vehicles', icon: Truck },
          { to: '/transport/market', label: 'All Vehicles', icon: Store },
        ],
      },
      {
        group: 'Jobs',
        items: [
          { to: '/transport/trips', label: 'Trip Requests', icon: CalendarCheck },
          { to: '/storage/market', label: 'Find Storage', icon: Warehouse },
        ],
      },
      {
        group: 'Knowledge',
        items: [
          { to: '/learning', label: 'Learning Center', icon: Library },
          { to: '/community', label: 'Community', icon: MessageCircle },
        ],
      },
      ACCOUNT_SECTION,
    ],
  },

  warehouse: {
    role: 'warehouse',
    label: 'Warehouse Operator',
    tagline: 'Godowns, cold storage and the deposits booked into them',
    dashboardPath: '/storage',
    sections: [
      OVERVIEW_SECTION('/storage', 'Storage Dashboard'),
      {
        group: 'Facilities',
        items: [
          { to: '/storage/facilities', label: 'My Storage Sites', icon: Warehouse },
          { to: '/storage/market', label: 'All Storage Sites', icon: Store },
        ],
      },
      {
        group: 'Deposits',
        items: [
          { to: '/storage/bookings', label: 'Deposit Requests', icon: Package },
          { to: '/transport/market', label: 'Find Transport', icon: Truck },
        ],
      },
      {
        group: 'Knowledge',
        items: [
          { to: '/learning', label: 'Learning Center', icon: Library },
          { to: '/community', label: 'Community', icon: MessageCircle },
        ],
      },
      ACCOUNT_SECTION,
    ],
  },

  cooperative: {
    role: 'cooperative',
    label: 'FPO / Cooperative Manager',
    tagline: 'Members, bulk input buying and collective marketing',
    dashboardPath: '/cooperative',
    sections: [
      OVERVIEW_SECTION('/cooperative', 'Cooperative Dashboard'),
      {
        group: 'Society',
        items: [
          { to: '/cooperative/societies', label: 'My Societies', icon: Building2 },
          { to: '/cooperative/members', label: 'Members', icon: Users },
        ],
      },
      {
        group: 'Trade',
        items: [
          { to: '/cooperative/bulk', label: 'Bulk Purchases & Sales', icon: Boxes },
          { to: '/marketplace', label: 'Produce Market', icon: Store },
          { to: '/mandi', label: 'Mandi Prices', icon: TrendingUp },
          { to: '/storage/market', label: 'Find Storage', icon: Warehouse },
        ],
      },
      {
        group: 'Knowledge',
        items: [
          { to: '/schemes', label: 'Govt Schemes', icon: ScrollText },
          { to: '/learning', label: 'Learning Center', icon: Library },
          { to: '/community', label: 'Community', icon: MessageCircle },
        ],
      },
      ACCOUNT_SECTION,
    ],
  },

  field_officer: {
    role: 'field_officer',
    label: 'Field Officer',
    tagline: 'Village visits, crop observations and follow-up work',
    dashboardPath: '/field',
    sections: [
      OVERVIEW_SECTION('/field', 'Field Dashboard'),
      {
        group: 'Fieldwork',
        items: [
          { to: '/field/visits', label: 'Farm Visits', icon: ClipboardCheck },
          { to: '/field/observations', label: 'Crop Observations', icon: Leaf },
          { to: '/field/follow-ups', label: 'Follow-up Tasks', icon: CalendarCheck },
        ],
      },
      {
        group: 'Advisory',
        items: [
          { to: '/consultations', label: 'Expert Consultations', icon: Handshake },
          { to: '/schemes', label: 'Govt Schemes', icon: ScrollText },
          { to: '/mandi', label: 'Mandi Prices', icon: TrendingUp },
        ],
      },
      {
        group: 'Knowledge',
        items: [
          { to: '/learning', label: 'Learning Center', icon: Library },
          { to: '/community', label: 'Community', icon: MessageCircle },
        ],
      },
      ACCOUNT_SECTION,
    ],
  },

  support: {
    role: 'support',
    label: 'Support Staff',
    tagline: 'The ticket queue, answers and internal notes',
    dashboardPath: '/support',
    sections: [
      OVERVIEW_SECTION('/support', 'Support Dashboard'),
      {
        group: 'Queue',
        items: [
          { to: '/support/tickets', label: 'All Tickets', icon: LifeBuoy },
          { to: '/notifications', label: 'Alerts Feed', icon: Bell },
        ],
      },
      {
        group: 'Platform',
        items: [
          { to: '/marketplace', label: 'Listings', icon: Store },
          { to: '/orders', label: 'Orders', icon: ClipboardList },
          { to: '/transport/trips', label: 'Transport Trips', icon: Truck },
          { to: '/storage/bookings', label: 'Storage Bookings', icon: Package },
        ],
      },
      {
        group: 'Knowledge',
        items: [
          { to: '/learning', label: 'Learning Center', icon: Library },
          { to: '/schemes', label: 'Govt Schemes', icon: ScrollText },
        ],
      },
      ACCOUNT_SECTION,
    ],
  },

  admin: {
    role: 'admin',
    label: 'Administrator',
    tagline: 'Platform health and Django administration',
    dashboardPath: '/admin',
    sections: [
      OVERVIEW_SECTION('/admin', 'Platform Dashboard'),
      {
        group: 'Control room',
        items: [
          { to: '/admin/users', label: 'Users & Roles', icon: Users },
          { to: '/admin/verifications', label: 'Verification Centre', icon: ClipboardCheck },
          { to: '/admin/marketplace', label: 'Marketplace Management', icon: Store },
          { to: '/admin/analytics', label: 'Analytics & Reports', icon: FileBarChart2 },
          { to: '/admin/ai', label: 'AI & ML Management', icon: Bot },
          { to: '/admin/audit', label: 'Security & Audit', icon: ShieldCheck },
        ],
      },
      {
        group: 'Platform',
        items: [
          { to: '/marketplace', label: 'Listings (read-only)', icon: Store },
          { to: '/orders', label: 'Orders', icon: ClipboardList },
          { to: '/bookings', label: 'Bookings', icon: CalendarCheck },
          { to: '/consultations', label: 'Consultations', icon: Handshake },
          { to: '/support/tickets', label: 'Support Tickets', icon: LifeBuoy },
          { to: '/transport/trips', label: 'Transport Trips', icon: Truck },
          { to: '/storage/bookings', label: 'Storage Deposits', icon: Package },
          { to: '/cooperative/bulk', label: 'Bulk Trades', icon: Boxes },
          { to: '/field/visits', label: 'Field Visits', icon: ClipboardCheck },
          { to: '/insurance/claims', label: 'Insurance Claims', icon: Umbrella },
          { to: '/trace', label: 'Trace Codes', icon: QrCode },
          { to: '/settings', label: 'Integrations & API', icon: Settings },
        ],
      },
      {
        group: 'Django administration',
        items: [
          {
            to: '/django/admin/',
            label: 'Open Django Admin',
            icon: ExternalLink,
            external: true,
          },
        ],
      },
      ACCOUNT_SECTION,
    ],
  },
}

export const WORKSPACE_ORDER = [
  'farmer',
  'buyer',
  'equipment',
  'transporter',
  'warehouse',
  'cooperative',
  'expert',
  'field_officer',
  'support',
  'admin',
]

export const WORKSPACE_ICONS = {
  farmer: Sprout,
  buyer: ShoppingBag,
  equipment: Wrench,
  transporter: Truck,
  warehouse: Warehouse,
  cooperative: Users,
  expert: GraduationCap,
  field_officer: ClipboardCheck,
  support: Headset,
  admin: ShieldCheck,
}

export function workspaceFor(role) {
  return WORKSPACES[role] || WORKSPACES.farmer
}

export function navSectionsFor(role) {
  return workspaceFor(role).sections
}

/** Flat list for the current workspace, used for page titles and route checks. */
export function navItemsFor(role) {
  return navSectionsFor(role).flatMap((section) => section.items)
}

const EVERY_ITEM = WORKSPACE_ORDER.flatMap((role) => navItemsFor(role))

/** Which workspace owns a dashboard route (`/buyer` → 'buyer'), or null for a normal page. */
export function workspaceOwningPath(pathname) {
  return WORKSPACE_ORDER.find((role) => WORKSPACES[role].dashboardPath === pathname) || null
}

/**
 * Current workspace wins so a shared page reads correctly per role ("/orders" is a
 * farmer's purchase requests but a buyer's own order list); other workspaces are the
 * fallback for pages a role can open but does not list in its own sidebar.
 * Longest matching path wins, because "/transport" and "/transport/market" are different
 * pages and a plain prefix search would title the market page as the dashboard.
 */
export function titleForPath(pathname, role) {
  const matches = navItemsFor(role)
    .concat(EVERY_ITEM)
    .filter((entry) => pathname === entry.to || pathname.startsWith(`${entry.to}/`))
  if (!matches.length) return 'AgriSathi'
  return matches.sort((a, b) => b.to.length - a.to.length)[0].label
}
