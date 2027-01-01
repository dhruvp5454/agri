# AgriSathi Frontend Conventions (MANDATORY for page builders)

Root: `AgriSathi/frontend` (this repository)
Stack: React 18 + Vite + react-router-dom v6 + Tailwind (custom `forest/olive/cream/earth/harvest` palette) + lucide-react + recharts + axios.

## Read before writing any page
1. `src/pages/Farms.jsx` and `src/pages/Crops.jsx` — the exemplar pages. Copy their structure exactly.
2. `src/components/ui.jsx` — every primitive (Button, Card, StatCard, Badge, StatusBadge, Field, TextInput, TextArea, Select, FormErrors, Table, Loading, EmptyState, ErrorState, Modal, ConfirmDialog, PageHeader, Pagination, Tabs, LinkButton, Checkbox).
3. `src/services/api.js` (`api`, `unwrapList`, `buildQuery`, `toFormData`, `normalizeError`), `src/services/index.js`, `src/services/resource.js` (`createResource`).
4. `src/hooks/useApi.js` (`useApi`, `useDebounced`) and `src/hooks/useList.js` (`useList`).
5. `src/utils/format.js` (money, num, dateOnly, dateTime, relativeTime, dayStatus, toDateInputValue, errorMessage, fieldErrors) and `src/utils/constants.js`.
6. `src/context/AuthContext.jsx` (`useAuth`), `src/context/ToastContext.jsx` (`useToast`).
7. **The actual Django files for your features**: `backend/<app>/serializers.py`, `views.py`, `urls.py`. Match field names, endpoints, filters and response shapes exactly — do not guess.

## Hard rules
- **No hardcoded demo arrays** presented as user data. All list/detail data comes from the API.
- **No fake success messages**: only toast success after the request resolves.
- **Every button must do something real** (open a modal, call an API, navigate). No dead controls.
- Every page needs **loading** (`Loading`), **error** (`ErrorState` with `onRetry`), and **empty** (`EmptyState` with a primary action) states.
- Forms: use `Field` + `TextInput/Select/TextArea`, `FormErrors`, server errors via `fieldErrors(err)`, submit disabled while busy. Validate required fields client-side too.
- Destructive actions require `ConfirmDialog`.
- Page shell: `<PageHeader title description breadcrumbs=[{label,to},...] actions={...} />`.
- Design: forest green / cream / earth tones, `card`, `btn-primary`, generous spacing, responsive `grid gap-4 sm:grid-cols-2 lg:grid-cols-3`. No blue dashboards.
- Accessibility: labels tied to inputs (`htmlFor`/`id`), `aria-label` on icon-only buttons, tables get real column headers, dialogs use the provided `Modal`.
- Charts: recharts with `ResponsiveContainer`, axis labels, and legends; handle empty series (show `EmptyState` instead of an empty chart).
- Money from DRF is a **string** — convert with `Number()` for math, display with `money()`.
- Paginated responses: `{count, next, previous, results}` — use `unwrapList` or `createResource`.
- If a needed service function is missing, call `api.get(...)` directly inside your page file. **Do NOT edit shared files** (`services/index.js`, `components/ui.jsx`, `App.jsx`, `main.jsx`, hooks, utils) — other agents work in parallel and shared edits conflict.
- **Do NOT run `npm run build` or `npm run dev`** — the orchestrator verifies the build centrally after all agents finish. Verify your code by re-reading imports/field names against the backend serializers, and by running your own page's tests: `npm test src/pages/<yourpage>` needs no server and touches only files you own.
- New pages that drive a submit get a co-located `src/pages/<name>.test.jsx` built on `src/test/render.jsx` (`renderSettled`, `account()`) — mock only `services/auth`, keep the providers real, and apply mock overrides *after* rendering.

## Files you own
Only the page files listed in your assignment, under `src/pages/`. Route paths already exist in `src/App.jsx` — do not add routes.
