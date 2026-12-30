# Quy chuẩn tài liệu của dev-workflow

> Áp dụng cho mọi file trong `<vault>/workflows/dev-workflow/`: `_project.md`, `00-task.md`, `1-report.md`,
> `1-report_summary.md`, `2-plan.md`, `2-plan_summary.md`, `3-log.md`, `4-ticket.md`, `_index.md`. Agent đọc phần cần dùng bằng
> `dev-cli --workflow standards dev-workflow <doc>`: lệnh in mục 1, mục 2 và mục của `<doc>`, không in cả file.
> `dev-cli --workflow check` kiểm phần máy kiểm được; phần còn lại là trách nhiệm của người viết.
> Spec: dev-cli `instructions/WORKFLOWS_INSTRUCTIONS.md`. File này thuộc workflow `dev-workflow` trong agent-resource
> (`workflows/dev-workflow/`); dev-cli chỉ đọc nó.

<!-- standards:common -->
## 1. Ai ghi gì

**Người dùng sửa được mọi tài liệu chữ** (report, plan, ticket, project, mục "Tóm tắt" của task) trực tiếp trong
Obsidian, lúc nào cũng được. Không có khóa: sau khi sửa, **người dùng quyết định việc tiếp theo** (ví dụ: sửa plan
xong thì bảo agent đánh giá lại report). Agent không tự chuyển bước, không tự làm lại tài liệu người dùng vừa sửa.

Mỗi project có một **kho git cục bộ** (ngoài vault, không remote): agent ghi xong thì dev-cli commit đứng tên agent
(agent tự Write / Edit thì gọi `dev-cli --workflow seen --doc <doc>` ngay sau đó); file đổi ngoài dev-cli là người
dùng sửa, dev-cli commit đứng tên người dùng, ghi một dòng `edit` nêu **mục nào** đổi và đánh dấu "chưa xem". Trước
khi làm tiếp, agent chạy `dev-cli --workflow diff --doc <doc> --seen` cho tài liệu `show --brief` báo là đã đổi, đọc
phần diff thay vì đọc lại cả file. Agent ghi vào tài liệu có thay đổi chưa xem thì hook chặn.
Lịch sử từng tài liệu: `dev-cli --workflow history --doc <doc>`.

Phía agent: subagent không ghi file nào trong vault, chúng đọc và trả nội dung (mục 9); cuộc trò chuyện chính
hoặc dev-cli ghi.

| Tài liệu | File | Ai ghi | Cách ghi | Giới hạn |
|---|---|---|---|---|
| project | `_project.md` | dev-cli (frontmatter, khối sinh) + người dùng | `onboard`; người dùng sửa các mục chữ | 8 KB |
| task | `00-task.md` | dev-cli; người dùng sửa "Tóm tắt" | agent dùng lệnh (`summary`, `step`, `log`); khối sinh bị dựng lại sau mỗi lệnh | 16 KB |
| report | `1-report.md` | agent (cuộc trò chuyện chính) + người dùng | Write / Edit hoặc Obsidian, rồi `check` | 60 KB |
| report_summary | `1-report_summary.md` | agent + người dùng | `summary-writer` soạn nháp, cuộc trò chuyện chính kiểm và ghi; làm lại mỗi khi report đổi | 5 KB |
| plan | `2-plan.md` | agent + người dùng | Write / Edit hoặc Obsidian, rồi `check` | 60 KB |
| plan_summary | `2-plan_summary.md` | agent + người dùng | như `report_summary`, làm lại mỗi khi plan đổi | 5 KB |
| log | `3-log.md` | dev-cli (lệnh `log`, hook commit); người dùng thêm dòng tay được | **chỉ ghi nối**, không sửa dòng cũ | 300 ký tự / dòng |
| ticket | `4-ticket.md` | dev-cli ghi bản đầu từ bản agent soạn; sau đó agent + người dùng | `ticket --write` lần đầu và khi người dùng bảo sinh lại (bản cũ được lưu); giữa hai lần thì sửa tự do | 50 KB |
| index | `_index.md` | dev-cli | sinh lại sau mỗi lệnh đổi trạng thái | |

Hook của plugin `dev-workflow` chỉ ràng buộc agent: chặn agent Write / Edit trực tiếp vào `00-task.md`, `3-log.md`,
`_index.md` (để giữ dạng mà dev-cli đọc), và chặn mọi việc ghi vào thư mục workflow khi lệnh đến từ subagent.
Người dùng sửa trong Obsidian không bị gì chặn.

## 2. Quy chuẩn chung

### 2.1. Ngôn ngữ và cách viết

- Tiếng Việt có dấu. Thuật ngữ kỹ thuật giữ nguyên tiếng Anh khi đó là tên thật (`outbox`, `consumer`, tên class,
  tên bảng, tên key cấu hình).
- Câu ngắn, chủ ngữ rõ, thể chủ động. Một ý một dòng. Không mở bài, không kết bài, không nhắc lại đề bài.
- Từ 3 mục trở lên có cùng thuộc tính: dùng bảng, không dùng gạch đầu dòng dài.
- Không dùng emoji, trừ `⚠` trước một cảnh báo thật.
- Viết cho người đọc sau 2 tuần, không có context: tên đủ (service, môi trường, nhánh), không viết "như trên",
  "cái lỗi hôm qua".

### 2.2. Ngày giờ

- Frontmatter và log: ISO, giờ máy, không giây: `2026-12-01`, `2026-12-01T10:30` (log dùng dấu cách:
  `2026-12-01 10:30`).
- Văn xuôi được viết `01/12/2026`. Khoảng thời gian trong log, số liệu: luôn có ngày, không chỉ giờ.

### 2.3. Tên và mã

| Thứ | Dạng | Ví dụ |
|---|---|---|
| Project | `[a-z0-9-]`, tối đa 24 ký tự | `shop` |
| Task gốc | `YYYY-MM-DD-HHMM_0-<slug>` (ngày giờ tạo + `_0`), slug `[a-z0-9-]` không dấu, tối đa 48 ký tự | `2026-12-01-0930_0-sua-loi-gui-trung` |
| Task phát sinh (`new --from`) | ngày giờ của task gốc + `_<n>` (số kế tiếp: `_1`, `_2`…) | `2026-12-01-0930_1-loi-phat-sinh` |
| Yêu cầu (report, tính năng) | `R<n>` | `R2` |
| Câu hỏi phân tích (report, phân tích) | `C<n>` | `C1` |
| Đầu việc (plan §4): nhóm việc, một task Jira, log work trên đó | `V<n>`, không đổi, không dùng lại | `V1` |
| Việc (plan §4, hotfix: report §6.1) | `T<n>`, không đổi, không dùng lại | `T3` |
| Quyết định (plan §9) | `D<n>` | `D2` |
| Câu hỏi chờ người quyết (log `ask`) | `A<n>`, do dev-cli cấp | `A1` |
| Nợ (log `debt`) | `N<n>`, do dev-cli cấp | `N1` |

Task được gọi bằng đúng tên đầy đủ (hoặc `<project>/<task>`), không bằng tiền tố: `2026-12-01-0930-sua` không khớp
`2026-12-01-0930_0-sua-loi-gui-trung`. Task cũ dạng `YYYY-MM-DD-<slug>` (không giờ) hay `YYYY-MM-DD-HHMM-<slug>`
(không `_0`) giữ nguyên tên.

### 2.4. Bằng chứng và tham chiếu

| Thứ | Cách viết | Ví dụ |
|---|---|---|
| Code | `repo:đường/dẫn:dòng` | `shop-api:src/main/java/.../OrderService.java:142` |
| Commit | `repo@hash7` | `shop-api@a1b2c3d` |
| PR | `repo#số` | `shop-api#64` |
| Jira | key | `APP-123` |
| Log ứng dụng | `log(service, môi trường, từ–đến, "mẫu")` | `log(shop-worker, uat, 2026-12-01 09:00–10:00, "duplicate key")` |
| Số liệu | giá trị, thời điểm đo, nguồn | `412 bản ghi trùng (đếm 2026-12-01 10:05, câu đọc trong assets/dem-trung.sql)` |
| Ghi chú vault | wikilink đường dẫn đầy đủ, kèm mục | `[[code-changes/shop-api/20261201-0930-release~staging#Database]]` |
| File trong task | wikilink đường dẫn đầy đủ | `[[dev-workflow/shop/2026-12-01-sua-loi-gui-trung/2-plan#4. Việc]]` |

- Mỗi kết luận trong report gắn **(F)** (sự thật, có bằng chứng ngay sau) hoặc **(S)** (suy luận). Không có
  bằng chứng thì là (S), kể cả khi chắc.
- Không chép lại nội dung đã có ở chỗ khác (báo cáo code-changes, report, plan): link tới.
- Hash, nhánh, PR lấy từ `dev-cli --workflow show` / `ticket --facts`, không gõ tay.

### 2.5. Dữ liệu nhạy cảm

Vault được sync lên git. **Không bao giờ ghi**:
- token, mật khẩu, khóa riêng, cookie, chuỗi kết nối có mật khẩu, URL có `user:password`;
- dữ liệu khách: số điện thoại, số giấy tờ, số tài khoản, mã voucher, tên khách. Dùng số đếm, hoặc che
  (`09xx…123`), hoặc mã nội bộ không nhận diện được người;
- nội dung file `.env`, giá trị secret trong cấu hình: thay bằng `<secret>`.

Host nội bộ: chỉ ghi khi cần cho việc upcode và chỉ ở ticket; nêu tên service hoặc tên môi trường thay vì URL
khi được. `check` chặn mẫu dạng bí mật (khối `no_secrets`, cùng bộ lọc với dev-cli telegram và ledger).

### 2.6. Độ dài và file đính kèm

- Theo giới hạn ở mục 1. Vượt thì `check` cảnh báo; cách giảm: link thay vì chép, đưa phần dài vào `assets/`.
- `assets/` trong thư mục task: `.sql` (câu lệnh cho DBA, câu đọc), `.json`, `.csv`, log dài đã che, ảnh. Tên file
  `<chủ-đề>.<đuôi>`, không dấu. Văn bản chỉ link: `[[dev-workflow/shop/<task>/assets/dem-trung.sql]]`.

### 2.7. Mục và khối

- **Không đổi tên, không đổi thứ tự, không xoá mục bắt buộc** (tiêu đề `##` của template): dev-cli đọc file theo
  tiêu đề. Thêm mục con (`###`) thì được.
- Mục không áp dụng: giữ tiêu đề, ghi `Không áp dụng: <lý do>`.
- Gợi ý `<!-- hd: ... -->`: hướng dẫn của template. Viết xong mục nào thì **xoá gợi ý của mục đó**. Còn gợi ý thì
  `check` coi mục là chưa viết.
- Khối sinh `<!-- workflow:<tên> -->` … `<!-- /workflow:<tên> -->`: của dev-cli, sửa tay sẽ bị ghi đè.
- Dòng bảng mẫu chỉ có mã (`| T1 | | | |`) mà các ô khác trống: `check` coi là chưa viết.

### 2.8. Markdown

- Bảng dạng pipe; wikilink có alias trong bảng phải viết `\|`.
- Khối code luôn có ngôn ngữ (`bash`, `sql`, `yaml`, `json`, `mermaid`).
- Checklist `- [ ]` / `- [x]` cho việc người phải làm (ticket, nợ).
- Không HTML ngoài comment. Không frontmatter lồng nhau (Obsidian chỉ hiểu thuộc tính phẳng).

<!-- /standards:common -->

<!-- standards:project -->
## 3. `_project.md`: hồ sơ project

**Mục đích:** những gì mọi task của project cần biết mà không suy ra được từ code: repo nào thuộc project, quy ước
git, cách upcode, điều cấm riêng. Đây là chỗ thay cho mục "Quy ước khi làm tiếp" mà trước đây mỗi file context tự
chép lại.

**Frontmatter** (dev-cli ghi lúc `onboard`, sửa bằng `onboard` lại):

| Khóa | Kiểu | Ý nghĩa |
|---|---|---|
| `workflow`, `project`, `name` | chữ | |
| `repos` | danh sách | tên repo (thư mục), đường dẫn máy nằm ở `~/.dev-cli/workflows/projects.json` |
| `jira_site`, `jira_project` | chữ | trang và project Jira mặc định cho `create-task` |
| `environments` | danh sách | thứ tự môi trường, mặc định `[staging, uat, production]` |
| `ticket_stages` | danh sách | các chặng ticket phải có, mặc định `[uat, production]` |
| `onboarded`, `updated` | ngày | |

**Mục:** Repo (khối sinh: nhánh gốc, ngày knowledge của ledger) · Quy ước git · Cấu hình và upcode · Không làm ·
Ghi chú.

**Quy tắc:**
- "Quy ước git" lấy từ ledger knowledge (mục Conventions) và `git log`, **người dùng xác nhận** trước khi ghi.
- Không ghi đường dẫn máy, token, URL có mật khẩu. Đường dẫn repo trên máy nằm ở `projects.json`.
- "Ghi chú" là của người dùng; agent chỉ thêm khi được bảo.

<!-- /standards:project -->

<!-- standards:task -->
## 4. `00-task.md`: trạng thái

**Mục đích:** một màn hình cho biết task đang ở đâu, cần gì tiếp. Resume chỉ cần file này (qua
`show --brief`), không cần đọc report hay plan.

**Frontmatter** (dev-cli ghi; người dùng sửa thì lần `refresh` sau đọc lại giá trị mới):

| Khóa | Giá trị |
|---|---|
| `workflow`, `project`, `task`, `type`, `title` | cố định từ lúc `new` |
| `status` | bước hiện tại: `report` / `plan` / `code` / `ticket` / `done` / `dropped` |
| `repos`, `jira` | danh sách, thêm bằng `--workflow repo add` / khi tạo task Jira |
| `from` | task gốc (task tạo từ một bản phân tích) |
| `report_done`, `plan_done`, `code_done`, `ticket_done` | thời điểm chuyển khỏi bước đó (người dùng bảo chuyển) |
| `env_staging`, `env_uat`, `env_production` | thời điểm deploy gần nhất lên môi trường, từ log `deploy` |
| `created`, `updated` | |

**Mục:** liên kết (khối sinh) · Tóm tắt · Trạng thái · Repo và nhánh · Tiến độ · Cần quyết · Nợ · Gần đây.
Mọi mục trừ "Tóm tắt" là khối sinh, dựng lại từ frontmatter và `3-log.md` sau mỗi lệnh.

**Quy tắc:**
- "Tóm tắt" 2–4 dòng: việc gì, vì sao, kết quả mong muốn. Không chép report. Agent đặt bằng
  `dev-cli --workflow summary --text -` (stdin); người dùng sửa thẳng trong Obsidian.
- Agent đổi bước, thêm câu hỏi, thêm nợ bằng lệnh (`step`, `log --kind ask`, `log --kind debt`), không sửa file.
- Mục Trạng thái có cột "Tài liệu sửa gần nhất": file và mục người dùng sửa so với commit cuối trong kho git của
  project, chưa được agent xem. dev-cli ghi một dòng `edit` vào log khi phát hiện; agent xem bằng `diff`, rồi
  `--seen` xoá dấu "chưa xem".

<!-- /standards:task -->

<!-- standards:report -->
## 5. `1-report.md`: báo cáo

**Mục đích:** hiểu đúng vấn đề trước khi làm: yêu cầu (tính năng), hiện tượng và nguyên nhân (lỗi, hotfix), câu
trả lời (phân tích). Plan dựa trên report; reviewer đọc report để hiểu vì sao code đổi.

**Mục bắt buộc theo loại:**

| § | Tính năng | Lỗi | Hotfix | Phân tích |
|---|---|---|---|---|
| 1 | Tóm tắt | Tóm tắt | Tóm tắt | Tóm tắt |
| 2 | Bối cảnh và phạm vi | như trái | như trái | như trái |
| 3 | Yêu cầu (bảng R) | Hiện tượng | Hiện tượng | Câu hỏi cần trả lời (bảng C) |
| 4 | Luồng hiện tại | Luồng hiện tại | Luồng hiện tại | Luồng hiện tại |
| 5 | Phân tích | Nguyên nhân | Nguyên nhân | Phát hiện |
| 6 | Hướng xử lý đề xuất | Hướng xử lý đề xuất | Hướng xử lý + **6.1 Kế hoạch ngắn** (bảng T) | Kết luận và việc tiếp theo |
| 7 | Câu hỏi mở | như trái | như trái | như trái |
| 8 | Nguồn | như trái | như trái | như trái |

**Quy tắc:**
- Viết "Tóm tắt" sau cùng.
- §3 lỗi / hotfix: tái hiện được thì ghi các bước; không tái hiện được thì nói rõ và đưa bằng chứng từ log, số
  liệu. Ghi ảnh hưởng bằng số (bao nhiêu khách, giao dịch, bản ghi), không bằng tính từ.
- §4: chỉ phần luồng liên quan; mỗi bước có tham chiếu code. Từ 4 bên trở lên thì vẽ `mermaid` sequence.
- §5: mỗi kết luận một dòng, gắn (F) / (S). Lỗi: nguyên nhân gốc, không dừng ở triệu chứng; thêm một dòng
  "vì sao không bị bắt sớm hơn" (test, review, giám sát).
- §6: 1–3 phương án, mỗi phương án: làm gì, ưu, nhược, rủi ro, cỡ (S / M / L). Nêu phương án khuyến nghị. Hotfix:
  bảng 6.1 là plan (ID T, repo, việc, estimate, kiểm, hoàn tác).
- Report là bản thiết kế của task. Điều làm rõ được với người dùng trước khi viết (kể cả bằng skill
  `coding:brainstorming`, `coding:systematic-debugging` khi plugin `coding` đã cài) nằm ở đây: điều họ muốn và vì
  sao ở §3, nguyên nhân gốc ở §5, các phương án đã cân nhắc và phương án họ chọn ở §6. Không có file thiết kế
  riêng trong repo.
- §6 phân tích: trả lời ngắn từng C kèm độ chắc (cao / vừa / thấp); việc tiếp theo ghi loại để mở task mới bằng
  `new --from`.
- §7: mỗi câu hỏi cũng ghi bằng `log --kind ask` (để hiện ở 00-task); trả lời rồi thì `log --kind answer`.
- §8: liệt kê cả nguồn **không** đọc được và lý do.
- Phát hiện mới khi đã sang bước sau: thêm vào §5 với ngày (`(thêm 03/12)`), ghi `log --kind finding`.
- Người dùng yêu cầu "đánh giá lại report" (thường sau khi sửa plan): đọc `diff` của plan (phần người dùng vừa sửa)
  và log, sửa những chỗ report không còn đúng, ghi ngày ở chỗ sửa, báo lại người dùng đã đổi gì; không tự sửa plan
  theo.

**`check` kiểm:** đủ mục theo loại, không còn gợi ý `hd:`, bảng R / C / T có ít nhất một dòng đã điền, §5 có ít
nhất một (F), không có mẫu bí mật, cỡ file.

<!-- /standards:report -->

<!-- standards:report_summary -->
## 5a. `1-report_summary.md`: tóm tắt report

**Mục đích:** người dùng kiểm nhanh report có đúng ý không mà chưa cần mở bản đầy đủ. Mọi loại task đều có.

**Mục bắt buộc:** Kết luận · mục thứ hai theo loại (tính năng: Cần làm gì; lỗi, hotfix: Lỗi gì, vì sao; phân tích: Đã
tìm ra gì) · Hướng đề xuất · Cần bạn kiểm.

**Quy tắc:**
- Tối đa khoảng 20 dòng nội dung, đọc xong trong một phút. **Mỗi dòng một ý, tối đa khoảng 25 từ**; không nối nhiều
  ý bằng `;`, không liệt kê dài trong ngoặc. Viết như kể cho người chưa đọc bản đầy đủ: nói việc và kết quả bằng từ
  thường dùng; tên class, bảng, key cấu hình, mã lỗi chỉ nêu khi người dùng phải nhận ra nó để kiểm. Không bảng,
  không khối code, không sơ đồ. Chi tiết bị bỏ đã có ở bản đầy đủ.
- Chỉ nói điều report có; số liệu và mã khớp với report. Điều report ghi (S) thì ghi "(chưa chắc)".
- "Cần bạn kiểm": câu hỏi đang chờ (`A<n>`), chỗ dễ sai nhất, chỗ chỉ suy luận; mỗi dòng một điều, ghi mục của
  report để mở ra xem. Nhiều hơn 5 thì chọn những điều chặn việc hay tốn kém nhất nếu sai, dòng cuối ghi "Còn <n>
  câu hỏi khác: mục Cần quyết của 00-task". Không có thì ghi "Không có".
- Hotfix: "Hướng đề xuất" nêu luôn các việc của kế hoạch ngắn (§6.1) và tổng estimate.
- Report đổi nội dung thì làm lại bản này trong cùng lượt. Người dùng sửa report trong Obsidian: bản này cũ cho tới
  lượt làm việc kế tiếp của agent. Khi hai bản khác nhau, **report đúng**.
- Là bản để người đọc: agent không dùng nó thay report khi viết plan, code hay ticket.

**`check` kiểm:** đủ mục theo loại, không còn gợi ý, không có mẫu bí mật, cỡ file.

<!-- /standards:report_summary -->

<!-- standards:plan -->
## 6. `2-plan.md`: kế hoạch

**Mục đích:** cách làm người dùng đã đồng ý. Code làm theo plan; ticket và Jira lấy việc từ plan.

**Mục bắt buộc:** 1 Mục tiêu và tiêu chí xong · 2 Phạm vi · 3 Giải pháp · 4 Việc · 5 Thứ tự và nhánh · 6 Thay đổi
ngoài code · 7 Kiểm thử · 8 Rủi ro và hoàn tác · 9 Quyết định · 10 Thay đổi kế hoạch.

**Quy tắc:**
- Plan **không chứa tiến độ hay nhật ký**: tiến độ nằm ở `00-task.md` (dựng từ log), nhật ký ở `3-log.md`. Nhờ
  vậy plan không phình và chỉ đổi khi cách làm đổi. Ngoại lệ duy nhất: dấu `✅` ở cột ID của §4 (`✅ T3`, `✅ V1`)
  do dev-cli tự đặt theo log mỗi khi `log --kind start|done|drop --item`, để người dùng mở plan là thấy việc nào
  đã xong; không ghi tay dấu này.
- §1 tiêu chí xong đo được (test nào, số liệu nào, môi trường nào).
- §4 Việc: hai bảng.
  - **Đầu việc** `V<n>`: gom các việc chung một mục đích (một tính năng, một màn hình, một luồng) thành một đầu
    việc lớn. Mỗi đầu việc là một task Jira, người dùng log work trên đó cho gọn. Estimate = tổng các việc của nó;
    cột "Gồm" liệt kê các `T`.
  - **Việc** `T<n>`: mỗi dòng một việc làm được trong ≤ 2 ngày, cột "Đầu việc" ghi `V` chứa nó. Commit, log
    `done` và Tiến độ đi theo `T`.
  - Estimate `2h`, `1d` (8 giờ một ngày, cùng cách hiểu với jira-work). ID không đổi, không dùng lại; bỏ thì
    `~~T3~~` và ghi lý do ở §10. Cột Jira điền khi đã tạo task (jira-work:create-task), thường chỉ ở dòng `V`;
    dev-cli đọc bảng này để dựng Tiến độ. Plan cũ chỉ có một bảng `T` vẫn hợp lệ.
  - **Khối việc** (tuỳ chọn), sau hai bảng: `### Task T<n>: <tên>`, một khối cho mỗi việc mà một dòng trong bảng
    chưa đủ để người khác làm được. Khối ghi file sẽ tạo hoặc sửa, các bước đánh số, lệnh kiểm và kết quả mong
    đợi. Chữ `Task` và ID viết đúng như vậy (skill `coding:executing-plans`,
    `coding:subagent-driven-development` tìm việc theo tiêu đề này), ID trùng với bảng `T`. Trong khối dùng chữ
    đậm hoặc `####`, không dùng ô đánh dấu (`- [ ]`): tiến độ không nằm trong plan. Việc bỏ (`~~T3~~`): xoá
    khối của nó. `check` không kiểm các khối này.
- §5 nhánh theo quy ước trong `_project.md`; nêu nhánh gốc của từng repo.
- §6: mỗi thay đổi cấu hình, database, Kafka, API một dòng, có cột tương thích ngược. Không có thì ghi "Không" ở
  từng loại. Ticket dựa vào mục này để không quên bước upcode.
- §7: lệnh chạy test của từng repo; kịch bản kiểm trên staging kèm kết quả mong đợi.
- §8: mỗi rủi ro có cách hoàn tác cụ thể.
- §9: quyết định đã chốt (D, ai chốt, ngày). Câu hỏi chưa chốt để ở log (`ask`).
- §10: chỉ thêm. Agent đổi hướng plan thì thêm một dòng `- vN · ngày · đổi gì · vì sao`. Người dùng sửa trong
  Obsidian thì ghi nếu muốn; dev-cli vẫn ghi dòng `edit` vào log.
- Người dùng yêu cầu "đánh giá lại plan" (thường sau khi sửa report, hoặc khi code thực tế khác plan): đọc `diff`
  của report và log, đề xuất chỗ sửa, sửa khi người dùng đồng ý.
- Người dùng sửa bảng §4: `diff` in thay đổi theo ID (`T3 estimate 1d → 2d`, `thêm T5`, `bỏ T2`); việc đã tạo Jira
  mà đổi estimate hay bị bỏ thì nhắc người dùng (Jira không tự đổi theo).

**`check` kiểm:** đủ 10 mục, không còn gợi ý, bảng §4 có ít nhất một dòng đủ ID / repo / việc / estimate, ID
không trùng, estimate đúng dạng, có đầu việc `V` thì mỗi `T` còn sống thuộc một `V` có thật và mỗi `V` có ít
nhất một `T`, repo trong §4 có trong `repos` của task, §10 có dòng của phiên bản hiện tại,
không có mẫu bí mật, cỡ file.

<!-- /standards:plan -->

<!-- standards:plan_summary -->
## 6a. `2-plan_summary.md`: tóm tắt plan

**Mục đích:** người dùng kiểm nhanh sẽ làm gì, mất bao lâu, cần chú ý gì, trước khi bảo sang code. Chỉ có ở loại có
plan (tính năng, lỗi).

**Mục bắt buộc:** Mục tiêu · Sẽ làm gì · Cần chú ý · Cần bạn kiểm.

**Quy tắc:**
- Tối đa khoảng 20 dòng nội dung, đọc xong trong một phút. **Mỗi dòng một ý, tối đa khoảng 25 từ**; không nối nhiều
  ý bằng `;`, không liệt kê dài trong ngoặc. Viết như kể cho người chưa đọc bản đầy đủ: nói việc và kết quả bằng từ
  thường dùng; tên class, bảng, key cấu hình, mã lỗi chỉ nêu khi người dùng phải nhận ra nó để kiểm. Không bảng,
  không khối code, không sơ đồ. Chi tiết bị bỏ đã có ở bản đầy đủ.
- Chỉ nói điều plan có; mã, repo, estimate khớp với plan §4.
- "Sẽ làm gì": mỗi đầu việc `V` một dòng kèm repo và estimate, dòng cuối là tổng; không liệt kê từng `T`. Plan cũ
  không có `V` thì gom các `T` thành 2–5 dòng theo mục đích, mở đầu bằng dải mã (`T1–T6`).
- Tổng estimate: cộng mọi việc còn trong plan, kể cả việc đã xong, trừ việc đã gạch (`~~T3~~`); 8 giờ là một ngày.
- "Cần chú ý": thay đổi ngoài code (§6; không có thì nói rõ là không có), một hoặc hai rủi ro
  lớn nhất kèm cách hoàn tác (§8): ưu tiên điều không hoàn tác được, rồi tới điều làm mất dữ liệu hay dừng dịch vụ.
- "Cần bạn kiểm": câu hỏi đang chờ (`A<n>`), quyết định nên xem lại, giả định chưa chắc; mỗi dòng một điều, ghi mục
  của plan. Nhiều hơn 5 thì chọn những điều chặn việc hay tốn kém nhất nếu sai, dòng cuối ghi "Còn <n> câu hỏi
  khác: mục Cần quyết của 00-task". Không có thì ghi "Không có".
- Không ghi tiến độ. Plan đổi nội dung thì làm lại bản này trong cùng lượt (dấu `✅` do dev-cli đặt thì không cần).
  Khi hai bản khác nhau, **plan đúng**; agent không dùng bản này thay plan khi code hay làm ticket.

**`check` kiểm:** đủ mục, không còn gợi ý, không có mẫu bí mật, cỡ file.

<!-- /standards:plan_summary -->

<!-- standards:log -->
## 7. `3-log.md`: nhật ký

**Mục đích:** mọi sự kiện của task theo thời gian, một nguồn sự thật để dựng `00-task.md`, ticket và log work.
Resume đọc 20 dòng cuối.

**Dạng dòng** (dev-cli ghi, không ai viết tay):

```text
- YYYY-MM-DD HH:MM · <loại> · <trường 1> · <trường 2> … [#tag …]
```

| Loại | Trường | Ai ghi | Ví dụ |
|---|---|---|---|
| `step` | bước cũ → bước mới · ghi chú | dev-cli (`step`) | `step · plan → code · người dùng bảo làm code` |
| `edit` | tài liệu · các mục đổi (+/− dòng) · người dùng sửa / từ máy khác | dev-cli (`refresh`), một dòng mỗi lần đổi | `edit · plan · §4 Việc (+2 −1), §8 Rủi ro và hoàn tác (+1) · người dùng sửa` |
| `branch` | repo · nhánh · từ nhánh gốc | `log --kind branch` | `branch · shop-api · feat/gui-trung · từ origin/staging` |
| `commit` | repo@hash · nhánh · [T] · tiêu đề | hook / `log --sync` | `commit · shop-api@a1b2c3d · feat/gui-trung · [T2] · chặn gửi trùng` |
| `test` | repo · pass/fail · lệnh hoặc tóm tắt | chính | `test · shop-api · pass · ./mvnw test (212 test)` |
| `review` | repo · blocker: yes/no · nguồn | chính | `review · shop-api · blocker: no · code-review:review-pr` |
| `pr` | repo#số · nhánh → đích · trạng thái | chính | `pr · shop-api#64 · feat/gui-trung → staging · mở` |
| `deploy` | repo · môi trường · phiên bản/commit | chính | `deploy · shop-api · staging · a1b2c3d` |
| `start` / `done` / `drop` | [T] · ghi chú | chính | `done · [T2] · đã test staging` |
| `note` | nội dung | chính | `note · DBA hẹn chạy index sáng 03/12` |
| `finding` | nội dung · bằng chứng | chính | `finding · consumer ack trước khi ghi · shop-worker:…/Listener.java:88 #ack-before-write` |
| `decision` | D · nội dung · ai chốt | chính | `decision · D3 · dùng khóa Redis thay ShedLock · người dùng` |
| `ask` / `answer` | A · nội dung | dev-cli cấp A / chính | `ask · A1 · tạo index trước hay sau deploy?` |
| `debt` / `debt-done` | N · nội dung · hạn | dev-cli cấp N / chính | `debt · N1 · bổ sung test · hạn 2026-12-03 10:30` |
| `cmd` | môi trường · lệnh đã chạy trên môi trường dùng chung (đã che) | chính | `cmd · uat · restart shop-worker` |
| `jira` | key · hành động | chính | `jira · APP-130 · tạo từ T2` |
| `sync` | nguồn · số dòng thêm | dev-cli | `sync · git · thêm 2 commit` |

**Quy tắc:**
- Một sự kiện một dòng, tối đa 300 ký tự; dài hơn thì đưa vào `assets/` và link.
- **Không sửa, không xoá dòng cũ** (cả agent lẫn người dùng). Ghi sai thì thêm dòng `note · sửa dòng 2026-12-01 10:30: …`.
- Commit nhắc việc nào thì để `[T<n>]` trong commit message hoặc trong `log --item`; dev-cli dùng nó để dựng Tiến
  độ.
- `#tag` dùng lại tag của ledger khi cùng loại bài học (dev-cli gợi ý `ledger add` khi gặp `finding` có tag).
- Không ghi bí mật hay dữ liệu khách (mục 2.5), kể cả trong `cmd`.

**`check` kiểm:** mọi dòng đúng dạng, loại có trong danh sách, thời gian không lùi, không trùng hash commit, không
có mẫu bí mật. Dòng người dùng thêm tay cũng phải đúng dạng; dòng sai dạng được báo, không bị xoá.

<!-- /standards:log -->

<!-- standards:ticket -->
## 8. `4-ticket.md`: hướng dẫn upcode

**Mục đích:** người upcode (có thể không phải mình) làm theo từng bước mà không cần hỏi lại: nhánh / PR, cấu hình,
database, thứ tự deploy, kiểm sau deploy, hoàn tác, cho từng chặng.

**Mục bắt buộc:** 1 Tóm tắt thay đổi · 2 Phạm vi · một mục **Chặng `<nguồn>` → `<đích>`** cho mỗi chặng trong
`ticket_stages` của project (mỗi chặng có 7 mục con: Điều kiện trước · Nhánh và PR · Cấu hình · Database · Thứ tự
deploy · Kiểm sau deploy · Hoàn tác) · Ghi chú của người · Nguồn.

**Cách sinh:**
1. `dev-cli --workflow ticket --facts --out <tmp>`: repo, nhánh, commit (từ git), PR, deploy, việc của plan, file
   cấu hình / migration đổi, báo cáo code-changes mới nhất của từng repo trong vault.
2. Agent `ticket-writer` đọc facts, plan §6, báo cáo code-changes, kết quả app-config-review; trả bản ticket.
3. Cuộc trò chuyện chính xem lại, rồi `dev-cli --workflow ticket --write <file>`: kiểm, giữ "Ghi chú của người"
   của bản cũ, ghi nguyên tử, commit vào kho git của project (bản cũ nằm trong lịch sử), thêm dòng log.
4. Sau đó người dùng (và agent) sửa thẳng file. Chỉ sinh lại (bước 1–3) khi người dùng yêu cầu, ví dụ sau khi có
   commit mới; yêu cầu "đối chiếu ticket" thì agent sửa từng chỗ lệch, không sinh lại cả file.

**Quy tắc:**
- §1 bằng lời nghiệp vụ, không tên class: BA và Test đọc được.
- §2 lấy từ facts, không gõ tay hash.
- Cấu hình: khối copy được theo service, secret là `<secret>`; uat và production **chỉ đề xuất** (người có quyền
  commit), trừ khi `_project.md` nói khác.
- Database: nội dung câu lệnh nằm trong `assets/*.sql`; ticket ghi thứ tự, người chạy (DBA), thời gian, câu đọc
  để kiểm trước và sau. Không có câu ghi nào được agent chạy (rule db-write-safety).
- Thứ tự deploy: cấu hình và database trước code; bên nhận (consumer) trước bên gửi khi đổi message; migration
  tương thích ngược trước code; nêu điểm dừng nếu một bước lỗi.
- Kiểm sau deploy: cụ thể, làm ngay được (mẫu log cần thấy và không được thấy, số liệu, câu đọc, thao tác thử),
  có người kiểm.
- Hoàn tác: cho từng bước, kèm cái mất khi hoàn tác (dữ liệu đã ghi, message đã gửi).
- Mọi thay đổi ở plan §6 phải xuất hiện trong ít nhất một chặng; thiếu thì `check` chặn.
- Không viết điều không có trong facts, plan hay báo cáo: chưa rõ thì ghi `⚠ cần xác nhận: …` và `log --kind ask`.

**`check` kiểm:** đủ mục và đủ chặng, không còn gợi ý, mỗi repo trong facts có dòng ở §2, mỗi dòng plan §6 được
nhắc, không có mẫu bí mật, ticket mới hơn commit cuối.

<!-- /standards:ticket -->

<!-- standards:handback -->
## 9. Subagent trả kết quả

Mọi subagent dùng trong dev-workflow (của plugin hay mượn từ plugin khác qua prompt) trả về đúng khung sau, để cuộc
trò chuyện chính ghi log giống nhau và biết ngay việc nào cần người:

```text
STATUS: done | partial | blocked
FILES: <file đã đọc chính, file nháp đã ghi trong thư mục tạm, hoặc "none">
HUMAN: <câu hỏi cần người dùng quyết, mỗi câu một dòng, hoặc "none">
---
<nội dung theo đúng mục được yêu cầu, theo quy chuẩn của tài liệu đó>
```

- `partial` / `blocked`: nói thiếu gì, vì sao.
- Mỗi dòng `HUMAN` thành một `log --kind ask`.
- Nội dung không có lời dẫn ("Dưới đây là…"), không lặp lại đề bài.

<!-- /standards:handback -->

<!-- standards:gates -->
## 10. Trước khi chuyển bước

Chuyển bước là **quyết định của người dùng** ("xong report, làm plan đi", "chuyển sang code", bấm "Chuyển bước"
trên trang Workflows). Agent chỉ đề xuất. Khi người dùng bảo chuyển, agent chạy `dev-cli --workflow step next`:
dev-cli chạy các check của bước, in cảnh báo, rồi chuyển. Chỉ một điều chặn: **mẫu bí mật** trong tài liệu.

| Bước | Người viết tự kiểm trước | dev-cli cảnh báo |
|---|---|---|
| report | §1 viết sau cùng; (F)/(S) đủ; câu hỏi mở đã ghi `ask`; `1-report_summary.md` khớp report | mục thiếu, còn gợi ý; hotfix: bảng T trống; còn `ask` chưa trả lời |
| plan | §4 đủ estimate; §6 đủ 4 loại; §7 có lệnh test; `2-plan_summary.md` khớp plan | mục thiếu, bảng T lỗi, còn `ask` |
| code | test pass sau commit cuối; review không blocker; PR đã mở | commit chưa sync vào log, review có blocker, thiếu nhánh / PR / test, việc chưa `done` |
| ticket | đã lên production; kiểm sau deploy đã tích | ticket cũ hơn commit cuối, mục thiếu, chưa có `deploy · production`, nợ chưa xong |

Agent đọc cảnh báo cho người dùng trước khi chuyển; người dùng vẫn bảo chuyển thì chuyển.

<!-- /standards:gates -->
