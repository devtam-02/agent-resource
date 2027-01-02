// Tells the watch what the session does. Every hook passes its event on unchanged.
import { createWatch } from './watch.js'

const WAIT_MS = 60_000
const BACKGROUND_LIMIT_MS = 1_800_000

const pass = ($, e, next) => next(e)

// The end of background work wakes Claude with a prompt of its own; it belongs to the prompt before.
const isNewPrompt = e => !e.isMeta && e.origin?.kind !== 'task-notification'

export function register(on) {
  let watch = null // stays null in a headless session, where nobody is at the prompt

  on('session.start', ($, e, next) => {
    watch?.dispose()
    watch = e.isInteractive
      ? createWatch({
          waitMs: WAIT_MS,
          backgroundLimitMs: BACKGROUND_LIMIT_MS,
          after: (ms, fn) => $.clock.after(ms, fn),
          onDue: event => $.ui.log(`session-watch: ${event.kind}`),
        })
      : null
    return next(e)
  }).catch(pass)

  on('session.end', ($, e, next) => {
    watch?.dispose()
    return next(e)
  }).catch(pass)

  on('session.state', ($, e, next) => {
    watch?.stateChanged(e)
    return next(e)
  }).catch(pass)

  on('prompt.submit', ($, e, next) => {
    if (isNewPrompt(e)) watch?.promptSubmitted(e.text)
    return next(e)
  }).catch(pass)

  on('turn.start', ($, e, next) => {
    if (e.agentId === undefined) watch?.turnStarted()
    return next(e)
  }).catch(pass)

  on('turn.complete', ($, e, next) => {
    if (e.agentId === undefined) watch?.turnEnded({ reason: e.reason, answer: e.answer })
    return next(e)
  }).catch(pass)

  on('tool.call', async ($, e, next) => {
    const ended = watch?.toolCalled({ tool: e.tool, description: e.description, question: e.questions?.[0]?.question })
    try {
      return await next(e)
    } finally {
      ended?.()
    }
  }).catch(pass)
}
