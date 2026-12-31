// Text functions of the translator: does a prompt need it, what must not be touched, put it back.

// Vietnamese typed without accents. A word that is also an English word (or a common
// technical term) stays out, however frequent it is in Vietnamese.
export const VIETNAMESE_WORDS = `
anh biet bieu buoc cach cai cau chac chep chieu chinh chiu cho chon chua chuan chuc chuyen chuong coi
cua cuoi cung danh dau dieu dinh dua duoc duoi duong duyet ghep ghi gia giai giam giao giong giu giua
giup gium goc gop hanh hien hieu hinh hoac hoan huong huy kem ket khac khach khai khi kho khoa
khoan khoang khoi khong kiem kieu lai lenh lich luong luu minh muc nen neu nghe nghi nghia ngoai nguoi
nguon nguyen nhanh nhap nhat nhe nhieu nhin nho nhom nhu nhung noi nua phai phan phep phia phien phong
phu quan quet quyen quyet roi rong sach sau soan sua tach tai tep thanh thao thay theo thich thiet
thieu thoi thong thuc thuoc thuong tiep tiet tieu tinh toan toi tra trang tranh tren trinh trong truoc
truong tuan tuong tuy ung vao vay viec viet voi vong vua vui vung xac xay xem xet xin xoa xong xuat
xuong yeu
`.trim().split(/\s+/)

// One mark, as protect writes it or as a model might write it back.
const MARK = /<x\s*(\d+)\s*\/>/g

const WORD_CHAR = String.raw`[\p{L}\p{M}\p{N}_]`
const START = `(?<!${WORD_CHAR})`
const END = `(?!${WORD_CHAR})`
// What may stand in a URL and in a rooted path. \0 is the filler of spans already taken.
const URL_CHAR = String.raw`[^\s\0"“”<>\x60]`
const PATH_CHAR = String.raw`[^\s\0"“”<>|*?\x60]`
const SEGMENT = String.raw`[\p{L}\p{M}\p{N}_.\-]`
const NOT_INSIDE_PATH = String.raw`(?<![\p{L}\p{M}\p{N}_.~@<\/\\\-])`
const EXTENSIONS =
  'md|mdx|txt|json|jsonl|yaml|yml|toml|ini|cfg|conf|env|xml|html|htm|css|scss|js|jsx|mjs|cjs|ts|tsx|vue|svelte|' +
  'py|java|kt|go|rs|rb|php|c|h|cpp|hpp|cs|swift|sh|bash|ps1|bat|cmd|sql|csv|tsv|xlsx|xls|docx|doc|pdf|' +
  'png|jpg|jpeg|gif|svg|webp|ico|zip|tar|gz|jar|war|class|log|lock|properties|gradle|pom|exe|dll|' +
  'gitignore|dockerignore'

const withoutPunctuation = found => found.replace(/[.,;:!?)\]}'’…]+$/u, '')

// A relative path with one separator and plain words ("this/that") is ordinary text.
const relativePath = found => {
  const path = withoutPunctuation(found)
  const separators = path.match(/[\\/]/g)?.length ?? 0
  return separators >= 2 || (separators === 1 && /[\p{N}_.\-]|\/$/u.test(path)) ? path : ''
}

// In order of priority: a later kind never marks over a span an earlier one took.
// `keep` returns the part of a match to protect, from its start ('' for none).
const KINDS = [
  { kind: 'fenced code', pattern: /(`{3,}|~{3,})[\s\S]*?(?:\1|$)/g },
  { kind: 'inline code', pattern: /(?<!`)(`+)(?!`)[^\n]*?(?<!`)\1(?!`)/g },
  { kind: 'URL', pattern: new RegExp(String.raw`(?:\b[a-z][a-z0-9+.\-]*:\/\/|\bwww\.)${URL_CHAR}+`, 'giu'), keep: withoutPunctuation },
  { kind: 'wikilink', pattern: /!?\[\[[^\]\n]+\]\]/g },
  { kind: 'link target', pattern: /(?<=\]\()(?:[^()\n]|\([^()\n]*\))+(?=\))/g },
  { kind: 'quoted text', pattern: /"[^"\n]*"|“[^”\n]*”/g },
  {
    kind: 'rooted path',
    pattern: new RegExp(
      NOT_INSIDE_PATH +
        String.raw`(?:[A-Za-z]:[\\\/]${PATH_CHAR}*|\\\\${PATH_CHAR}+|(?:~|\.\.?)[\\\/]${PATH_CHAR}*|\/[^\s\0\/<>"]+\/${PATH_CHAR}*)`,
      'gu',
    ),
    keep: withoutPunctuation,
  },
  {
    kind: 'relative path',
    pattern: new RegExp(String.raw`${NOT_INSIDE_PATH}${SEGMENT}+(?:[\\\/]${SEGMENT}+)*[\\\/]${SEGMENT}*`, 'gu'),
    keep: relativePath,
  },
  { kind: '/command', pattern: /(?<![\p{L}\p{M}\p{N}_.<\/\\])\/[A-Za-z][\w\-]*(?::[\w\-]+)*(?![\p{L}\p{M}\p{N}_])/gu },
  { kind: '--flag', pattern: /(?<![\p{L}\p{M}\p{N}_\-])--[A-Za-z0-9][\w\-]*(?:=[^\s\0"“”]+)?/gu, keep: withoutPunctuation },
  { kind: '@name', pattern: /(?<![\p{L}\p{M}\p{N}_.])@[\p{L}\p{M}\p{N}_](?:[\p{L}\p{M}\p{N}_.\/\-]*[\p{L}\p{M}\p{N}_])?/gu },
  {
    kind: 'file name',
    pattern: new RegExp(
      String.raw`(?<![\p{L}\p{M}\p{N}_.\-])(?:[\p{L}\p{M}\p{N}_]${SEGMENT}*)?\.(?:${EXTENSIONS})${END}`,
      'giu',
    ),
  },
  {
    kind: 'id',
    pattern: new RegExp(
      String.raw`${START}(?:\d{4}-\d{2}-\d{2}-\d{4}_\d+(?:-${WORD_CHAR}+)*|L-[0-9a-f]{4,}|[A-Z][A-Z0-9]*-\d+|[A-Z]{1,2}\d+)${END}`,
      'gu',
    ),
  },
  { kind: 'token with a digit', pattern: new RegExp(String.raw`${START}(?=[A-Za-z_]*\d)\w{4,}${END}`, 'gu') },
  { kind: 'hex token', pattern: new RegExp(String.raw`${START}[0-9a-f]{6,}${END}`, 'gu') },
  { kind: 'capitals', pattern: new RegExp(String.raw`${START}(?=[0-9_]*[A-Z][0-9_]*[A-Z])[A-Z0-9_]+${END}`, 'gu') },
]

export function needsTranslation(masked, extraWords) {
  const text = masked.replace(MARK, ' ').normalize('NFC')
  if (/(?![A-Za-z])\p{L}/u.test(text)) return true
  const listed = new Set([...VIETNAMESE_WORDS, ...extraWords.map(word => word.trim().toLowerCase())])
  const words = (text.toLowerCase().match(/[\p{L}\p{N}_]+/gu) ?? []).filter(word => /\p{L}/u.test(word))
  const found = words.filter(word => listed.has(word))
  return new Set(found).size >= 2 && found.length >= words.length * 0.25
}

export function protect(text) {
  if (text.search(MARK) >= 0) return null
  const spans = []
  let free = text // the text with the taken spans blanked, same length
  for (const { pattern, keep } of KINDS) {
    const taken = []
    for (const match of free.matchAll(pattern)) {
      if (match[0].includes('\0')) continue
      const part = keep ? keep(match[0]) : match[0]
      if (part) taken.push([match.index, match.index + part.length])
    }
    // one copy of the text for each kind, not for each span
    let blanked = ''
    let at = 0
    for (const [start, end] of taken) {
      blanked += free.slice(at, start) + '\0'.repeat(end - start)
      at = end
    }
    free = blanked + free.slice(at)
    spans.push(...taken)
  }
  spans.sort((a, b) => a[0] - b[0])
  let masked = ''
  let done = 0
  const marks = spans.map(([start, end], index) => {
    masked += `${text.slice(done, start)}<x${index + 1}/>`
    done = end
    return text.slice(start, end)
  })
  return { masked: masked + text.slice(done), marks }
}

export function restore(translated, marks) {
  const numbers = Array.from(translated.matchAll(MARK), match => Number(match[1]))
  const complete =
    numbers.length === marks.length &&
    new Set(numbers).size === marks.length &&
    numbers.every(number => number >= 1 && number <= marks.length)
  return complete ? translated.replace(MARK, (_, number) => marks[number - 1]) : null
}
