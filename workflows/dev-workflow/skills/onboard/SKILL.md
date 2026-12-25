---
name: onboard
description: >
  Onboard a project into the dev-workflow workflow: check the machine (`dev-cli --workflow doctor dev-workflow`),
  make sure every repository of the project has its dev-cli ledger knowledge (run /dev-tools:project-onboard first
  where it is missing), onboard the project (`dev-cli --workflow onboard`), ask once whether workflows may prepare
  knowledge drafts for it when the vault has a knowledge base and nothing was chosen, then fill the project file
  (`_project.md`: git conventions, configuration and upcode, what not to do) with the user. Use when the user says
  "onboard project vào dev-workflow", "dùng workflow cho project X", "thêm repo vào project", or when
  `dev-cli --workflow new` says the project is not onboarded.
argument-hint: "<slug project> <đường dẫn repo ...>"
---

# dev-workflow: onboard một project

1. **Máy có chạy được không**
   ```bash
   dev-cli --workflow doctor dev-workflow
   ```
   `FAIL` (vault chưa cấu hình, thiếu plugin bắt buộc): nói người dùng cách sửa (`OBSIDIAN_VAULT` trong cấu hình
   dev-cli, `dev-cli --agent-resource init`), dừng.

2. **Project gồm những repo nào**: hỏi người dùng slug ngắn (`[a-z0-9-]`, ≤ 24 ký tự), tên hiển thị, các repo
   (đường dẫn), Jira (site, project key) nếu có. Chạy thử, không ghi gì:
   ```bash
   dev-cli --workflow onboard dev-workflow --project <slug> --repo <path> [--repo <path> ...] [--name "<tên>"] \
     [--base <nhánh gốc>] [--jira-site <id> --jira-project <KEY>]
   ```

3. **Repo thiếu ledger knowledge** (dòng `!`, exit 3): onboard dev-cli cho repo đó trước bằng skill
   `/dev-tools:project-onboard --project <slug>` (chạy trong repo đó), để knowledge vào thẳng
   `dev-ledger/<slug>/<repo>/` trong vault. Xong thì quay lại bước 2. Knowledge cũ (`~`): nói với người dùng,
   vẫn onboard được.
   - Kế hoạch có dòng `ledger of <repo> joins the project`: với `--yes`, dev-cli chuyển ledger của repo từ
     `dev-ledger/_repos/` vào `dev-ledger/<slug>/`. Nói với người dùng.
   - Dòng `still in .dev-cli/ledger`: ledger cũ chưa vào vault. Gợi ý người dùng chạy `dev-cli --ledger migrate`
     trong repo đó (kế hoạch, mã, `--confirm` chỉ khi người dùng gõ mã). Không bắt buộc để onboard.

4. **Onboard**: người dùng đồng ý thì chạy lại lệnh ở bước 2 với `--yes`. dev-cli ghi `projects.json`, tạo
   `_project.md` và kho git của project (ngoài vault, không push).

5. **Knowledge của project** (chỉ khi kế hoạch ở bước 2 có dòng `knowledge base (vault <vault>): …`; không có
   dòng đó nghĩa là vault chưa có knowledge base, bỏ qua bước này):
   - `not chosen yet` / `chưa chọn`: hỏi người dùng **một lần** bằng AskUserQuestion: "Có cho các workflow chuẩn
     bị nháp tri thức cho project `<slug>` không?" (bật / tắt / để sau). Bật hoặc tắt thì ghi câu trả lời:
     ```bash
     dev-cli --kb project <slug> --vault <vault> --capture on|off
     ```
     Claude Code hỏi lại một lần nữa (hook của plugin knowledge). "Để sau": không ghi gì.
   - Đã bật mà có dòng `no folder in the knowledge base yet`: gợi ý người dùng onboard knowledge cho project
     (skill `/knowledge:onboard`, hoặc `dev-cli --workflow onboard knowledge --project <slug> --vault <vault>`).
     Không tự chạy lệnh đó với `--yes`: tạo thư mục project trong knowledge base là quyết định của người dùng.
     Onboard knowledge tự bật công tắc (trừ khi đã có lựa chọn "tắt"): không cần hỏi lại câu bật / tắt.
   - Mọi nháp tri thức đều chờ người dùng duyệt (rule `knowledge-safety`); bật công tắc không xuất bản gì.

6. **Điền `_project.md`** cùng người dùng:
   - "Quy ước git": đọc `dev-cli --ledger brief --skill code --sections conventions --project <repo>` của từng repo
     và `git log --oneline -20` để thấy tiền tố nhánh, nhánh gốc, mẫu commit message; đề xuất, người dùng xác nhận.
   - "Cấu hình và upcode", "Không làm": hỏi người dùng (repo cấu hình theo môi trường, ai commit / deploy, điều cấm).
   - Luật chung cho mọi repo của project mà người dùng chốt (ví dụ mẫu commit): đề nghị thêm vào ledger chung
     của project (`dev-cli --ledger promote --shared --in-project <slug> --skill code --text-only --text "..."`,
     theo các bước có mã của rule `project-ledger`).
   - Ghi bằng Edit các mục chữ, không đụng frontmatter và khối `<!-- workflow:repos -->`. Không ghi đường dẫn máy,
     token, URL có mật khẩu.

7. **Đồng bộ vault**: giao cho agent `dev-workflow:vault-sync` (Sonnet, chạy nền). Agent kéo remote về trước, rồi
   chạy Git Vault Sync; không được thì tự commit + push vault. Báo kết quả và bước tiếp theo: tạo task bằng
   `/dev-workflow:run`. Agent báo conflict (exit 7, chưa đổi gì): đưa người dùng các lựa chọn agent trả về bằng AskUserQuestion
   (giữ cả hai / giữ bản trên máy / lấy bản remote / để sau), áp dụng đúng lựa chọn rồi đồng bộ lại, theo mục
   "Conflict: người dùng quyết" của skill `obsidian-vault:sync`. Không tự chọn.
