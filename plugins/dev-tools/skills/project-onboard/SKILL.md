---
name: project-onboard
description: >
  Read a code repository and write what a developer needs before changing it — architecture, layout,
  coding conventions, how to build/test/run, configuration, integrations, pitfalls — into the project
  ledger (`dev-cli --ledger knowledge`: the Obsidian vault's `dev-ledger/<project>/<repo>/project-onboard/
  knowledge.md`, or `<repo>/.dev-cli/ledger/` without a vault), each point with its source files, then syncs the vault. Every later coding task reads it first (rule project-ledger). When only some source files changed since, it rewrites those points alone.
  People's Notes in that file are kept across runs. Use when the user says "đọc hiểu project", "onboard
  project", "tìm hiểu kiến trúc repo", "quy tắc viết code của repo này", "cập nhật knowledge", "học
  project này", "onboard this repo", or when the ledger brief says there is no knowledge or it is stale
  and the user agrees.
argument-hint: "[đường dẫn repo] [--project <slug>] [--area <thư mục,...>]"
---

# Đọc hiểu project và ghi vào ledger

Kết quả là `knowledge.md` của repo: 8 mục cố định, mỗi ý kết thúc bằng nguồn của nó,
`(src: đường/dẫn[:dòng][, đường/dẫn])`. Nhờ nguồn, dev-cli biết ý nào đã cũ khi file đổi. Mọi việc viết
code sau này đọc file đó qua `dev-cli --ledger brief` (rule `project-ledger`). Spec:
`dev-cli/instructions/LEDGER_INSTRUCTIONS.md` (mục 4.0: ledger trong vault).

**Nơi lưu.** Có vault Obsidian thì ledger nằm ở `<vault>/dev-ledger/<project>/<repo>/`. Repo chưa thuộc project
nào nằm ở `dev-ledger/_repos/<repo>/`. dev-cli tự chọn thư mục, không tự ghép đường dẫn.

## 1. Kiểm tra

```bash
dev-cli --ledger status --project "<repo>"
```

- **Không nằm trong kho git**: dừng, nói với người dùng.
- **Đã có knowledge**: chạy `dev-cli --ledger knowledge --stale --project "<repo>"` (chỉ đọc). Dòng đầu cho biết
  `X of Y points need a recheck, Z have no source`.
  - X = 0, knowledge dưới 20 commit và không đổi file build: hỏi người dùng có chạy lại không. Không thì dừng.
  - X > 0, X không quá nửa Y, và Z không quá nửa Y: **chỉ viết lại ý cũ** (mục 3b), trừ khi người dùng muốn
    đọc lại cả repo.
  - Còn lại (phần lớn ý đã cũ, hoặc phần lớn ý không ghi nguồn vì viết theo dạng cũ): chạy đầy đủ, mục 2 trở đi.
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

## 3b. Chỉ viết lại ý cũ

Dùng khi mục 1 chọn cách này. Không chia vùng, không đọc lại cả repo.

1. Ghi danh sách ra file tạm: `dev-cli --ledger knowledge --stale --project "<repo>" > <thư mục tạm>/points.md`.
2. Giao **một** `dev-tools:project-scout` (trên 25 ý thì chia đôi danh sách, hai agent song song):

   ```text
   REPO=<đường dẫn tuyệt đối>
   AREA=all
   POINTS=<thư mục tạm>/points.md
   OUT=<thư mục tạm>/recheck.md
   ```

3. Đọc bản hiện có: file `project-onboard/knowledge.md` trong thư mục mà `dev-cli --ledger status` in ở dòng
   `project ledger of ...` (chỉ đọc). Chép 8 mục ra file tạm, **không** chép dòng `<!-- ledger: ... -->`, tiêu đề
   `# Knowledge` và mục `Notes`.
4. Áp từng khối của `OUT` vào bản chép: `REPLACE` thay ý cũ bằng dòng `NEW`; `DROP` bỏ ý; `KEEP` giữ nguyên chữ
   (đổi nguồn nếu agent ghi `NEW`); các ý ở `## New` thêm vào đúng mục. **Mọi ý khác giữ nguyên từng chữ.**
5. Ghi bằng lệnh ở mục 4. Sau khi ghi, mọi ý lại được tính là mới (mốc là commit hiện tại), nên ý nào agent báo
   chưa kiểm được thì nói rõ với người dùng, không lặng lẽ giữ.

## 4. Gộp thành knowledge

- Đọc các file `OUT`, gộp thành đúng 8 mục theo thứ tự:
  `Overview`, `Architecture`, `Layout`, `Conventions`, `Build, test, run`, `Configuration`,
  `Integrations`, `Pitfalls`.
- **Giữ nguồn của từng ý** đúng dạng `(src: đường/dẫn[:dòng][, đường/dẫn])`, ở cuối một dòng của ý, đường dẫn
  tính từ gốc repo; thư mục kết thúc bằng `/`. Gộp hai ý thì gộp cả nguồn. Mỗi ý một gạch đầu dòng cấp ngoài
  cùng: dev-cli tính "một ý" theo gạch đầu dòng đó.
- Bỏ trùng lặp. Hai vùng mâu thuẫn thì ghi cả hai, mỗi ý với nguồn của nó.
- **Viết ngắn, viết cho người sắp sửa code**: lệnh chạy được ngay, quy tắc rõ ràng, điểm dễ sai. Không chép lại
  README.
- **Giới hạn độ dài**: mỗi mục tối đa 4.000 ký tự, cả file tối đa 16.000 ký tự. Mục trống ghi `—`.
- **Không viết `## Notes`**: mục đó là của người.
- **Không đưa vào**: giá trị secret, dữ liệu khách hàng, mật khẩu. Chỉ ghi tên key.

```bash
dev-cli --ledger knowledge --project "<repo>" --path <file đã gộp> [--in-project <slug>]
```

Lệnh báo lỗi định dạng (thiếu mục, quá dài, giống bí mật): sửa đúng chỗ đó rồi chạy lại.

Lệnh vẫn ghi nhưng có thể cảnh báo về nguồn:

- `warning: N of M points name no source`: xem lại các ý đó. Ý nào đọc ra từ file thì thêm nguồn rồi ghi lại;
  ý không có file để chỉ (suy ra từ git log) thì để vậy.
- `warning: sources not found in the repository: ...`: đường dẫn sai (thường là tính từ thư mục vùng chứ không
  từ gốc repo): sửa rồi ghi lại.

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
