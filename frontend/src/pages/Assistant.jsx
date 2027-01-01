import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Bot, KeyRound, MessagesSquare, Plus, RefreshCw, Send, Sparkles, Trash2, User } from 'lucide-react'
import { assistant, system } from '../services'
import { api, buildQuery, unwrapList } from '../services/api'
import { useApi, useDebounced } from '../hooks/useApi'
import { useToast } from '../context/ToastContext'
import { SearchBox } from '../layouts/AppLayout'
import {
  Badge,
  Button,
  Card,
  Checkbox,
  ConfirmDialog,
  EmptyState,
  ErrorState,
  Field,
  LinkButton,
  Loading,
  PageHeader,
  Select,
  StatCard,
  TextArea,
} from '../components/ui'
import { LANGUAGES } from '../utils/constants'
import { dateTime, errorMessage, relativeTime } from '../utils/format'
import { useLanguage } from '../i18n/LanguageContext'
import { useDictation } from '../i18n/speech'
import { MicButton, SpeakButton } from '../i18n/VoiceControls'

/**
 * AI Kisan chat assistant.
 *
 * Backend contract (assistant/serializers.py + assistant/views.py + ai_engine/assistant/*):
 *   GET  /assistant/conversations/            ConversationSerializer
 *         -> id, title, language, message_count, last_message, created_at, updated_at
 *         filters: `language`, `search` (title icontains); paginated {count,next,previous,results}
 *   GET  /assistant/conversations/{pk}/messages/ MessageSerializer
 *         -> id, conversation, role, content, mode, knowledge_entry, provider_model, created_at
 *   POST /assistant/chat/                     {message, conversation_id, farm_context}
 *         -> success, reply, mode, conversation_id, message_id, user_message_id,
 *            knowledge_entry, model, ai_configured, created_at
 *   DELETE /assistant/conversations/{pk}/      -> 204
 *
 * `mode` is the backend's own provenance marker: "ai" = external provider answered,
 * "fallback" = curated offline knowledge base (assistant/models.py Message.Mode).
 * With a key configured but a provider failure the API answers HTTP 502
 * (`ai_provider_unavailable`) after storing the question; we surface that verbatim and
 * never render a client-side substitute answer.
 */

// ChatRequestSerializer: message is max_length=4000 and needs >= 2 chars after strip().
const MESSAGE_MAX_LENGTH = 4000

const MODE_META = {
  ai: { tone: 'success', label: 'AI generated' },
  fallback: { tone: 'warning', label: 'Offline knowledge base' },
}

const PAGE_SIZE = 100 // StandardResultsPagination max_page_size

function ModeBadge({ message }) {
  const meta = MODE_META[message.mode]
  if (!meta) {
    // Anything the backend reports beyond the two documented modes is shown as-is.
    return <Badge tone="neutral">{message.mode || 'mode not reported'}</Badge>
  }
  const detail =
    message.mode === 'ai' ? message.provider_model : message.knowledge_entry
  return (
    <Badge tone={meta.tone}>
      {meta.label}
      {detail ? ` · ${detail}` : ''}
    </Badge>
  )
}

function MessageBubble({ message, pending }) {
  const isUser = message.role === 'user'
  return (
    <li className={isUser ? 'flex justify-end' : 'flex justify-start'}>
      <div className={`w-full ${isUser ? 'max-w-[85%]' : 'max-w-[92%]'}`}>
        <div
          className={`rounded-xl2 border px-4 py-3 ${
            isUser ? 'border-forest-200 bg-forest-50' : 'border-cream-300 bg-white'
          }`}
        >
          <div className="mb-2 flex flex-wrap items-center gap-2 text-xs font-semibold text-forest-500">
            <span className="inline-flex items-center gap-1.5">
              {isUser ? <User size={13} aria-hidden="true" /> : <Bot size={13} aria-hidden="true" />}
              {isUser ? 'You' : 'AgriSathi assistant'}
            </span>
            {!isUser && message.mode ? <ModeBadge message={message} /> : null}
            {!isUser && message.content ? <SpeakButton text={message.content} compact /> : null}
            {message.created_at ? (
              <time dateTime={message.created_at} title={dateTime(message.created_at)} className="tabular-nums">
                {dateTime(message.created_at)}
              </time>
            ) : (
              <span>{pending ? 'Sending…' : 'No timestamp returned'}</span>
            )}
          </div>
          <p className="whitespace-pre-wrap break-words text-sm text-forest-900">{message.content}</p>
        </div>
      </div>
    </li>
  )
}

export default function Assistant() {
  const toast = useToast()
  const { speechTag } = useLanguage()
  const dictation = useDictation(speechTag)
  const dictationBaseRef = useRef('')
  const [query, setQuery] = useState('')
  const [languageFilter, setLanguageFilter] = useState('')
  const [activeId, setActiveId] = useState(null)
  const [threadToken, setThreadToken] = useState(0)
  const [olderPages, setOlderPages] = useState([])
  const [nextUrl, setNextUrl] = useState(null)
  const [moreBusy, setMoreBusy] = useState(false)
  const [moreError, setMoreError] = useState(null)
  const [input, setInput] = useState('')
  const [farmContext, setFarmContext] = useState(false)
  const [busy, setBusy] = useState(false)
  const [pendingText, setPendingText] = useState(null)
  const [sendError, setSendError] = useState(null)
  const [lastAnswer, setLastAnswer] = useState(null)
  const [deleting, setDeleting] = useState(null)
  const [deleteBusy, setDeleteBusy] = useState(false)

  const debouncedSearch = useDebounced(query, 400)

  // assistant.conversations() takes no filter params, so the list/messages calls go
  // through the shared api instance (same headers/token refresh) with backend filters.
  const listRes = useApi(
    () =>
      api
        .get(
          `/assistant/conversations/?${buildQuery({
            search: debouncedSearch || undefined,
            language: languageFilter || undefined,
            page_size: PAGE_SIZE,
          })}`,
        )
        .then((r) => unwrapList(r.data)),
    [debouncedSearch, languageFilter],
  )

  const thread = useApi(
    () =>
      api
        .get(`/assistant/conversations/${activeId}/messages/?${buildQuery({ page_size: PAGE_SIZE })}`)
        .then((r) => unwrapList(r.data)),
    [activeId, threadToken],
    { skip: !activeId },
  )

  // Honest availability of the assistant's own backend: is a real LLM configured?
  const integrations = useApi(() => system.integrations(), [])
  const aiIntegration = integrations.data?.integrations?.ai_assistant

  useEffect(() => {
    setOlderPages([])
    setNextUrl(thread.data?.next ?? null)
    setMoreError(null)
  }, [thread.data])

  const conversations = listRes.data?.results ?? []
  const messages = useMemo(
    () => [...(thread.data?.results ?? []), ...olderPages.flat()],
    [thread.data, olderPages],
  )
  const stats = useMemo(() => {
    const answers = messages.filter((m) => m.role === 'assistant')
    return {
      conversations: listRes.data?.count ?? 0,
      loaded: messages.length,
      ai: answers.filter((m) => m.mode === 'ai').length,
      fallback: answers.filter((m) => m.mode === 'fallback').length,
    }
  }, [messages, listRes.data])

  const trimmed = input.trim()
  const canSend = trimmed.length >= 2 && !busy

  const openConversation = useCallback(
    (id) => {
      thread.setData(null)
      setActiveId(id)
      setSendError(null)
      setLastAnswer(null)
      setPendingText(null)
    },
    [thread],
  )

  // Dictation owns the field only while it is producing text: what the farmer already
  // typed stays as the prefix, and the browser's transcript is appended to it.
  useEffect(() => {
    if (!dictation.transcript) return
    setInput(`${dictationBaseRef.current}${dictation.transcript}`)
  }, [dictation.transcript])

  function startDictation() {
    dictationBaseRef.current = input.trim() ? `${input.trimEnd()} ` : ''
    dictation.setTranscript('')
    dictation.start()
  }

  function startNewChat() {
    thread.setData(null)
    setActiveId(null)
    setSendError(null)
    setLastAnswer(null)
    setPendingText(null)
    setInput('')
    dictation.reset()
  }

  async function loadMore() {
    if (!nextUrl) return
    setMoreBusy(true)
    setMoreError(null)
    try {
      // DRF hands back an absolute page URL; axios requests it as-is.
      const { data } = await api.get(nextUrl)
      const page = unwrapList(data)
      setOlderPages((prev) => [...prev, page.results])
      setNextUrl(page.next)
    } catch (err) {
      setMoreError(err.friendly || { message: errorMessage(err) })
    } finally {
      setMoreBusy(false)
    }
  }

  async function send() {
    const text = trimmed
    if (text.length < 2) return
    setBusy(true)
    setSendError(null)
    setPendingText(text)
    try {
      const data = await assistant.chat({ message: text, conversationId: activeId, farmContext })
      setLastAnswer({
        conversationId: data.conversation_id,
        mode: data.mode,
        model: data.model,
        knowledgeEntry: data.knowledge_entry,
        createdAt: data.created_at,
        aiConfigured: data.ai_configured,
      })
      setInput('')
      if (data.conversation_id !== activeId) {
        // The backend created the thread on this turn - load it from the API so every
        // bubble shows the stored id, mode and timestamp rather than local guesses.
        thread.setData(null)
        setActiveId(data.conversation_id)
      } else {
        setThreadToken((token) => token + 1)
      }
      listRes.reload()
      toast.success(
        data.mode === 'ai'
          ? `Answered by ${data.model || 'the configured AI provider'}.`
          : 'Answered from the offline knowledge base.',
      )
    } catch (err) {
      const friendly = err.friendly || { message: errorMessage(err), errors: {} }
      setSendError({ ...friendly, code: err.response?.data?.error?.code ?? null })
      // services.respond() stores the farmer's question before calling the provider, so
      // refresh what the backend actually kept instead of guessing at the thread state.
      if (activeId) setThreadToken((token) => token + 1)
      listRes.reload()
      toast.error(friendly.message)
    } finally {
      setBusy(false)
      setPendingText(null)
    }
  }

  function onKeyDown(event) {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault()
      if (canSend) send()
    }
  }

  async function confirmDelete() {
    setDeleteBusy(true)
    try {
      await assistant.removeConversation(deleting.id)
      toast.success('Chat deleted.')
      if (activeId === deleting.id) startNewChat()
      setDeleting(null)
      listRes.reload()
    } catch (err) {
      toast.error(errorMessage(err))
    } finally {
      setDeleteBusy(false)
    }
  }

  return (
    <div>
      <PageHeader
        title="AI Farming Assistant"
        description="Ask about soil, fertiliser, irrigation, pests or crop stages. Every reply is labelled with what actually answered it."
        breadcrumbs={[{ label: 'Advisory', to: '/dashboard' }, { label: 'AI Assistant' }]}
        actions={
          <>
            <Button icon={Plus} onClick={startNewChat}>
              New chat
            </Button>
            <LinkButton variant="secondary" to="/disease-detection">
              Detect a leaf disease
            </LinkButton>
          </>
        }
      />

      <div className="mb-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard label="Saved chats" value={stats.conversations} icon={MessagesSquare} />
        <StatCard label="Messages loaded" value={stats.loaded || '—'} icon={Bot} tone="earth" hint={activeId ? 'This chat' : 'Open a chat'} />
        <StatCard label="AI answers" value={stats.ai || '—'} icon={Sparkles} tone="forest" hint="mode: ai in this chat" />
        <StatCard label="Knowledge-base answers" value={stats.fallback || '—'} icon={KeyRound} tone="harvest" hint="mode: fallback in this chat" />
      </div>

      <Card title="Assistant availability" subtitle="Read live from the backend environment — no assumption is made here." className="mb-6">
        {integrations.loading ? (
          <Loading label="Checking the assistant backend…" rows={1} />
        ) : integrations.error ? (
          <ErrorState error={integrations.error} onRetry={integrations.reload} />
        ) : aiIntegration ? (
          <div className="flex flex-wrap items-center gap-3">
            <Badge tone={aiIntegration.configured ? 'success' : 'warning'}>
              {aiIntegration.configured ? 'Live AI provider' : 'Offline knowledge base'}
            </Badge>
            <span className="text-sm text-forest-700">{aiIntegration.label}</span>
            {aiIntegration.configured && aiIntegration.model ? (
              <span className="text-sm text-forest-500">model: {aiIntegration.model}</span>
            ) : null}
            {!aiIntegration.configured && aiIntegration.mode ? (
              <span className="text-sm text-forest-500">mode: {aiIntegration.mode}</span>
            ) : null}
            {aiIntegration.missing_variable ? (
              <span className="inline-flex items-center gap-1 rounded bg-cream-100 px-2 py-0.5 font-mono text-[11px] text-forest-700">
                <KeyRound size={11} aria-hidden="true" /> {aiIntegration.missing_variable} not set
              </span>
            ) : null}
            <LinkButton variant="ghost" to="/settings">
              Integration status
            </LinkButton>
          </div>
        ) : (
          <p className="text-sm text-forest-500">
            The backend did not report an <code>ai_assistant</code> entry, so the availability of a real
            model is unknown. Replies still show their own <code>mode</code> label.
          </p>
        )}
      </Card>

      <div className="grid gap-6 lg:grid-cols-[20rem_minmax(0,1fr)]">
        <Card
          title="Chat history"
          subtitle="Your own conversations, newest first."
          action={
            <Button variant="secondary" icon={RefreshCw} onClick={listRes.reload} aria-label="Reload chat history">
              Refresh
            </Button>
          }
        >
          <div className="mb-4 space-y-3">
            <SearchBox
              value={query}
              onChange={setQuery}
              placeholder="Search chat titles…"
              className="w-full"
            />
            <Field label="Language" htmlFor="assistant-language">
              <Select
                id="assistant-language"
                value={languageFilter}
                onChange={(event) => setLanguageFilter(event.target.value)}
                placeholder="All languages"
                options={LANGUAGES}
              />
            </Field>
          </div>

          {listRes.loading ? (
            <Loading label="Loading your chats…" />
          ) : listRes.error ? (
            <ErrorState error={listRes.error} onRetry={listRes.reload} />
          ) : conversations.length === 0 ? (
            <EmptyState
              icon={MessagesSquare}
              title="No chats yet"
              message={
                debouncedSearch || languageFilter
                  ? 'No conversation matches this filter. Clear it or start a new chat.'
                  : 'Ask the assistant anything about your crop and this thread will be saved here.'
              }
              action={
                <Button icon={Plus} onClick={startNewChat}>
                  Start a new chat
                </Button>
              }
            />
          ) : (
            <ul className="max-h-[30rem] divide-y divide-forest-100 overflow-y-auto">
              {conversations.map((conversation) => (
                <li
                  key={conversation.id}
                  className={`flex items-start gap-2 py-2 ${conversation.id === activeId ? 'bg-forest-50' : ''}`}
                >
                  <button
                    type="button"
                    onClick={() => openConversation(conversation.id)}
                    className="min-w-0 flex-1 rounded-lg px-2 py-1.5 text-left hover:bg-forest-50"
                  >
                    <span className="block truncate text-sm font-semibold text-forest-900">
                      {conversation.title || 'Untitled chat'}
                    </span>
                    <span className="mt-0.5 block text-xs text-forest-500">
                      {conversation.message_count} message{conversation.message_count === 1 ? '' : 's'} ·{' '}
                      {conversation.language} · {relativeTime(conversation.updated_at)}
                    </span>
                    {conversation.last_message?.content ? (
                      <span className="mt-0.5 block truncate text-xs text-forest-400">
                        {conversation.last_message.content}
                      </span>
                    ) : null}
                  </button>
                  <button
                    type="button"
                    onClick={() => setDeleting(conversation)}
                    aria-label={`Delete chat ${conversation.title || conversation.id}`}
                    className="rounded-lg p-2 text-red-500 hover:bg-red-50"
                  >
                    <Trash2 size={16} />
                  </button>
                </li>
              ))}
            </ul>
          )}
        </Card>

        <div className="space-y-6">
          <Card
            title={activeId ? `Chat #${activeId}` : 'New chat'}
            subtitle={
              lastAnswer
                ? `Last reply: ${MODE_META[lastAnswer.mode]?.label || `mode "${lastAnswer.mode}"`}${
                    lastAnswer.mode === 'ai'
                      ? ` · ${lastAnswer.model || 'model name not returned'}`
                      : lastAnswer.knowledgeEntry
                        ? ` · entry ${lastAnswer.knowledgeEntry}`
                        : ' · general guidance entry'
                  } · ${dateTime(lastAnswer.createdAt)} · AI key on server: ${
                    lastAnswer.aiConfigured ? 'configured' : 'not configured'
                  }`
                : 'Replies, modes and timestamps are read straight from the assistant API.'
            }
          >
            {!activeId ? (
              <EmptyState
                icon={Bot}
                title="Start a conversation"
                message="Type a question below. A new chat is created by the backend on the first reply, then it appears in your history on the left."
              />
            ) : thread.loading && messages.length === 0 ? (
              <Loading label="Loading this chat…" />
            ) : thread.error && messages.length === 0 ? (
              <ErrorState error={thread.error} onRetry={thread.reload} />
            ) : messages.length === 0 ? (
              <EmptyState
                icon={MessagesSquare}
                title="This chat has no messages"
                message="Ask the first question below and it will be stored in this thread."
              />
            ) : (
              <>
                {thread.error ? <div className="mb-3"><ErrorState error={thread.error} onRetry={thread.reload} /></div> : null}
                <ul className="space-y-3">
                  {messages.map((message) => (
                    <MessageBubble key={message.id} message={message} />
                  ))}
                  {pendingText ? (
                    <MessageBubble message={{ role: 'user', content: pendingText, created_at: null }} pending />
                  ) : null}
                </ul>
                {nextUrl ? (
                  <div className="mt-4 flex flex-wrap items-center gap-3">
                    <Button variant="secondary" icon={RefreshCw} onClick={loadMore} loading={moreBusy}>
                      Load more messages
                    </Button>
                    {moreError ? <ErrorState error={moreError} onRetry={loadMore} compact /> : null}
                  </div>
                ) : null}
              </>
            )}
          </Card>

          <Card title="Ask AgriSathi">
            <form
              className="space-y-4"
              onSubmit={(event) => {
                event.preventDefault()
                if (canSend) send()
              }}
              noValidate
            >
              {sendError ? (
                <div className="space-y-2">
                  <ErrorState error={sendError} onRetry={send} />
                  {sendError.code === 'ai_provider_unavailable' ? (
                    <p className="text-xs text-forest-500">
                      The configured AI provider failed (HTTP {sendError.status}). The backend stores your
                      question before calling the provider, so it is kept in your chat history
                      {activeId ? ' of this thread' : ' as a new thread'} — AgriSathi does not fill the reply
                      in from anything else.
                    </p>
                  ) : null}
                </div>
              ) : null}

              <Field
                label="Your question"
                htmlFor="assistant-message"
                required
                hint={`${trimmed.length}/${MESSAGE_MAX_LENGTH} characters. Enter sends, Shift+Enter adds a new line.`}
              >
                <TextArea
                  id="assistant-message"
                  rows={4}
                  maxLength={MESSAGE_MAX_LENGTH}
                  value={input}
                  onChange={(event) => setInput(event.target.value)}
                  onKeyDown={onKeyDown}
                  placeholder="e.g. My tomato leaves have dark spots near the soil — what should I do first?"
                />
              </Field>

              <Checkbox
                id="farm-context"
                checked={farmContext}
                onChange={(event) => setFarmContext(event.target.checked)}
                label="Include my farms and current crops as context"
              />

              <div className="flex flex-wrap items-center gap-3">
                <Button type="submit" icon={Send} loading={busy} disabled={!canSend}>
                  Send
                </Button>
                <Button type="button" variant="secondary" onClick={() => setInput('')} disabled={busy || input === ''}>
                  Clear
                </Button>
                {dictation.supported ? (
                  <MicButton
                    dictation={{ ...dictation, start: startDictation }}
                  />
                ) : (
                  <span className="text-xs text-forest-500">
                    Voice input needs Chrome or Edge; typing works here.
                  </span>
                )}
                {dictation.error ? (
                  <span className="text-xs text-red-600">
                    {dictation.error === 'microphone-blocked'
                      ? 'Microphone permission was declined, so nothing was heard.'
                      : `Dictation stopped (${dictation.error}).`}
                  </span>
                ) : null}
                {trimmed.length > 0 && trimmed.length < 2 ? (
                  <span className="text-xs text-forest-500">Type at least two characters.</span>
                ) : null}
              </div>
            </form>

            <p className="mt-4 text-xs text-forest-500">
              Without an AI key configured on the server, replies come from AgriSathi&rsquo;s curated offline
              knowledge base and are labelled <code>fallback</code> by the API — the app never relabels them
              as AI answers.
            </p>
          </Card>
        </div>
      </div>

      <ConfirmDialog
        open={Boolean(deleting)}
        title={`Delete "${deleting?.title || 'this chat'}"?`}
        message="The conversation and all of its stored messages are removed. This cannot be undone."
        loading={deleteBusy}
        onConfirm={confirmDelete}
        onCancel={() => setDeleting(null)}
      />
    </div>
  )
}
