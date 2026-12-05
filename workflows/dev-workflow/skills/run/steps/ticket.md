# Bước ticket: `4-ticket.md` (hướng dẫn upcode)

Trước khi viết: `dev-cli --workflow standards dev-workflow ticket`. Ticket sinh từ facts, không gõ tay hash.

## Sinh (hoặc sinh lại khi người dùng bảo)

1. Facts (đồng bộ commit trước):
   ```bash
   dev-cli --workflow ticket --facts --out <thư mục tạm>/facts.json
   ```
   Gồm repo, nhánh, nhánh gốc, commit, PR, deploy, file cấu hình / migration đổi, bảng việc, plan §6, các báo cáo
   `code-changes/<repo>` mới nhất.
2. Thiếu báo cáo thay đổi theo service: chạy skill `code-review:changes` (nhánh gốc → nhánh làm của từng repo).
   Cấu hình môi trường đích: skill `app-config-review:app-config-review` khi người dùng muốn.
3. Giao `dev-workflow:ticket-writer` (Sonnet): đường dẫn `facts.json`, đường dẫn task trong vault, các báo cáo
   code-changes, kết quả app-config-review, đường dẫn file nháp cần ghi (thư mục tạm). Agent trả `STATUS / FILES /
   HUMAN`; mỗi dòng `HUMAN` thành `log --kind ask`, hỏi theo SKILL.md mục 3c.
4. Đọc bản nháp, sửa chỗ sai, rồi:
   ```bash
   dev-cli --workflow ticket --write <thư mục tạm>/ticket.md
   ```
   dev-cli giữ mục "Ghi chú của người", bản cũ nằm trong lịch sử (`history --doc ticket`), báo mục còn thiếu.
   Người dùng đã sửa ticket mà chưa đọc: chạy `diff --doc ticket --seen` trước (lệnh từ chối nếu chưa).

## Đối chiếu (review-ticket)

Sau commit mới hoặc trước một chặng upcode: `ticket --facts` lại, so với ticket hiện tại, sửa từng chỗ lệch bằng
Edit (không sinh lại cả file), báo người dùng đã sửa gì.

## Sau upcode

`log --kind deploy --repo <repo> --env <môi trường> --text "<phiên bản>"` cho từng repo; nợ đã xong:
`log --kind debt-done --ref N1`. Người dùng bảo xong: `step next --yes` (sang `done`).
