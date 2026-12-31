import { describe, expect, test } from 'claude-code/testing'
import { needsTranslation, protect, restore, VIETNAMESE_WORDS } from './text.js'

const SENTENCE = 'xác nhận A1B2C3 cho `dev-cli --kb publish` ở F:\\vault\\a.md'
const SENTENCE_MARKS = ['A1B2C3', '`dev-cli --kb publish`', 'F:\\vault\\a.md']

const marksOf = (text: string) => protect(text)?.marks

describe('needsTranslation', () => {
  test('English is left alone', () => {
    expect(needsTranslation('run the tests and commit', [])).toBe(false)
  })

  test('Vietnamese with accents', () => {
    expect(needsTranslation('sửa plan rồi, đánh giá lại report', [])).toBe(true)
  })

  test('Vietnamese without accents', () => {
    expect(needsTranslation('sua plan roi, danh gia lai report', [])).toBe(true)
  })

  test('one listed word among English words is not enough', () => {
    expect(needsTranslation('cho them logs to the report', [])).toBe(false)
  })

  test('symbols, emoji and typographic punctuation are not letters', () => {
    expect(needsTranslation('done - ship it ✅ 🚀', [])).toBe(false)
    expect(needsTranslation('a → b — ‘fine’ … 100% ≥ 2', [])).toBe(false)
  })

  test('extra words extend the list, without case', () => {
    expect(needsTranslation('tolong perbaiki ini', ['tolong', 'perbaiki'])).toBe(true)
    expect(needsTranslation('TOLONG Perbaiki ini', ['Tolong', 'perbaiki'])).toBe(true)
    expect(needsTranslation('Sua Lai report', [])).toBe(true)
  })

  test('the same word twice is one different word', () => {
    expect(needsTranslation('sua sua it', [])).toBe(false)
  })

  test('below 25% of the words is not enough', () => {
    expect(needsTranslation('sua lai one two three four five six seven', [])).toBe(false)
    expect(needsTranslation('sua lai one two three four five six', [])).toBe(true)
  })

  test('marks are not words', () => {
    expect(needsTranslation('sua lai one two three four five six <x1/> <x2/> <x3 />', [])).toBe(true)
    expect(needsTranslation('<x1/> <x2/>', ['x1', 'x2'])).toBe(false)
  })

  test('accents typed as combining characters count', () => {
    expect(needsTranslation('sửa report'.normalize('NFD'), [])).toBe(true)
  })

  test('the shipped list is lower-case ASCII, unique, and holds none of a fixed set of English words', () => {
    const english = 'them to do an ban can con hay me no on so tin tan man long bay chin nam the that than then in is it a i'
    for (const word of english.split(' ')) expect(VIETNAMESE_WORDS.includes(word)).toBe(false)
    expect(VIETNAMESE_WORDS.filter((word: string) => !/^[a-z]+$/.test(word))).toEqual([])
    expect(new Set(VIETNAMESE_WORDS).size).toBe(VIETNAMESE_WORDS.length)
  })
})

describe('protect', () => {
  test('a code, inline code and a path, numbered by position', () => {
    expect(protect(SENTENCE)).toEqual({ masked: 'xác nhận <x1/> cho <x2/> ở <x3/>', marks: SENTENCE_MARKS })
  })

  test('a token with a digit and a hex word', () => {
    expect(marksOf('mã 4f9a2c và facade')).toEqual(['4f9a2c', 'facade'])
  })

  test('quoted text is kept, and no longer counts', () => {
    expect(marksOf('đổi tiêu đề "Tóm tắt" thành Summary')).toEqual(['"Tóm tắt"'])
    expect(needsTranslation(protect('rename "Tóm tắt" now')!.masked, [])).toBe(false)
    expect(marksOf('đổi “Tóm tắt” đi')).toEqual(['“Tóm tắt”'])
  })

  test('text that already looks like a mark is refused', () => {
    expect(protect('giữ nguyên <x1/> nhé')).toBeNull()
    expect(protect('giữ nguyên <x12 /> nhé')).toBeNull()
  })

  test('fenced code', () => {
    const fence = '```\nsửa "a" 4f9a2c\n```'
    expect(protect(`xem\n${fence}\nnhé`)).toEqual({ masked: 'xem\n<x1/>\nnhé', marks: [fence] })
    expect(marksOf('lỗi:\n~~~js\nx\n~~~')).toEqual(['~~~js\nx\n~~~'])
    expect(marksOf('lỗi:\n```\nchưa đóng')).toEqual(['```\nchưa đóng'])
  })

  test('a fence of four closes at four, not at a fence of three inside it', () => {
    const backticks = '````md\n```js\nsửa lỗi\n```\nvẫn là mã\n````'
    expect(protect(`xem\n${backticks}\nnhé`)).toEqual({ masked: 'xem\n<x1/>\nnhé', marks: [backticks] })
    const tildes = '~~~~\n~~~\nsửa lỗi\n~~~\n~~~~'
    expect(marksOf(`xem\n${tildes}\nnhé`)).toEqual([tildes])
  })

  test('a large text with many spans is masked in linear time', () => {
    const line = 'INFO /var/log/app/a.log "lỗi" https://example.com/x id ABC-123\n'
    const text = line.repeat(16000)
    const start = Date.now()
    expect(protect(text)!.marks).toHaveLength(80000)
    expect(Date.now() - start < 3000).toBe(true)
  })

  test('inline code, also with double backticks', () => {
    expect(marksOf('chạy ``a ` b`` đi')).toEqual(['``a ` b``'])
  })

  test('URLs without the punctuation after them', () => {
    expect(marksOf('xem https://example.com/a?b=1, rồi (http://example.org/c).')).toEqual([
      'https://example.com/a?b=1',
      'http://example.org/c',
    ])
  })

  test('wikilinks and Markdown link targets', () => {
    expect(marksOf('xem [[Ghi chú#Mục 2|đây]] và [trang này](thư mục/a b.md)')).toEqual([
      '[[Ghi chú#Mục 2|đây]]',
      'thư mục/a b.md',
    ])
  })

  test('paths', () => {
    const paths = [
      'C:/a/b',
      '/usr/local/bin',
      './run',
      '../lib/x',
      '~/.tool/.env',
      'plugins/language/hooks',
      'src/app.js',
      'docs/',
      '\\\\box\\share',
    ]
    for (const path of paths) expect(marksOf(`mở ${path}.`)).toEqual([path])
  })

  test('commands, flags, names, file names', () => {
    expect(marksOf('gọi /review rồi /dev-tools:logs')).toEqual(['/review', '/dev-tools:logs'])
    expect(marksOf('thêm --dry-run và --vault=work nhé')).toEqual(['--dry-run', '--vault=work'])
    expect(marksOf('hỏi @someone về @types/node và @scope/core-js')).toEqual([
      '@someone',
      '@types/node',
      '@scope/core-js',
    ])
    expect(marksOf('sửa text.test.ts, báo-cáo.md và .env.')).toEqual(['text.test.ts', 'báo-cáo.md', '.env'])
  })

  test('a name or a file mention with accents is kept whole', () => {
    expect(marksOf('hỏi @Trưởng và @Nguồn về @ghi-chú.md')).toEqual(['@Trưởng', '@Nguồn', '@ghi-chú.md'])
    const decomposed = '@Trưởng'.normalize('NFD')
    expect(marksOf(`hỏi ${decomposed} nhé`)).toEqual([decomposed])
  })

  test('a slash before an accented word is not a command', () => {
    const text = 'chọn có /không cũng được'
    expect(protect(text)).toEqual({ masked: text, marks: [] })
    const decomposed = text.normalize('NFD')
    expect(protect(decomposed)).toEqual({ masked: decomposed, marks: [] })
  })

  test('commands and names in plain letters are marked as before', () => {
    for (const mark of ['/dev-workflow:run', '/help', '/compact', '@some-user-02', '@src/app/main.ts']) {
      expect(marksOf(`gọi ${mark}.`)).toEqual([mark])
    }
  })

  test('ids', () => {
    for (const id of ['T3', 'A7', 'L-3b0913', 'ABC-123', '2026-01-02-0304_0-doi-ten']) {
      expect(marksOf(`việc ${id} xong`)).toEqual([id])
    }
  })

  test('tokens with digits, hex words, capitals', () => {
    expect(marksOf('cổng 8080, nhánh abc_12, mã deadbeef, biến MAX_SIZE và API')).toEqual([
      '8080',
      'abc_12',
      'deadbeef',
      'MAX_SIZE',
      'API',
    ])
  })

  test('ordinary words stay', () => {
    const text = 'Sửa lỗi và/hoặc thêm test, co/khong cung duoc. Vd e.g. xong.Sau đó ĐỪNG XOÁ, a 12 bad cafe I'
    expect(protect(text)).toEqual({ masked: text, marks: [] })
    const decomposed = 'ĐỪNG SỬA'.normalize('NFD')
    expect(protect(decomposed)).toEqual({ masked: decomposed, marks: [] })
  })

  test('the earlier kind wins an overlap', () => {
    expect(marksOf('chạy `curl https://example.com "x"` đi')).toEqual(['`curl https://example.com "x"`'])
    expect(marksOf('mở https://example.com/a/b.md nhé')).toEqual(['https://example.com/a/b.md'])
    // a quote around inline code is not marked over it; the code still is
    expect(marksOf('ghi "xoá `a.md` đi" nhé')).toEqual(['`a.md`'])
  })

  test('a quote sign inside code does not pair with one outside', () => {
    expect(marksOf('gõ `echo "` rồi đổi "Tóm tắt" đi')).toEqual(['`echo "`', '"Tóm tắt"'])
  })
})

describe('restore', () => {
  test('puts the originals back', () => {
    expect(restore('confirm <x1/> for <x2/> at <x3/>', SENTENCE_MARKS)).toBe(
      'confirm A1B2C3 for `dev-cli --kb publish` at F:\\vault\\a.md',
    )
  })

  test('a doubled, missing or unknown mark gives null', () => {
    expect(restore('confirm <x1/> for <x1/> at <x3/>', SENTENCE_MARKS)).toBeNull()
    expect(restore('confirm for <x2/> at <x3/>', SENTENCE_MARKS)).toBeNull()
    expect(restore('<x1/> <x2/> <x3/> <x4/>', SENTENCE_MARKS)).toBeNull()
    expect(restore('<x0/>', [])).toBeNull()
  })

  test('accepts another order and a mark written with a space', () => {
    expect(restore('at <x3 />, confirm <x1 /> for <x2/>', SENTENCE_MARKS)).toBe(
      'at F:\\vault\\a.md, confirm A1B2C3 for `dev-cli --kb publish`',
    )
  })

  test('keeps dollar signs and mark-like text inside an original', () => {
    expect(restore('run <x1/>', ['`echo $& $1 <x2/>`'])).toBe('run `echo $& $1 <x2/>`')
  })

  test('no marks: the translation as it is', () => {
    expect(restore('hello', [])).toBe('hello')
  })
})
