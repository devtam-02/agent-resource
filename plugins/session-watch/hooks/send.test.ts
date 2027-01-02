import { describe, expect, test } from 'claude-code/testing'
import { isSwitchedOn, send } from './send.js'

// An engine that keeps the process calls and answers each with `result`, or rejects with it.
const engine = (result: any) => {
  const calls: any[] = []
  const run = async (argv: string[], init: any) => {
    calls.push({ argv, init })
    if (result instanceof Error) throw result
    return { exitCode: 0, stdout: '', stderr: '', ...result }
  }
  return { $: { process: { run } }, calls }
}

const message = async (work: Promise<unknown>) => {
  try {
    await work
  } catch (error: any) {
    return error.message
  }
  return 'no error'
}

describe('the switch', () => {
  const answers: [string, boolean][] = [
    ['{"messages": true}\n', true],
    ['{"messages": false}\n', false],
    ['{"messages": "yes"}', false],
    ['null', false],
  ]
  for (const [stdout, expected] of answers) {
    test(`${stdout.trim()} is ${expected}`, async () => {
      const { $, calls } = engine({ stdout })
      expect(await isSwitchedOn($)).toBe(expected)
      expect(calls).toEqual([{
        argv: ['dev-cli', '--send-telegram', '--notifications', 'status', '--json'],
        init: { env: { PYTHONUTF8: '1' }, timeoutMs: 30000 },
      }])
    })
  }

  test('an answer that is not JSON is an error without the answer in it', async () => {
    const { $ } = engine({ stdout: 'private words' })
    expect(await message(isSwitchedOn($))).toBe('dev-cli gave an answer that could not be read')
  })
})

describe('sending', () => {
  test('the text goes to standard input, unchanged', async () => {
    const { $, calls } = engine({})
    await send($, 'demo: Đã viết xong kế hoạch. Status: done')
    expect(calls).toEqual([{
      argv: ['dev-cli', '--send-telegram', '--message', '-', '-f', '--claude-topic'],
      init: { stdin: 'demo: Đã viết xong kế hoạch. Status: done', env: { PYTHONUTF8: '1' }, timeoutMs: 30000 },
    }])
  })

  test('a failure tells the exit code and nothing dev-cli printed', async () => {
    const { $ } = engine({ exitCode: 3, stdout: 'private words', stderr: 'private words' })
    expect(await message(send($, 'x'))).toBe('dev-cli ended with exit code 3')
  })

  test('dev-cli missing, or too slow: a fixed text', async () => {
    const { $ } = engine(new Error('spawn dev-cli private words'))
    expect(await message(send($, 'x'))).toBe('dev-cli is missing or did not answer in time')
  })
})
