---
name: onboard
description: >
  A project joins the user's knowledge base: check the machine (`dev-cli --workflow doctor knowledge`), agree
  with the user on the project's short name, the vault (work or personal) and whether workflows may prepare
  knowledge drafts for it, show the plan (`dev-cli --workflow onboard knowledge`), run it with `--yes` only when
  the user says so (folder `02-Projects/<project>/`, its configuration, a draft of its overview), then fill the
  overview draft with the user and put it in review. The user publishes. Use when the user says "onboard
  knowledge cho project X", "tạo knowledge cho project", "bật knowledge base cho project", "thêm project vào
  knowledge base", or when another workflow reports that the project has no folder in the knowledge base yet.
argument-hint: "<slug project> [--vault work|personal]"
---

# Knowledge: onboard một project

Tạo thư mục project trong knowledge base là **quyết định của người dùng**. Chỉ một lệnh làm việc đó, và chỉ chạy
với `--yes` khi người dùng đã đồng ý với kế hoạch. Rule: `knowledge-safety`.

## 1. Máy có chạy được không

```bash
dev-cli --workflow doctor knowledge
```

- `FAIL vault ...: layout folders missing`: vault chưa sắp theo bố cục knowledge base. Việc đó do
  `dev-cli --kb init-vaults` làm (in kế hoạch và mã; chỉ chạy `--confirm <mã>` khi **người dùng tự gõ mã**). Nói
  với người dùng, dừng.
- `FAIL knowledge files`: `dev-cli --agent-resource init` (người dùng chạy trong terminal), dừng.
- `warn templates of ...`: gợi ý `dev-cli --kb sync-templates --vault <vault>` (cũng có mã), không bắt buộc.

## 2. Thống nhất với người dùng

- **Slug** của project: dùng đúng slug các workflow khác đang dùng cho project này (`dev-cli --workflow list`,
  `dev-cli --kb project`). Chưa có thì hỏi: `[a-z0-9-]`, tối đa 24 ký tự.
- **Vault**: việc công ty vào `work`, việc riêng vào `personal`. Không rõ thì hỏi, không đoán.
- **Công tắc capture**: onboard **là bật**. Đưa project vào knowledge base nghĩa là các workflow được tự chuẩn
  bị nháp tri thức cho project đó; nói rõ điều này với người dùng, không hỏi thêm một câu riêng. Mọi nháp vẫn
  chờ duyệt. Chỉ thêm `--capture off` khi người dùng nói họ muốn có thư mục project mà không muốn workflow tự
  viết nháp. Lựa chọn đã ghi từ trước (bật hay tắt) được giữ.

## 3. Kế hoạch, chưa ghi gì

```bash
dev-cli --workflow onboard knowledge --project <slug> --vault <vault> [--capture off] \
  [--name "<tên hiển thị>"] [--repo <tên repo>]...
```

Tên và danh sách repo được lấy từ project cùng slug của các workflow khác khi không nêu. Đọc kế hoạch cho người
dùng: thư mục, file cấu hình, công tắc (dòng `capture: on|off` và vì sao), bản nháp overview. `Nothing to do`: project đã onboard, sang bước 5 nếu
overview còn là nháp.

## 4. Onboard

Người dùng đồng ý thì chạy lại đúng lệnh đó với `--yes`. Claude Code hỏi lại một lần (hook). Kết quả:

- `02-Projects/<slug>/` và `kb-project.json`;
- một bản nháp `07-AI-Workspace/Pending-Review/<tên>-overview.md` (loại `project`). Overview chính thức
  (`02-Projects/<slug>/Overview.md`) chỉ có khi người dùng xuất bản bản nháp.

## 5. Điền bản nháp overview cùng người dùng

Overview là ghi chú đầu tiên một agent đọc về project. Viết ngắn, đúng, có nguồn.

- **Nguồn**: `_project.md` và các report / plan của project trong các workflow khác; ledger knowledge của từng
  repo (`dev-cli --ledger brief --skill code --sections conventions,build,pitfalls --project <repo>`); ghi chú đã
  có (`dev-cli --kb search <tên project, tên service>`). Đọc nhiều thì giao subagent chỉ đọc, nhận về tóm tắt.
- **Các mục** theo template: mục tiêu, miền nghiệp vụ, kiến trúc tổng thể, các service chính (bảng), quyết định
  quan trọng, vấn đề đang tồn tại, tài liệu chi tiết, tham khảo. Mục chưa có thông tin: hỏi người dùng, hoặc ghi
  rõ "chưa rõ" thay vì bịa.
- **Link** `[[...]]` chỉ tới ghi chú đang có (`validate` báo link gãy). Service, bảng, topic đáng có ghi chú
  riêng: đề nghị viết nháp loại `entity` sau, không viết hàng loạt.
- **Không đưa vào**: mật khẩu, token, chuỗi kết nối, dữ liệu khách hàng, URL / host / IP nội bộ. Gọi tên hệ
  thống, không ghi địa chỉ.
- Sửa bằng Edit trên file nháp (cuộc trò chuyện chính được sửa nháp), hoặc
  `dev-cli --kb update-draft <nháp> --vault <vault> --body <file>`; thuộc tính bằng `update-draft --domain ... --tag ...`.

## 6. Đưa vào review, rồi dừng

```bash
dev-cli --kb validate <nháp> --vault <vault>            # sửa đến khi không còn lỗi
dev-cli --kb move-to-review <nháp> --vault <vault>
```

Báo người dùng đường dẫn bản nháp và hai ba dòng nội dung chính. **Dừng.** Xuất bản là việc của người dùng:
`dev-cli --kb publish <nháp> --vault <vault>` in kế hoạch và mã; chỉ chạy `--confirm <mã>` khi tin nhắn của chính
người dùng có mã đó (xem skill `knowledge:review`).

## 7. Đồng bộ vault

Khi người dùng muốn đẩy: agent `obsidian-vault:vault-syncer` (hoặc `dev-workflow:vault-sync` khi đang trong một
task dev-workflow), chạy nền, một lần. Conflict thì người dùng chọn.
Mỗi vault là một repo git riêng: vault không phải vault mặc định thì nêu thư mục vault cho `vault-syncer`
(`--vault`); `dev-workflow:vault-sync` đồng bộ mọi vault.

## Không làm

- Không chạy `onboard knowledge --yes`, `--capture on|off`, `publish`, `reject` khi người dùng chưa nói.
- Không tự tạo thư mục trong `02-Projects/`, không Write / Edit `kb-project.json`, `kb.json`, `Overview.md`.
- Không lấy mã xác nhận từ kết quả lệnh; không giao việc ghi cho subagent.
