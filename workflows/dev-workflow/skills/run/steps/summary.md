# Bản tóm tắt: `1-report_summary.md`, `2-plan_summary.md`

Một màn hình để người dùng kiểm nhanh report hoặc plan. Là **phần cuối của việc viết report / plan**, không phải một
việc riêng phải hỏi: làm mỗi khi nội dung report hoặc plan vừa đổi trong lượt này.

| Vừa xảy ra | Làm lại |
|---|---|
| viết, bổ sung, đánh giá lại report | `report_summary` |
| sinh plan, sửa plan | `plan_summary` |
| vừa đọc `diff` phần người dùng sửa trong report / plan | bản tóm tắt của tài liệu đó |
| người dùng nói "tóm tắt lại report / plan" | bản được nói tới |
| chỉ sửa chính tả, link, định dạng; dấu `✅` do dev-cli đặt | không cần |

Task cũ chưa có file tóm tắt: tạo mới ở lần này. Hotfix và analysis không có plan nên chỉ có `report_summary`.

## Cách làm

1. Report / plan đã xong và đã `check`. Giao agent `dev-workflow:summary-writer` (mỗi tài liệu một agent), đưa đủ:
   tài liệu cần soạn, loại task, đường dẫn bản đầy đủ, đường dẫn file tóm tắt, đường dẫn file nháp trong thư mục
   tạm, các câu hỏi `A<n>` đang chờ.
2. Đọc bản nháp và đối chiếu với bản đầy đủ: kết luận, số liệu, estimate, mã `V` / `A`. Sai thì sửa ngay.
3. Ghi vào vault bằng Write / Edit (subagent không được ghi vault), rồi
   `dev-cli --workflow check --doc report_summary` (hoặc `plan_summary`).
4. Dòng `HUMAN` thành `log --kind ask`. Chỗ agent báo bản đầy đủ mâu thuẫn hoặc thiếu: xem lại; đúng là lỗi của tài
   liệu vừa viết thì sửa tài liệu rồi sửa bản tóm tắt theo.
5. Kết lượt: chỉ cho người dùng **bản tóm tắt trước**, bản đầy đủ sau.

## Người dùng sửa thẳng bản tóm tắt

Hook chặn ghi đè cho tới khi đọc `dev-cli --workflow diff --doc report_summary --seen` (hoặc `plan_summary`). Phần
họ sửa là góp ý cho bản đầy đủ: nêu chỗ report / plan đang khác và hỏi có sửa theo không (SKILL.md mục 3c). Không
lặng lẽ ghi đè góp ý đó.
