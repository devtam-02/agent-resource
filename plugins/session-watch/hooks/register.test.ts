import { expect, mock, test } from 'claude-code/testing'

// The engine beneath the plugin; what the plugin asked of it is kept.
const beneath = (on: any) => {
  const asked: string[] = []
  const logged: string[] = []
  for (const event of ['process.run', 'model.complete']) {
    on(event, () => {
      asked.push(event)
      return { deny: 'not in a test' }
    })
  }
  on('ui.log', (_: unknown, e: any) => {
    logged.push(e.text)
    return { value: undefined }
  })
  on('session.start', (_: unknown, e: any) => ({ cwd: e.cwd }))
  on('session.end', (_: unknown, e: any) => ({ sessionId: e.sessionId }))
  on('session.state', (_: unknown, e: any) => ({ status: e.status }))
  on('prompt.submit', (_: unknown, e: any) => ({ text: e.text }))
  on('turn.start', (_: unknown, e: any) => ({ turnId: e.turnId }))
  on('turn.complete', (_: unknown, e: any) => ({ text: e.answer }))
  return { asked, logged, clock: mock.clock(on) }
}

const start = ($: any, isInteractive: boolean) =>
  $.session.start({ cwd: '/work/demo', surface: isInteractive ? 'terminal' : null, isInteractive })

const finish = async ($: any, agentId?: string) => {
  const loop = agentId ? { agentId } : {}
  await $.turn.start({ text: 'write the plan', turnId: 't1', ...loop })
  await $.turn.complete({ answer: 'Done.', durationMs: 1, isAborted: false, turnId: 't1', reason: 'answer', ...loop })
}

test('a finished prompt is noticed', async ($: any, on: any) => {
  const { logged } = beneath(on)
  await start($, true)
  await $.session.state({ status: 'busy' })
  await finish($)
  await $.session.state({ status: 'idle' })
  expect(logged).toEqual(['session-watch: done'])
})

test('a headless session: no process, no model call, nothing noticed', async ($: any, on: any) => {
  const { asked, logged, clock } = beneath(on)
  await start($, false)
  await $.session.state({ status: 'busy' })
  await finish($)
  await $.session.state({ status: 'idle' })
  await $.session.state({ status: 'waiting', waitingFor: 'permission prompt' })
  await clock.advance(3_600_000)
  expect(asked).toEqual([])
  expect(logged).toEqual([])
})

test('the turn of a subagent is not the end of the prompt', async ($: any, on: any) => {
  const { logged } = beneath(on)
  await start($, true)
  await $.session.state({ status: 'busy' })
  await finish($, 'a1')
  await $.session.state({ status: 'idle' })
  expect(logged).toEqual([])
})

test('a permission left open is noticed after a minute', async ($: any, on: any) => {
  const { logged, clock } = beneath(on)
  await start($, true)
  await $.session.state({ status: 'waiting', waitingFor: 'permission prompt' })
  await clock.advance(59_999)
  expect(logged).toEqual([])
  await clock.advance(1)
  expect(logged).toEqual(['session-watch: permission'])
})

test('after /clear the next prompt is noticed, the open wait is not', async ($: any, on: any) => {
  const { logged, clock } = beneath(on)
  await start($, true)
  await $.session.state({ status: 'waiting', waitingFor: 'permission prompt' })
  await $.session.end({ reason: 'clear', sessionId: 's1', resume: {} })
  await clock.advance(60_000)
  expect(logged).toEqual([])
  await $.session.state({ status: 'busy' })
  await finish($)
  await $.session.state({ status: 'idle' })
  expect(logged).toEqual(['session-watch: done'])
})
