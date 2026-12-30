# Bước plan: `2-plan.md` (feature, bug)

Trước khi viết: `dev-cli --workflow standards dev-workflow plan`. Hotfix không có plan: kế hoạch ngắn nằm ở report §6.1.

## Sinh plan từ report

Danh sách skill của phiên có `coding:writing-plans` (plugin `coding`): viết plan bằng skill đó. Nó đặt nội dung
vào đúng các mục của template (bảng trong mục "With a dev-workflow Task" của skill) và dừng khi plan viết xong.
Thực thi là bước code, do người dùng quyết. Không có plugin: làm theo các bước dưới như trước. Có hay không,
các bước dưới vẫn là yêu cầu của plan.

1. Đọc report §3, §5, §6 (chỉ các mục đó) và `_project.md` (quy ước git, cấu hình và upcode, không làm).
2. Viết plan theo template:
   - §3 Giải pháp: phương án đã chọn ở report §6 và lý do; link, không chép lại report.
   - §4 Việc: trước tiên gom các việc chung một mục đích thành **đầu việc** `V1`, `V2`… (thường 2–5 đầu việc;
     mỗi đầu việc là một task Jira để log work cho gọn), rồi chia mỗi đầu việc thành các **việc** `T1`… ≤ 2 ngày,
     cột "Đầu việc" ghi `V` chứa nó. Estimate của `V` = tổng các `T`. ID không đổi về sau, estimate `2h` / `1d`.
     Bảng `T` là nguồn của tiến độ và ticket; bảng `V` là nguồn của Jira.
   - Sau hai bảng của §4, việc nào một dòng trong bảng chưa đủ để người khác làm được thì có một khối
     `### Task T<n>: <tên>`: file sẽ tạo hoặc sửa, các bước đánh số, lệnh kiểm và kết quả mong đợi. Giữ nguyên
     chữ `Task` và ID (các skill thực thi tìm việc theo tiêu đề này). Khối không có ô đánh dấu, không có tiến độ.
     Feature: khối đủ. Bug: khối rút gọn (test tái hiện lỗi, chỗ sửa, cách kiểm). Việc chỉ là một lệnh hay một
     dòng cấu hình: không cần khối.
   - §5 nhánh theo `_project.md`; §6 mỗi thay đổi cấu hình / DB / Kafka / API một dòng (không có thì "Không");
     §7 lệnh test; §8 rủi ro kèm hoàn tác; §9 quyết định đã chốt.
   - Plan không chứa tiến độ hay nhật ký (dấu `✅` ở §4 do dev-cli tự đặt khi `log --kind done`).
3. Câu hỏi chưa chốt: `log --kind ask`. `dev-cli --workflow check --doc plan`.
4. Làm `2-plan_summary.md` theo `steps/summary.md` (agent `dev-workflow:summary-writer`).
5. Gợi ý người dùng xem bản tóm tắt trước, rồi plan trong Obsidian, sửa nếu muốn, rồi quyết khi nào sang code.

## Đánh giá lại (người dùng đã sửa report, hoặc code thực tế khác plan)

1. `dev-cli --workflow diff --doc report --seen` (hoặc đọc các dòng `finding` / `commit` mới trong log).
2. Đề xuất chỗ sửa plan (mục nào, đổi gì) cho người dùng; sửa khi họ đồng ý. Đổi hướng lớn: thêm một dòng §10
   `- vN · ngày · đổi gì · vì sao`. Việc bỏ: `~~T3~~`, không dùng lại ID.
3. Plan đã sửa: làm lại `2-plan_summary.md` theo `steps/summary.md`.

## Jira (chỉ khi người dùng yêu cầu)

Bảng **Đầu việc** của §4 là danh sách cho skill `jira-work:create-task`: mỗi `V` một task, summary = đầu việc,
estimate = tổng, mô tả liệt kê các `T` của nó, parent = issue trong `jira` của task (hoặc
`jira-work:jira-parent-finder` đề xuất). Chỉ tạo sub-task cho từng `T` khi người dùng yêu cầu. Bản nháp, mã xác
nhận người dùng gõ lại, hook: đúng rule `jira-safety`. Tạo xong: điền cột Jira của dòng `V` và
`log --kind jira --text "<key> · từ V1"`. Log work sau đó ghi vào key của `V`. Plan cũ không có `V`: mỗi `T` một
task như trước.
