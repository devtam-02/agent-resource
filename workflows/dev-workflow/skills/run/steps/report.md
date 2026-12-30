# Bước report: viết, bổ sung, đánh giá lại `1-report.md`

Trước khi viết: `dev-cli --workflow standards dev-workflow report`.

## Làm rõ trước khi viết (plugin `coding`, khi đã cài)

Danh sách skill của phiên có `coding:brainstorming` thì dùng theo loại task. Không có thì bỏ qua mục này và làm
theo các mục dưới như trước (không báo lỗi, không cài hộ).

| Loại task | Skill | Khi nào |
|---|---|---|
| feature | `coding:brainstorming` | yêu cầu còn chỗ làm đổi kết quả: chưa rõ mục đích, phạm vi, hoặc có vài cách làm khác hẳn nhau. Yêu cầu đã rõ thì viết report luôn |
| bug | `coding:systematic-debugging` | luôn, trước khi viết §5. Thêm `coding:brainstorming` chỉ khi có nhiều cách sửa |
| hotfix | `coding:systematic-debugging` | luôn. Không brainstorming |
| analysis | `coding:brainstorming` | để rõ các câu hỏi cần trả lời (bảng C) |

- Kết quả nằm trong report, không có file thiết kế riêng: điều người dùng muốn và vì sao vào §3, phân tích và
  nguyên nhân gốc vào §5, các phương án và phương án được chọn vào §6, câu còn mở vào §7.
- Mỗi câu hỏi cho người dùng vẫn theo SKILL.md mục 3c: `log --kind ask` trước khi hỏi, `answer` khi có trả lời.
- Ở bước report, `coding:systematic-debugging` dừng ở nguyên nhân gốc kèm bằng chứng (đọc code, log, tái hiện).
  Sửa code là việc của bước code.
- Skill dừng ở ranh giới bước: report viết xong thì gợi ý việc tiếp theo và dừng, không tự gọi skill của bước sau.
- Chỉ dùng skill có tiền tố `coding:`. Skill cùng tên của plugin khác ghi tài liệu vào `docs/` của repo và tự
  gọi bước sau, trái với workflow này.

## Thu thập (giao subagent, chỉ đọc)

Giao song song khi cần, mỗi agent một câu hỏi rõ, nói rõ phải trả theo khung `STATUS / FILES / HUMAN`:

| Cần | Agent |
|---|---|
| Luồng hiện tại trong code, chỗ cần đổi, nguyên nhân có `repo:path:line` | `dev-workflow:workflow-scout` (một agent mỗi repo hoặc mỗi câu hỏi) |
| Log ứng dụng của một service trên một môi trường | `dev-tools:log-analyst` (một agent mỗi service × môi trường) |
| Dữ liệu DB (chỉ đọc) | `dev-tools:sql-explorer` |
| Ghi chú cũ trong vault liên quan | `obsidian-vault:vault-reader` |

Đưa cho agent: câu hỏi, repo (đường dẫn), môi trường, khoảng thời gian, đường dẫn task trong vault. Mỗi dòng
`HUMAN` của kết quả thành một `log --kind ask` và được hỏi theo SKILL.md mục 3c.

## Viết

- Theo đúng các mục của template (không đổi tên, không xoá mục; mục không áp dụng thì ghi lý do). Xoá gợi ý
  `<!-- hd: … -->` của mục đã viết.
- Mỗi kết luận §5 gắn (F) kèm bằng chứng hoặc (S). Bug: nguyên nhân gốc và vì sao không bị bắt sớm hơn.
- Hotfix: §6.1 Kế hoạch ngắn là plan (bảng T: ID, Repo, Việc, Estimate, Kiểm, Hoàn tác).
- Phân tích: §6 trả lời từng câu C; việc tiếp theo **đề xuất** thành task phát sinh (`new --from <task>`), chỉ tạo khi
  người dùng chọn (SKILL.md mục 3b).
- Viết §1 Tóm tắt sau cùng; cập nhật `summary` của task nếu cần.
- Xong: `dev-cli --workflow check --doc report` và sửa các cảnh báo hợp lý.
- Cuối cùng: làm `1-report_summary.md` theo `steps/summary.md` (agent `dev-workflow:summary-writer`).

## Đánh giá lại (người dùng đã sửa plan, hoặc có phát hiện mới)

1. `dev-cli --workflow diff --doc plan --seen` (hoặc tài liệu người dùng vừa sửa): đọc đúng phần đổi.
2. Tìm chỗ report không còn đúng với phần đổi đó (thường §3, §5, §6). Chỉ sửa những chỗ đó, ghi ngày ở chỗ sửa
   (`(sửa 03/12)`), không viết lại cả report.
3. Làm lại `1-report_summary.md` theo `steps/summary.md`.
4. Báo người dùng: sửa mục nào, vì sao; tài liệu nào có thể cần xem lại. Không tự sửa plan.
