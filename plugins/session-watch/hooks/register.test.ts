import { expect, mock, test } from 'claude-code/testing'

const PERMISSION = { status: 'waiting', waitingFor: 'permission prompt' }
const BUSY = { status: 'busy' }
const IDLE = { status: 'idle' }
const SWITCH = ['dev-cli', '--send-telegram', '--notifications', 'status', '--json']
const SEND = ['dev-cli', '--send-telegram', '--message', '-', '-f', '--claude-topic']

const ran = (more = {}) => ({
  value: { exitCode: 0, stdout: '', stderr: '', isStdoutTruncated: false, isStderrTruncated: false, ...more },
})

// The engine beneath the plugin; what the plugin asked of it is kept.
const beneath = (on: any, { messages = true, send = () => ran(), model }: any = {}) => {
  const clock = mock.clock(on)
  const runs: any[] = []
  const requests: any[] = []
  const toasts: string[] = []
  on('process.run', (_: unknown, e: any) => {
    runs.push(e)
    return e.argv.includes('status') ? ran({ stdout: JSON.stringify({ messages }) }) : send()
  })
  on('model.complete', async (_: unknown, e: any) => {
    requests.push(e)
    await model?.()
    return { value: { isAnswered: true, text: 'Đã viết xong.', usage: { input_tokens: 1, output_tokens: 1 } } }
  })
  on('ui.toast', (_: unknown, e: any) => {
    toasts.push(e.text)
    return { value: undefined }
  })
  on('session.redact', (_: unknown, e: any) => ({ value: e.text }))
  on('ui.log', () => ({ value: undefined }))
  on('session.start', (_: unknown, e: any) => ({ cwd: e.cwd }))
  on('session.end', (_: unknown, e: any) => ({ sessionId: e.sessionId }))
  on('session.state', (_: unknown, e: any) => ({ status: e.status }))
  on('turn.start', (_: unknown, e: any) => ({ turnId: e.turnId }))
  on('turn.complete', (_: unknown, e: any) => ({ text: e.answer }))
  const sent = () => runs.filter(r => !r.argv.includes('status')).map(r => r.init.stdin)
  return { clock, runs, requests, toasts, sent }
}

const start = ($: any, isInteractive = true, cwd = '/work/demo') =>
  $.session.start({ cwd, surface: isInteractive ? 'terminal' : null, isInteractive })

const turn = async ($: any, agentId?: string) => {
  const loop = agentId ? { agentId } : {}
  await $.turn.start({ text: 'write the plan', turnId: 't1', ...loop })
  await $.turn.complete({ answer: 'Done.', durationMs: 1, isAborted: false, turnId: 't1', reason: 'answer', ...loop })
}

// One prompt from its start to the idle session; gives what the last hook returned.
const finish = async ($: any, clock: any) => {
  await $.session.state(BUSY)
  await turn($)
  const result = await $.session.state(IDLE)
  await clock.settle()
  return result
}

test('a finished prompt: the switch is read, then the message is sent', async ($: any, on: any) => {
  const { clock, runs } = beneath(on)
  await start($)
  await finish($, clock)
  expect(runs.map(r => r.argv)).toEqual([SWITCH, SEND])
  expect(runs[1].init).toMatchObject({ stdin: 'demo: Đã viết xong. Status: done', env: { PYTHONUTF8: '1' } })
})

test('a Windows folder: its last part is the name', async ($: any, on: any) => {
  const { clock, sent } = beneath(on)
  await start($, true, 'C:\\work\\demo\\')
  await finish($, clock)
  expect(sent()).toEqual(['demo: Đã viết xong. Status: done'])
})

test('switched off: no model call, no message', async ($: any, on: any) => {
  const { clock, runs, requests } = beneath(on, { messages: false })
  await start($)
  await finish($, clock)
  expect(runs.map(r => r.argv)).toEqual([SWITCH])
  expect(requests).toEqual([])
})

test('a headless session: no process and no model call', async ($: any, on: any) => {
  const { clock, runs, requests } = beneath(on)
  await start($, false)
  await finish($, clock)
  await $.session.state(PERMISSION)
  await clock.advance(3_600_000)
  expect(runs).toEqual([])
  expect(requests).toEqual([])
})

test('the turn of a subagent is not the end of the prompt', async ($: any, on: any) => {
  const { clock, runs } = beneath(on)
  await start($)
  await $.session.state(BUSY)
  await turn($, 'a1')
  await $.session.state(IDLE)
  await clock.settle()
  expect(runs).toEqual([])
})

test('a permission left open is reported after a minute', async ($: any, on: any) => {
  const { clock, sent } = beneath(on)
  await start($)
  await $.session.state(PERMISSION)
  await clock.advance(59_999)
  expect(sent()).toEqual([])
  await clock.advance(1)
  expect(sent()).toEqual(['demo. Status: waiting for a permission'])
})

test('a permission answered while the sentence is written: nothing is sent', async ($: any, on: any) => {
  const { clock, requests, sent } = beneath(on, { model: () => clock.sleep(5000) })
  on('tool.call', async () => {
    await clock.sleep(600_000)
    return { deny: 'not in a test' }
  })
  await start($)
  $.tool.call({ tool: 'Bash', command: 'pytest', description: 'Run the tests', tool_use_id: 'u1' }).catch(() => {})
  await $.session.state(PERMISSION)
  await clock.advance(60_000)
  expect(requests.length).toBe(1)
  await $.session.state(BUSY)
  await clock.advance(5000)
  expect(sent()).toEqual([])
})

const failures: Record<string, () => unknown> = {
  'dev-cli missing': () => ({ deny: 'not found' }),
  'exit code 3': () => ran({ exitCode: 3 }),
}
for (const [name, send] of Object.entries(failures)) {
  test(`${name}: one toast for two failed messages, the hooks are not touched`, async ($: any, on: any) => {
    const { clock, toasts } = beneath(on, { send })
    await start($)
    expect(await finish($, clock)).toEqual(IDLE)
    expect(await finish($, clock)).toEqual(IDLE)
    expect(toasts.length).toBe(1)
    expect(toasts[0]).toContain('dev-cli')
  })
}

test('dev-cli never answers: the hook still returns', async ($: any, on: any) => {
  const { clock, sent } = beneath(on, { send: () => new Promise(() => {}) })
  await start($)
  expect(await finish($, clock)).toEqual(IDLE)
  expect(sent().length).toBe(1)
})

test('after /clear the next prompt is reported, the open wait is not', async ($: any, on: any) => {
  const { clock, sent } = beneath(on)
  await start($)
  await $.session.state(PERMISSION)
  await $.session.end({ reason: 'clear', sessionId: 's1', resume: {} })
  await clock.advance(60_000)
  expect(sent()).toEqual([])
  await finish($, clock)
  expect(sent().length).toBe(1)
})

const OPTIONS = { wait_seconds: 5, background_limit_minutes: 1, language: 'Vietnamese', model: 'sonnet' }
test('the options are used', { options: OPTIONS }, async ($: any, on: any) => {
  const { clock, requests, sent } = beneath(on)
  await start($)
  await $.session.state(PERMISSION)
  await clock.advance(5000)
  expect(sent().length).toBe(1)
  await $.session.state(BUSY)
  await turn($)
  await clock.advance(60_000)
  expect(sent()[1]).toContain('a subagent is still running')
  expect(requests[0].model).toBe('sonnet')
  expect(requests[0].system).toContain('Vietnamese')
})

test('a number below 1 falls back to its default', { options: { wait_seconds: 0 } }, async ($: any, on: any) => {
  const { clock, sent } = beneath(on)
  await start($)
  await $.session.state(PERMISSION)
  await clock.advance(59_999)
  expect(sent()).toEqual([])
  await clock.advance(1)
  expect(sent().length).toBe(1)
})
