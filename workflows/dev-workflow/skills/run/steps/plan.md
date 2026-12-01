# Bước plan: `2-plan.md` (feature, bug)

Trước khi viết: `dev-cli --workflow standards dev-workflow plan`. Hotfix không có plan: kế hoạch ngắn nằm ở report §6.1.

## Sinh plan từ report

1. Đọc report §3, §5, §6 (chỉ các mục đó) và `_project.md` (quy ước git, cấu hình và upcode, không làm).
2. Viết plan theo template:
   - §3 Giải pháp: phương án đã chọn ở report §6 và lý do; link, không chép lại report.
   - §4 Việc: mỗi dòng ≤ 2 ngày, ID `T1`… không đổi về sau, estimate `2h` / `1d`. Bảng này là nguồn của tiến độ,
     Jira và ticket.
   - §5 nhánh theo `_project.md`; §6 mỗi thay đổi cấu hình / DB / Kafka / API một dòng (không có thì "Không");
     §7 lệnh test; §8 rủi ro kèm hoàn tác; §9 quyết định đã chốt.
   - Plan không chứa tiến độ hay nhật ký.
3. Câu hỏi chưa chốt: `log --kind ask`. `dev-cli --workflow check --doc plan`.
4. Gợi ý người dùng xem plan trong Obsidian, sửa nếu muốn, rồi quyết khi nào sang code.

## Đánh giá lại (người dùng đã sửa report, hoặc code thực tế khác plan)

1. `dev-cli --workflow diff --doc report --seen` (hoặc đọc các dòng `finding` / `commit` mới trong log).
2. Đề xuất chỗ sửa plan (mục nào, đổi gì) cho người dùng; sửa khi họ đồng ý. Đổi hướng lớn: thêm một dòng §10
   `- vN · ngày · đổi gì · vì sao`. Việc bỏ: `~~T3~~`, không dùng lại ID.

## Jira (chỉ khi người dùng yêu cầu)

Bảng §4 là danh sách việc cho skill `jira-work:create-task`: summary = việc, estimate, parent = issue trong
`jira` của task (hoặc `jira-work:jira-parent-finder` đề xuất). Bản nháp, mã xác nhận người dùng gõ lại, hook:
đúng rule `jira-safety`. Tạo xong: điền cột Jira của §4 và `log --kind jira --text "<key> · từ T2"`.
