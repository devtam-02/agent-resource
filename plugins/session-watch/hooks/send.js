// The two calls of dev-cli. It holds the token, the group and the topic; none of them comes here.
// What dev-cli prints is never passed on: an error has a fixed text and the exit code.

const INIT = { env: { PYTHONUTF8: '1' }, timeoutMs: 30000 }

async function run($, args, init = {}) {
  let result
  try {
    result = await $.process.run(['dev-cli', '--send-telegram', ...args], { ...INIT, ...init })
  } catch {
    throw new Error('dev-cli is missing or did not answer in time')
  }
  if (result.exitCode !== 0) throw new Error(`dev-cli ended with exit code ${result.exitCode}`)
  return result.stdout
}

export async function isSwitchedOn($) {
  const answer = await run($, ['--notifications', 'status', '--json'])
  try {
    return JSON.parse(answer)?.messages === true
  } catch {
    throw new Error('dev-cli gave an answer that could not be read')
  }
}

export async function send($, text) {
  await run($, ['--message', '-', '-f', '--claude-topic'], { stdin: text })
}
