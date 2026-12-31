// The glossary of the translator: how everyday workflow words read in English.

export const GENERAL_PAIRS = [
  ['báo cáo', 'report'],
  ['kế hoạch', 'plan'],
  ['việc', 'task'],
  ['đầu việc', 'work item'],
  ['chặng', 'stage'],
  ['nợ', 'debt'],
  ['nhánh', 'branch'],
  ['gộp nhánh', 'merge the branch'],
  ['đánh giá', 'review'],
  ['rà soát', 'check'],
  ['kiểm thử', 'testing'],
  ['sửa lỗi', 'fix the bug'],
  ['yêu cầu', 'requirement'],
  ['nguyên nhân', 'cause'],
  ['cấu hình', 'configuration'],
  ['quy ước', 'convention'],
  ['ghi chú', 'note'],
  ['bản nháp', 'draft'],
]

// Lines `- term = translation`; every other line is skipped.
export function parsePairs(text) {
  return Array.from(text.matchAll(/^[^\S\r\n]*-[^\S\r\n]+([^=\s][^=\r\n]*?)[^\S\r\n]*=[^\S\r\n]*(\S[^\r\n]*?)[^\S\r\n]*$/gm), match => [
    match[1],
    match[2],
  ])
}
