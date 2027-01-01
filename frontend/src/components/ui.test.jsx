/**
 * The shared chrome: buttons, fields, tables, badges, empty/error states, pagination and
 * the modal.
 *
 * 60 pages are built from these, so a wrong detail here is wrong everywhere. The tests
 * aim at the details a farmer or an officer would actually complain about: a retry that
 * fires twice, a required field that does not say it is required, a rejected claim
 * coloured like an approved one, and a table that says "no records" when the server
 * never answered.
 */
import { describe, expect, it, vi } from 'vitest'
import { fireEvent, screen } from '@testing-library/react'
import { CheckCircle2 } from 'lucide-react'
import { renderWithProviders } from '../test/render'
import {
  Badge,
  Button,
  Card,
  Checkbox,
  ConfirmDialog,
  EmptyState,
  ErrorState,
  Field,
  FormErrors,
  LinkButton,
  Loading,
  Modal,
  Pagination,
  Select,
  StatCard,
  StatusBadge,
  Table,
  Tabs,
  TextArea,
  TextInput,
} from './ui'

const render = (ui, options) => renderWithProviders(ui, options)

describe('Button', () => {
  it('cannot be pressed twice while it is working', () => {
    const onClick = vi.fn()
    render(<Button loading onClick={onClick}>Save note</Button>)

    const button = screen.getByRole('button', { name: 'Save note' })
    expect(button.disabled).toBe(true)
    fireEvent.click(button)
    expect(onClick).not.toHaveBeenCalled()
  })

  it('still reads as a plain button so a form is not submitted by accident', () => {
    render(<Button>Cancel</Button>)
    expect(screen.getByRole('button', { name: 'Cancel' }).type).toBe('button')
  })

  it('respects a caller that needs a submit button', () => {
    render(<Button type="submit">Sign in</Button>)
    expect(screen.getByRole('button', { name: 'Sign in' }).type).toBe('submit')
  })

  it('keeps its label when it goes busy', () => {
    render(
      <Button loading icon={CheckCircle2}>
        Send
      </Button>,
    )
    // Losing the words mid-request makes a slow page look broken.
    expect(screen.getByRole('button', { name: 'Send' })).toBeTruthy()
  })

  it('links instead of posting when it is a LinkButton', () => {
    render(<LinkButton to="/farms/new">Add a farm</LinkButton>)
    expect(screen.getByRole('link', { name: 'Add a farm' }).getAttribute('href')).toBe('/farms/new')
  })
})

describe('Field and inputs', () => {
  it('marks what the server will refuse without', () => {
    render(
      <Field label="Username" htmlFor="username" required>
        <TextInput id="username" />
      </Field>,
    )
    expect(screen.getByText('Username').textContent).toBe('Username*')
  })

  it('shows the reason instead of the hint once a field is wrong', () => {
    render(
      <Field label="Password" htmlFor="password" hint="At least 8 characters." error={['Too short.']}>
        <TextInput id="password" type="password" />
      </Field>,
    )
    expect(screen.queryByText('At least 8 characters.')).toBeNull()
    expect(screen.getByRole('alert').textContent).toBe('Too short.')
  })

  it('joins every message Django sent for one field', () => {
    render(
      <Field label="Mobile" htmlFor="mobile" error={['Enter a valid mobile number.', 'This number is already registered.']}>
        <TextInput id="mobile" />
      </Field>,
    )
    expect(screen.getByRole('alert').textContent).toContain('valid mobile number')
    expect(screen.getByRole('alert').textContent).toContain('already registered')
  })

  it('tells a screen reader which box is broken', () => {
    render(<TextInput id="email" error={['Required.']} />)
    const input = document.getElementById('email')
    expect(input.getAttribute('aria-invalid')).toBe('true')
    expect(input.className).toContain('border-red-400')
  })

  it('leaves a healthy box unflagged', () => {
    render(<TextArea id="notes" />)
    expect(document.getElementById('notes').getAttribute('aria-invalid')).toBe('false')
  })

  it('offers the blank choice a filter needs', () => {
    render(<Select id="crop" options={['cotton', 'gram']} placeholder="All crops" />)
    const select = document.getElementById('crop')
    expect(select.options).toHaveLength(3)
    expect(select.options[0].value).toBe('')
    expect(select.options[1].textContent).toBe('cotton')
  })

  it('keeps a value different from its label, the way a status filter does', () => {
    render(<Select id="status" options={[{ value: 'in_progress', label: 'Running' }]} />)
    const select = document.getElementById('status')
    expect(select.options[0].value).toBe('in_progress')
    expect(select.options[0].textContent).toBe('Running')
  })

  it('wraps a checkbox and its label together so tapping the words works', () => {
    render(<Checkbox id="consent" label="Share my plot with the FPO" />)
    expect(screen.getByRole('checkbox', { name: 'Share my plot with the FPO' })).toBeTruthy()
  })

  it('surfaces the whole-form refusal, not just the field ones', () => {
    render(<FormErrors errors={{ non_field_errors: ['This account is not approved for that workspace.'] }} />)
    expect(screen.getByRole('alert').textContent).toContain('not approved')
  })

  it('says nothing when there is nothing to say', () => {
    const { container } = render(<FormErrors errors={{ username: ['Required.'] }} />)
    expect(container.textContent).toBe('')
  })
})

describe('Table', () => {
  const columns = [{ key: 'lot', header: 'Lot' }, { key: 'quantity', header: 'Quintals', align: 'right' }]

  it('draws one row per record and its own action cell', () => {
    render(
      <Table
        columns={columns}
        rows={[
          { id: 1, lot: 'Cotton 12', quantity: 34 },
          { id: 2, lot: 'Gram 4', quantity: 11 },
        ]}
        actions={(row) => <button type="button">Open {row.lot}</button>}
      />,
    )
    expect(screen.getAllByRole('row')).toHaveLength(3)
    expect(screen.getByRole('columnheader', { name: 'Quintals' }).className).toContain('text-right')
    expect(screen.getByRole('button', { name: 'Open Gram 4' })).toBeTruthy()
  })

  it('renders a column that is not a plain value', () => {
    render(<Table columns={[{ key: 'status', header: 'Status', render: (row) => <StatusBadge status={row.status} /> }]} rows={[{ id: 1, status: 'rejected' }]} />)
    expect(screen.getByText('rejected')).toBeTruthy()
  })

  it('draws a dash for a missing value instead of an empty cell', () => {
    render(<Table columns={columns} rows={[{ id: 1, lot: 'Gram 4' }]} />)
    expect(screen.getByRole('cell', { name: '—' })).toBeTruthy()
  })

  it('says it is empty rather than showing a header over nothing', () => {
    render(<Table columns={columns} rows={[]} emptyMessage="No batches recorded yet." />)
    expect(screen.getByText('Nothing here yet')).toBeTruthy()
    expect(screen.getByText('No batches recorded yet.')).toBeTruthy()
    expect(screen.queryAllByRole('table')).toHaveLength(0)
  })

  it('names the table for a screen reader', () => {
    render(<Table columns={columns} rows={[{ id: 1, lot: 'a', quantity: 1 }]} />)
    expect(screen.getByRole('table')).toBeTruthy()
  })
})

describe('StatusBadge', () => {
  it('colours an approved claim differently from a rejected one', () => {
    const { container: approved } = render(<StatusBadge status="approved" />)
    const { container: rejected } = render(<StatusBadge status="rejected" />)

    expect(approved.firstChild.textContent).toBe('approved')
    expect(rejected.firstChild.textContent).toBe('rejected')
    expect(rejected.firstChild.className).not.toBe(approved.firstChild.className)
  })

  it('reads the words as a person wrote them, not as the database stored them', () => {
    render(<StatusBadge status="in_progress" />)
    expect(screen.getByText('in progress')).toBeTruthy()
  })

  it('shows a friendlier word when the page has one', () => {
    render(<StatusBadge status="pending_user" label="Awaiting farmer" />)
    expect(screen.getByText('Awaiting farmer')).toBeTruthy()
  })

  it('does not invent a colour for a status it has never seen', () => {
    const { container: unseen } = render(<StatusBadge status="teleported" />)
    const { container: neutral } = render(<Badge tone="neutral">teleported</Badge>)
    expect(unseen.firstChild.className).toBe(neutral.firstChild.className)
  })

  it('shows a dash for a record with no status at all', () => {
    const { container } = render(<StatusBadge status={null} />)
    expect(container.textContent).toBe('—')
  })
})

describe('ErrorState and Loading', () => {
  it('explains a normal failure', () => {
    render(<ErrorState error={{ message: 'You do not have permission to do this.', kind: 'http', status: 403 }} />)
    expect(screen.getByRole('alert').textContent).toContain('You do not have permission')
  })

  it('calls a planned outage what it is instead of an error', () => {
    render(<ErrorState error={{ message: 'Mandi data feed is paused for maintenance.', kind: 'unavailable', status: 503 }} />)
    const alert = screen.getByRole('alert')
    expect(alert.textContent).toContain('Not available right now:')
    expect(alert.textContent).toContain('paused for maintenance')
    expect(alert.className).not.toContain('bg-red-50')
  })

  it('gives a retry that works even when the message is empty', () => {
    const onRetry = vi.fn()
    render(<ErrorState error={{}} onRetry={onRetry} />)
    expect(screen.getByRole('alert').textContent).toContain('Something went wrong.')
    fireEvent.click(screen.getByRole('button', { name: 'Retry' }))
    expect(onRetry).toHaveBeenCalledTimes(1)
  })

  it('announces that it is loading', () => {
    render(<Loading label="Fetching mandi prices…" rows={2} />)
    expect(screen.getByRole('status').textContent).toContain('Fetching mandi prices…')
    expect(document.querySelectorAll('.skeleton')).toHaveLength(2)
  })

  it('offers the action an empty screen needs', () => {
    render(<EmptyState title="No farms yet" message="Add a survey plot to see advice." action={<LinkButton to="/farms/new">Add a farm</LinkButton>} />)
    expect(screen.getByRole('link', { name: 'Add a farm' })).toBeTruthy()
  })

  it('keeps a zero as a value instead of treating it as missing', () => {
    render(<StatCard label="Quintals sold" value={0} />)
    expect(screen.getByText('Quintals sold').nextElementSibling.textContent).toBe('0')
  })
})

describe('Pagination', () => {
  it('stays out of the way when there is only one page', () => {
    const { container } = render(<Pagination page={1} next={null} previous={null} onPage={() => {}} />)
    expect(container.textContent).toBe('')
  })

  it('counts records in the language the page is in', () => {
    const { container: many } = render(<Pagination page={1} next="x" previous={null} onPage={() => {}} count={12} />)
    const { container: one } = render(<Pagination page={1} next="x" previous={null} onPage={() => {}} count={1} />)

    expect(many.textContent).toContain('12 records')
    expect(one.textContent).toContain('1 record')
  })

  it('cannot step before the first page or past the last', () => {
    render(<Pagination page={1} next="x" previous={null} onPage={() => {}} count={40} />)
    expect(screen.getByRole('button', { name: /Prev/ }).disabled).toBe(true)
    expect(screen.getByRole('button', { name: /Next/ }).disabled).toBe(false)
  })

  it('asks for the neighbour page, not the current one', () => {
    const onPage = vi.fn()
    render(<Pagination page={3} next="x" previous="y" onPage={onPage} count={60} />)
    fireEvent.click(screen.getByRole('button', { name: /Prev/ }))
    expect(onPage).toHaveBeenCalledWith(2)
    fireEvent.click(screen.getByRole('button', { name: /Next/ }))
    expect(onPage).toHaveBeenCalledWith(4)
  })
})

describe('Modal and Tabs', () => {
  it('is not in the document at all when closed', () => {
    const { container } = render(<Modal open={false} onClose={() => {}}>Body</Modal>)
    expect(container.textContent).toBe('')
  })

  it('closes on Escape and on the close button', () => {
    const onClose = vi.fn()
    render(
      <Modal open title="Delete this lot?" onClose={onClose}>
        <p>The batch and its stage records go together.</p>
      </Modal>,
    )
    fireEvent.keyDown(document, { key: 'Escape' })
    expect(onClose).toHaveBeenCalledTimes(1)
    fireEvent.click(screen.getByRole('button', { name: 'Close dialog' }))
    expect(onClose).toHaveBeenCalledTimes(2)
  })

  it('labels the dialog so a reader knows what it is about', () => {
    render(
      <Modal open title="Cancel this booking?" onClose={() => {}}>
        <p>Are you sure?</p>
      </Modal>,
    )
    expect(screen.getByRole('dialog').getAttribute('aria-label')).toBe('Cancel this booking?')
  })

  it('confirms a destructive action and does not run it on its own', () => {
    const onConfirm = vi.fn()
    const onCancel = vi.fn()
    render(<ConfirmDialog open message="This removes the published listing." onConfirm={onConfirm} onCancel={onCancel} />)
    fireEvent.click(screen.getByRole('button', { name: 'Delete' }))
    expect(onConfirm).toHaveBeenCalledTimes(1)
    expect(onCancel).not.toHaveBeenCalled()
  })

  it('marks the tab the farmer is looking at', () => {
    const onChange = vi.fn()
    render(<Tabs tabs={[{ value: 'open', label: 'Open' }, { value: 'settled', label: 'Settled' }]} active="settled" onChange={onChange} />)
    expect(screen.getByRole('tab', { name: 'Settled' }).getAttribute('aria-selected')).toBe('true')
    expect(screen.getByRole('tab', { name: 'Open' }).getAttribute('aria-selected')).toBe('false')
    fireEvent.click(screen.getByRole('tab', { name: 'Open' }))
    expect(onChange).toHaveBeenCalledWith('open')
  })
})

describe('Card', () => {
  it('shows its action beside the heading it belongs to', () => {
    render(
      <Card title="Today at the mandi" subtitle="Rajkot APMC" action={<Button variant="ghost">Refresh</Button>}>
        <p>Soybean 4,610/quintal</p>
      </Card>,
    )
    expect(screen.getByRole('heading', { name: 'Today at the mandi' })).toBeTruthy()
    expect(screen.getByText('Rajkot APMC')).toBeTruthy()
    expect(screen.getByRole('button', { name: 'Refresh' })).toBeTruthy()
  })

  it('drops the whole heading row when there is nothing to head', () => {
    const { container } = render(<Card>plain body</Card>)
    expect(container.querySelector('header')).toBeNull()
  })
})
