# Bước code

Làm theo bảng việc (plan §4, hoặc report §6.1 với hotfix). Rule `project-ledger` vẫn áp dụng:

- Luật của ledger đã được đưa vào đầu phiên (khối `Ledger lessons`): làm theo ngay từ đầu.
- Trước khi sửa code: `dev-cli --ledger brief --skill code ...`. Ý của bản mô tả code có dấu `[recheck]` là ý
  có file nguồn đã đổi: đọc lại code trước khi tin.
- Xong một đầu việc mà học được điều không hiển nhiên: `dev-cli --ledger add --skill code --ref "<task> T<n>"`.
- Cuối phiên, phiên có sửa repo mà chưa ghi gì sẽ bị hook hỏi **một lần**: ghi entry, hoặc
  `dev-cli --ledger skip --skill code --reason "<vì sao không có gì>"`. Không ghi entry cho có.

## Trong lúc code

| Khi | Lệnh |
|---|---|
| Tạo nhánh (theo `_project.md`) | `dev-cli --workflow log --kind branch --repo <repo> --text <nhánh> --base <nhánh gốc>` |
| Bắt đầu / xong / bỏ một việc | `log --kind start|done|drop --item T2 [--text "…"]`: xong một việc thì log `done` ngay; dev-cli tự đánh `✅ T2` trong plan §4, và `✅ V1` khi mọi việc của đầu việc đã xong |
| Commit | ghi `[T2]` trong message; hook tự ghi dòng `commit` vào log (0 token). Commit làm ngoài Claude: `log --sync` |
| Chạy test | `log --kind test --repo <repo> --text "pass · <lệnh> (<số test>)"` hoặc `fail · …` |
| Review (code-review:review-pr / code-reviewer) | `log --kind review --repo <repo> --text "blocker: no · <nguồn>"` |
| Mở PR (chỉ khi người dùng bảo) | `log --kind pr --repo <repo> --text "#64 <nhánh> → <đích> · mở"` |
| Deploy lên môi trường | `log --kind deploy --repo <repo> --env staging --text "<phiên bản / commit>"` |
| Lệnh chạy trên môi trường dùng chung | `log --kind cmd --text "<môi trường> · <lệnh, đã che>"` |
| Phát hiện, quyết định, câu hỏi | `log --kind finding | decision | ask` |

- Push, tạo PR, ghi DB, ghi Jira: chỉ khi người dùng yêu cầu, theo rule tương ứng.
- Code thực tế khác plan: ghi `finding`, nói với người dùng; sửa plan khi họ đồng ý (`steps/plan.md`, "Đánh giá lại").
- Hotfix: khi rời bước code, dev-cli tự thêm 2 nợ hạn 48 giờ; nhắc người dùng.

## Trước khi người dùng quyết sang ticket

`dev-cli --workflow step next` (không `--yes`) cho thấy: commit đã vào log chưa (tự `log --sync`), test sau commit
cuối, review có blocker không, PR, việc chưa xong. Đọc cảnh báo cho người dùng; họ bảo chuyển thì `--yes`.
