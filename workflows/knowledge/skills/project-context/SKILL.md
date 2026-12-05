---
name: project-context
description: >
  Keep a project's overview note (the first note an agent reads about the project) up to date: the project agent
  reads the repositories, the ledger knowledge and the project's notes (decisions, research, architecture, daily
  notes), compares them with the overview as it stands, and a revising draft of the overview is prepared, with
  the sections that change and why. Only for a project already onboarded into the knowledge base. Never
  publishes: the user approves. Use when the user says "cập nhật Overview của project X", "cập nhật ngữ cảnh
  project", "project context", "tổng quan project còn đúng không", "làm mới overview", "refresh project overview".
argument-hint: "<project> [--vault work|personal]"
---

# Knowledge: cập nhật tổng quan của một project (bản nháp sửa)

Kết quả là **một bản nháp sửa** ghi chú Overview của project, chờ duyệt. Rule: `knowledge-safety`; quy tắc:
`instructions/WORKFLOW_RULES.md` (mục Project context) của workflow này.

## 1. Project đã vào knowledge base chưa

```bash
dev-cli --kb project --vault <vault>                 # các project của vault và công tắc capture
dev-cli --kb search "<tên project> overview" --vault <vault>
```

- Project chưa có trong danh sách: dừng, nói người dùng onboard trước (skill `knowledge:onboard`). Không tự tạo
  thư mục của project.
- Overview chưa xuất bản mà còn là bản nháp từ lúc onboard (`dev-cli --kb list --status draft` / `review`): làm
  tiếp trên **bản nháp đó** (`update-draft`), không tạo bản thứ hai.
- Hỏi người dùng (một câu) đường dẫn các repo của project nếu chưa rõ từ ngữ cảnh.

## 2. Mở job và đọc hiện trạng

```bash
dev-cli --kb job start --kind project-context --vault <vault> --subject "<project>"      # in mã job
```

Giao agent `knowledge:knowledge-project`: vault, project, các repo, tên ghi chú Overview, file tạm `state.md` (ngoài
vault). Nó chỉ đọc và trả hiện trạng theo tám mục của Overview kèm bằng chứng, và bảng "Khác với tổng quan hiện có".

## 3. Quyết định đổi gì

Đọc `state.md` và Overview hiện có (`dev-cli --kb read <Overview> --vault <vault>`):

- Chỉ đổi mục có **bằng chứng** là đã khác; điểm "suy đoán" thì đưa vào Open Problems dưới dạng câu hỏi, hoặc bỏ.
- Giữ nguyên phần người dùng tự viết mà không có gì trái với nó.
- Key Decisions và Detailed Documents: liên kết tới ghi chú đã có (`[[ghi chú]]`), không chép lại nội dung.
- Không có gì khác: nói với người dùng, `dev-cli --kb job done <mã job> --detail "không đổi"`, dừng.

## 4. Bản nháp sửa

Viết thân mới ra file tạm `body.md` (dài thì giao `knowledge:knowledge-writer`: loại `project`, tư liệu là `state.md`
và Overview hiện có). Tám mục: Goals, Business Domain, Architecture, Main Services, Key Decisions, Open Problems,
Detailed Documents, References.

```bash
dev-cli --kb create-draft --vault <vault> --revise <Overview> --job <mã job>
dev-cli --kb update-draft <nháp> --vault <vault> --body <body.md>
dev-cli --kb validate <nháp> --vault <vault>        # tới khi không còn lỗi
dev-cli --kb move-to-review <nháp> --vault <vault>
dev-cli --kb job done <mã job> --detail "<nháp>; đổi mục <…>"
```

Đọc lại trước khi gửi: không giá trị secret, không dữ liệu khách thật, không URL / host / IP nội bộ (gọi tên hệ
thống). Thay đổi lớn: giao `knowledge:knowledge-auditor` kiểm bản nháp so với `state.md` trước `move-to-review`.

## 5. Báo người dùng và dừng

Đường dẫn bản nháp và một bảng ngắn: mục nào đổi, từ gì sang gì, bằng chứng. Người dùng đọc trong Obsidian rồi
quyết (skill `knowledge:review`).

## Không làm

- Không xuất bản, không lấy mã xác nhận từ kết quả lệnh: chỉ người dùng gõ mã (`dev-cli --kb publish`).
- Không Write / Edit ghi chú Overview đã xuất bản hay file cấu hình của project; không onboard thay người dùng.
- Không sửa code, không ghi ledger; không chạy cho nhiều project trong một lần gọi.
- Subagent chỉ đọc: cuộc trò chuyện chính tạo và sửa bản nháp.
