// Decides when the person should hear of the session: a prompt that took long is finished, work stopped on an
// error, or something has waited for them.
// It knows nothing of the engine: the events come in as calls, the time as `after`, the result goes to
// `onDue(event, isOpen)`; for a wait, `isOpen()` tells whether it is still open.

const WAITS = {
  'permission prompt': 'permission',
  'sandbox request': 'permission',
  'worker request': 'permission',
  'input needed': 'question',
  'goal proposal': 'question',
  // 'dialog open' is a dialog the person opened: nothing waits for them.
}

const ENDS = { answer: 'done', refusal: 'done', error: 'error' }

// This call stays under way while the tools of its subagent run and ask.
const RUNS_A_SUBAGENT = 'Agent'

const EARLIER_PROMPTS = 2
const LAST_CALLS = 5

const describe = ({ tool, description, file }) => description || (file ? `${tool} ${file}` : tool)

export function createWatch({ waitMs, backgroundLimitMs, minWorkMs, after, onDue }) {
  let prompt = ''
  let earlier = [] // the prompts before it, which tell what a "go on" is about
  let first = '' // the prompt that started the work under way; later ones may be short remarks on it
  let activity = [] // the last tool calls of this prompt
  let isTurnRunning = false
  let isWorking = false // from the first turn until nothing runs any more, subagents included
  let workTimer = null // set as long as the work of a prompt is measured
  let isLong = false
  let state = { status: 'idle' }
  let ended = null // the end of the last turn, until it is reported or a new turn starts
  let timer = null
  const calls = new Set()

  const promptsBefore = () =>
    !first || first === prompt || earlier.includes(first) ? earlier : [first, ...earlier]

  const report = (kind, more, isOpen = () => true) =>
    onDue({ kind, prompt, earlier: promptsBefore(), activity, tool: null, stillRunning: false, ...more }, isOpen)

  const reportEnd = stillRunning => {
    const { kind } = ended
    ended = null
    if (kind === 'error' || isLong) report(kind, { stillRunning })
  }

  const startWork = () => {
    workTimer?.cancel()
    activity = []
    isLong = minWorkMs === 0
    workTimer = after(minWorkMs, () => {
      isLong = true
    })
  }

  // With two calls under way the one that asks is not known, so none is named.
  const waitingTool = () => {
    const open = [...calls].filter(call => call.tool !== RUNS_A_SUBAGENT)
    return open.length === 1 ? open[0] : null
  }

  const stopTimer = () => {
    timer?.cancel()
    timer = null
  }

  const startTimer = (ms, fn) => {
    timer = after(ms, () => {
      timer = null
      fn()
    })
  }

  const settle = () => {
    stopTimer()
    if (state.status === 'idle' && !isTurnRunning) isWorking = false
    if (state.status === 'waiting') {
      const kind = WAITS[state.waitingFor]
      const opened = state
      if (kind) startTimer(waitMs, () => report(kind, { tool: waitingTool() }, () => state === opened))
    } else if (ended && state.status === 'idle') {
      reportEnd(false)
    } else if (ended?.kind === 'done') {
      // The turn is over and the session still busy: a subagent runs in the background.
      startTimer(backgroundLimitMs, () => reportEnd(true))
    }
  }

  return {
    promptSubmitted(text) {
      if (prompt) earlier = [...earlier, prompt].slice(-EARLIER_PROMPTS)
      prompt = text
      // Typed while Claude or a subagent works, it belongs to the work under way.
      if (isWorking) return
      first = text
      startWork()
    },
    turnStarted() {
      if (!workTimer) startWork()
      isTurnRunning = true
      isWorking = true
      ended = null
      stopTimer()
    },
    // Returns what to call when the tool has ended.
    toolCalled(call) {
      calls.add(call)
      activity = [...activity, describe(call)].slice(-LAST_CALLS)
      return () => calls.delete(call)
    },
    turnEnded({ reason }) {
      isTurnRunning = false
      const kind = ENDS[reason]
      ended = kind ? { kind } : null
      settle()
    },
    stateChanged({ status, waitingFor }) {
      // `waiting` twice is a second wait: the engine folds "answered, then the next one opens" into it.
      if (status === state.status && status !== 'waiting') return
      state = { status, waitingFor }
      settle()
    },
    // Forgets the conversation. After /clear the session goes on, and so does the watch.
    dispose() {
      stopTimer()
      workTimer?.cancel()
      workTimer = null
      isLong = false
      isTurnRunning = false
      isWorking = false
      calls.clear()
      prompt = ''
      first = ''
      earlier = []
      activity = []
      ended = null
      state = { status: 'idle' }
    },
  }
}
