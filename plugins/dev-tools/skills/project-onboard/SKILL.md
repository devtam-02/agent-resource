---
name: project-onboard
description: >
  Read a code repository and write what a developer needs before changing it — architecture, layout,
  coding conventions, how to build/test/run, configuration, integrations, pitfalls — into the project
  ledger (`dev-cli --ledger knowledge`: the Obsidian vault's `dev-ledger/<project>/<repo>/project-onboard/
  knowledge.md`, or `<repo>/.dev-cli/ledger/` without a vault), with file:line evidence, then syncs the vault. Every later coding task reads it first (rule project-ledger).
  People's Notes in that file are kept across runs. Use when the user says "đọc hiểu project", "onboard
  project", "tìm hiểu kiến trúc repo", "quy tắc viết code của repo này", "cập nhật knowledge", "học
  project này", "onboard this repo", or when the ledger brief says there is no knowledge or it is stale
  and the user agrees.
argument-hint: "[đường dẫn repo] [--project <slug>] [--area <thư mục,...>]"
---

# Đọc hiểu project và ghi vào ledger

Kết quả là `knowledge.md` của repo: 8 mục cố định, mỗi khẳng định có bằng chứng `file:dòng`. Mọi việc viết
code sau này đọc file đó qua `dev-cli --ledger brief` (rule `project-ledger`). Spec:
`dev-cli/instructions/LEDGER_INSTRUCTIONS.md` (mục 4.0: ledger trong vault).

**Nơi lưu.** Có vault Obsidian thì ledger nằm ở `<vault>/dev-ledger/<project>/<repo>/`. Repo chưa thuộc project
nào nằm ở `dev-ledger/_repos/<repo>/`. dev-cli tự chọn thư mục, không tự ghép đường dẫn.

## 1. Kiểm tra

```bash
dev-cli --ledger status --project "<repo>"
```

- **Không nằm trong kho git**: dừng, nói với người dùng.
- **Knowledge còn mới** (dưới 20 commit, không đổi file build): hỏi người dùng có chạy lại không. Không thì dừng.
- **Không có `dev-cli`**: dừng, nói người dùng cài dev-cli.
- **Dòng đầu cho biết ledger nằm trong vault.** Xem repo thuộc project nào:
  - dòng `belongs to no project yet` mà người dùng đã nêu project (`--project <slug>`, hoặc "repo này của
    project shop"): mọi lệnh ghi bên dưới thêm `--in-project <slug>`;
  - chưa nêu project: hỏi một câu "repo này thuộc project nào (slug), hay để chưa thuộc project?". Không đoán.
- **Dòng `still in .dev-cli/ledger, not migrated`**: chưa ghi được vào vault.
  1. Chạy `dev-cli --ledger migrate --project "<repo>"` (không có `--confirm`) và cho người dùng xem kế hoạch
     cùng mã.
  2. Chỉ khi chính tin nhắn của người dùng có mã đó mới chạy lại với `--confirm <mã>`.
  3. Người dùng không muốn chuyển: dừng.

## 2. Chia vùng

- Đếm file nguồn: `git -C "<repo>" ls-files | grep -cE '\.(java|kt|ts|tsx|js|vue|py|go|cs)$'`.
- **Dưới khoảng 1.500 file, một module**: một vùng `all`.
- **Lớn hơn, hoặc nhiều module Maven/Gradle/workspace**: chia theo module hoặc thư mục cấp một, tối đa 4 vùng.
  Thêm một vùng `root` cho file build, cấu hình và tài liệu chung.

## 3. Giao `dev-tools:project-scout`

Mỗi vùng một agent, giao **trong cùng một tin nhắn** để chạy song song, mỗi agent ghi ra một file tạm:

```text
REPO=<đường dẫn tuyệt đối>
AREA=<all | thư mục/module, ...>
OUT=<thư mục tạm>/scout-<n>.md
```

Không tự đọc lại các vùng đó trong lúc agent đang chạy.

## 4. Gộp thành knowledge

- Đọc các file `OUT`, gộp thành đúng 8 mục theo thứ tự:
  `Overview`, `Architecture`, `Layout`, `Conventions`, `Build, test, run`, `Configuration`,
  `Integrations`, `Pitfalls`.
- Giữ bằng chứng, bỏ trùng lặp. Hai vùng mâu thuẫn thì ghi cả hai, kèm bằng chứng.
- **Viết ngắn, viết cho người sắp sửa code**: lệnh chạy được ngay, quy tắc rõ ràng, điểm dễ sai. Không chép lại
  README.
- **Giới hạn độ dài**: mỗi mục tối đa 4.000 ký tự, cả file tối đa 16.000 ký tự. Mục trống ghi `—`.
- **Không viết `## Notes`**: mục đó là của người.
- **Không đưa vào**: giá trị secret, dữ liệu khách hàng, mật khẩu. Chỉ ghi tên key.

```bash
dev-cli --ledger knowledge --project "<repo>" --path <file đã gộp> [--in-project <slug>]
```

Lệnh báo lỗi định dạng (thiếu mục, quá dài, giống bí mật): sửa đúng chỗ đó rồi chạy lại.

## 5. Báo lại và hỏi về luật

- Báo người dùng 5–8 dòng: kiến trúc, lệnh build/test, những quy tắc và điểm dễ sai quan trọng nhất.
- Hỏi: **"Có quy tắc nào trong đây nên thành luật không?"** Luật được đưa vào brief ở mọi lần viết code.
- Người dùng chọn thì đi theo rule `project-ledger`:
  1. `dev-cli --ledger promote --skill code --text-only --text "<luật>"`, không có `--confirm`, để lấy kế hoạch và mã.
  2. Người dùng tự gõ lại mã trong tin nhắn của họ.
  3. Chạy lại với `--confirm <mã>`.
- Người dùng muốn ghi chú riêng (ví dụ "hỏi DBA trước khi đổi bảng X"): `dev-cli --ledger knowledge --note -`
  (đọc từ stdin), **chỉ khi họ yêu cầu**.
- Luật chung cho mọi repo của project: thêm `--shared` vào lệnh `promote`. Thói quen riêng của người dùng:
  thêm `--personal`.

## 6. Đồng bộ vault

Ledger nằm trong vault thì cuối cùng giao agent `dev-workflow:vault-sync` chạy nền (Git Vault Sync, không được
thì git commit + push; luôn kéo remote về trước). Không có agent đó thì dùng `obsidian-vault:vault-syncer`. Báo
lại đúng dòng agent trả về. Agent báo conflict (exit 7, chưa đổi gì): hỏi người dùng chọn một trong các lựa chọn
agent trả về, theo mục "Conflict: người dùng quyết" của skill `obsidian-vault:sync`; không tự chọn. Ledger nằm
trong repo thì bỏ qua bước này.

## Không làm

- Không sửa code hay cấu hình của repo, không commit, không tạo branch.
- Không sửa tay file ledger (`dev-ledger/` trong vault, hay `.dev-cli/ledger/`), không ghi bằng obsidian-vault:
  chỉ đi qua `dev-cli --ledger` (hook chặn).
- Không ghi vào ledger toàn cục (`--global`) từ skill này: knowledge luôn là của project.
