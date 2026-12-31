# Bước code

Làm theo bảng việc (plan §4, hoặc report §6.1 với hotfix). Rule `project-ledger` vẫn áp dụng:

- Luật của ledger đã được đưa vào đầu phiên (khối `Ledger lessons`): làm theo ngay từ đầu.
- Trước khi sửa code: `dev-cli --ledger brief --skill code ...`. Ý của bản mô tả code có dấu `[recheck]` là ý
  có file nguồn đã đổi: đọc lại code trước khi tin.
- Xong một đầu việc mà học được điều không hiển nhiên: `dev-cli --ledger add --skill code --ref "<task> T<n>"`.
- Cuối phiên, phiên có sửa repo mà chưa ghi gì sẽ bị hook hỏi **một lần**: ghi entry, hoặc
  `dev-cli --ledger skip --skill code --reason "<vì sao không có gì>"`. Không ghi entry cho có.

## Cách làm từng việc (plugin `coding`, khi đã cài)

Danh sách skill của phiên có các skill `coding:` thì dùng như bảng dưới. Không có thì bỏ qua mục này và làm theo
bảng việc như trước (không báo lỗi, không cài hộ).

| Khi | Skill |
|---|---|
| Bắt đầu làm theo plan | `coding:executing-plans` (mặc định: làm trong phiên này, một lần review ở cuối). `coding:subagent-driven-development` chỉ khi người dùng chọn: mỗi việc một agent viết và một agent review, tốn nhiều lượt agent |
| Viết code của một việc | `coding:test-driven-development`: test hỏng trước, rồi code vừa đủ để test qua |
| Test hỏng, lỗi chưa rõ nguyên nhân | `coding:systematic-debugging` trước khi sửa |
| Trước khi nói "xong" và trước `log --kind done` | `coding:verification-before-completion`: chạy lệnh kiểm, đọc kết quả, rồi `log --kind test` |
| Xong các việc của plan | `coding:requesting-code-review` (đối chiếu với plan), rồi `log --kind review`. Xử lý nhận xét: `coding:receiving-code-review` |
| Người dùng chọn làm trên worktree | `coding:using-git-worktrees`. Mặc định là nhánh trong checkout chính: hook ghi commit tìm task ở đó |
| Mọi việc đã xong và đã review | `coding:finishing-a-development-branch`: chỉ báo cáo và gợi ý. Push, PR, merge khi người dùng yêu cầu |

Mức áp dụng theo loại task:

| Loại task | Test trước (TDD) | Debug có phương pháp |
|---|---|---|
| feature | có | khi gặp lỗi |
| bug | có: test tái hiện lỗi viết trước khi sửa | có |
| hotfix | nên có. Không kịp thì nợ test 48 giờ của hotfix vẫn giữ nguyên, không tự đóng | có |

- Hỏi **một lần** trước việc đầu tiên: commit sau mỗi việc, hay để thay đổi lại cho người dùng commit. Giữ đúng
  câu trả lời cho cả lượt.
- Các việc của plan đã duyệt chạy liền nhau, không hỏi lại giữa chừng. Dừng và hỏi khi phải đổi phạm vi, API
  hoặc hợp đồng công khai, dữ liệu đã lưu, hoặc phải ghi ra ngoài repo. Mỗi phán quyết tự đưa ra: một dòng
  `log --kind decision` (quyết gì, vì sao, sai thì mất gì).
- Subagent của các skill này chỉ sửa code trong thư mục được giao, không chạy `dev-cli --workflow log`. Cuộc trò
  chuyện chính ghi log.
- Chỉ dùng skill có tiền tố `coding:`. Skill cùng tên của plugin khác tự commit, tự gọi bước sau và đưa ra menu
  merge, push, trái với workflow này.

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
