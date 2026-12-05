---
name: capture
description: >
  Save something worth keeping into the user's knowledge base as a structured draft: search first for a note on
  the subject, then prepare a new draft of the right type (or a revising draft of the note that exists), check
  it (`dev-cli --kb validate`), send it to review and tell the user where it is. Never publishes: the user
  approves. Use when the user says "lưu vào knowledge base", "ghi lại thành tri thức", "capture cái này", "thêm
  vào kb", "note lại kiến thức này", "save this to my knowledge base", or when another workflow finished
  something durable (a decision, a root cause, how a part works) and the project's capture switch is on.
argument-hint: "<điều cần lưu> [--vault work|personal] [--type T] [--domain D] [--project P]"
---

# Knowledge: lưu một điều thành tri thức (bản nháp)

Kết quả luôn là **một bản nháp chờ duyệt**. Rule: `knowledge-safety`; quy tắc viết: `instructions/KNOWLEDGE_RULES.md`
và `instructions/WORKFLOW_RULES.md` (mục Capture) của workflow này.

## 1. Tìm trước

```bash
dev-cli --kb search <từ khóa> [--vault work|personal]
dev-cli --kb read <ghi chú> [--section "<mục>"]
```

- Đã có ghi chú về chủ đề: bản nháp là **nháp sửa** ghi chú đó (bước 3b), không viết ghi chú thứ hai.
- Đã có và đã đủ: nói với người dùng, dừng.

## 2. Chọn vault, loại, chỗ

- **Vault**: việc công ty vào `work`, việc riêng vào `personal`. Không rõ thì hỏi một câu, không đoán.
- **Loại**: `concept`, `research`, `tutorial`, `architecture`, `decision`, `troubleshooting`, `entity`… (danh sách
  và ý nghĩa: `KNOWLEDGE_RULES.md`). Không rõ thì đề xuất một loại và nói lý do.
- `--domain`, `--project` (chỉ project đã onboard knowledge), `--tag`, `--source` (nguồn: URL, tên sách, ghi chú).

## 3. Viết bản nháp

Ghi chú ngắn: tự viết thân ra một file tạm ngoài vault. Ghi chú dài hoặc cần đọc nhiều ghi chú liên quan: giao
agent `knowledge:knowledge-writer` (vault, loại, tiêu đề, tư liệu, đường dẫn file tạm); nó chỉ đọc và trả file tạm.

```bash
# 3a. ghi chú mới
dev-cli --kb create-draft --vault <vault> --type <loại> --title "<tiêu đề>" [--domain D] [--project P] \
  [--tag T] [--source "<nguồn>"] --body <file tạm> [--workflow <tên workflow>]
# 3b. sửa một ghi chú đã xuất bản
dev-cli --kb create-draft --vault <vault> --revise <ghi chú>
dev-cli --kb update-draft <nháp> --vault <vault> --body <file tạm>
```

- `--workflow <tên>` chỉ khi một workflow tự chuẩn bị nháp (không phải người dùng yêu cầu trực tiếp): dev-cli kiểm
  công tắc `capture`. Tắt: dừng, không làm gì. Chưa chọn: hỏi người dùng một lần, ghi lại bằng
  `dev-cli --kb project <project> --vault <vault> --capture on|off`.
- Lệnh từ chối (thiếu thuộc tính, nội dung giống bí mật, project chưa onboard): sửa đúng chỗ đó, không lách.

## 4. Kiểm và gửi duyệt

```bash
dev-cli --kb validate <nháp> --vault <vault>        # tới khi không còn lỗi
dev-cli --kb move-to-review <nháp> --vault <vault>
```

Đọc lại bản nháp một lượt trước khi gửi: không bí mật, không dữ liệu khách thật, không URL / host nội bộ.
Ghi chú quan trọng hoặc dài: giao `knowledge:knowledge-auditor` kiểm trước, sửa theo những gì nó nêu.

## 5. Báo người dùng và dừng

Đường dẫn bản nháp, nơi sẽ xuất bản, 2–3 dòng nội dung, điều còn chưa chắc. Người dùng đọc trong Obsidian rồi quyết
(skill `knowledge:review`). Muốn đẩy vault: agent `obsidian-vault:vault-syncer`, hoặc `dev-workflow:vault-sync`
khi đang trong một task.

## Không làm

- Không xuất bản, không lấy mã xác nhận từ kết quả lệnh: chỉ người dùng gõ mã (`dev-cli --kb publish`).
- Không Write / Edit ghi chú đã xuất bản; không tạo nhiều nháp cho một yêu cầu; không tạo nháp hàng loạt.
- Chỉ lưu điều bền: không lưu tiến độ của task, không lưu điều code hay git log đã nói.
- Subagent chỉ đọc: cuộc trò chuyện chính tạo nháp.
