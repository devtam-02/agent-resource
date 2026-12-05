---
name: sync
description: >
  Sync the user's Obsidian vault to its git remote: first pull the remote's new commits (checked
  beforehand without touching any file; when the remote and this machine changed the same lines nothing
  is done and the user chooses, per file, keep both / keep this machine's / take the remote's / later),
  then ask the running Obsidian app to run the Git Vault Sync plugin (command git-vault-sync:sync, or
  OBSIDIAN_SYNC_COMMAND) and wait until the changes are committed and pushed; or show the vault's git
  state (pending changes, ahead/behind, merge conflicts). Never pushes itself. Use when the user says "đồng
  bộ obsidian", "sync vault", "đẩy ghi chú lên git", "kéo vault về", "vault đã push chưa", "git vault
  sync", "obsidian có conflict không", "giải quyết conflict vault".
argument-hint: "[status | pull | resolve] [--no-wait] [--timeout 90]"
effort: low
---

# Đồng bộ vault Obsidian (Git Vault Sync)

```bash
V="${CLAUDE_PLUGIN_ROOT}/scripts/vault.py"   # không có biến: find ~/.claude/plugins -path '*obsidian-vault*/scripts/vault.py' | head -1
python3 "$V" status                 # chỉ xem: thay đổi chưa commit, chưa đẩy/chưa kéo, conflict
python3 "$V" pull --check           # chỉ xem: remote có gì mới, kéo về có conflict không (fetch, không đổi file)
python3 "$V" pull                   # kéo remote về (không conflict thì mới kéo)
python3 "$V" sync [--timeout 90]    # kéo remote về trước, rồi chạy plugin, chờ commit + push
python3 "$V" sync --no-wait         # như trên nhưng không chờ commit + push
python3 "$V" resolve --keep both|local|remote [--set <file>=local ...]   # chỉ theo lựa chọn của người dùng
python3 "$V" doctor                 # cấu hình, CLI, plugin có bật không
```

**Nhiều vault.** Mỗi vault là gốc repo git của chính nó. `status`, `pull`, `sync`, `resolve` làm với vault của
`OBSIDIAN_VAULT`; vault khác thì thêm `--vault <thư mục vault>` (ví dụ vault cá nhân), mỗi lần chạy một vault.
Người dùng nói "đồng bộ cả hai vault": chạy lần lượt từng vault, báo một dòng cho mỗi vault.

**Vault không phải gốc repo của nó** (`.git` nằm ở thư mục cha): `sync` không gọi plugin, exit 5. Plugin cần
`.git` ngay trong vault; không có thì nó tự tạo một kho git mới ở đó và đẩy trùng toàn bộ vault lên remote. Nói
với người dùng: nên cho mỗi vault một repo riêng (`dev-cli --workflow doctor knowledge` báo trường hợp này).

`sync` làm theo thứ tự:
1. **Kéo về trước.** Fetch remote. Remote có commit mới thì tính trước, không đổi file nào (`git merge-tree`
   của trạng thái trên máy, kể cả thay đổi chưa commit, với remote), xem kéo về có conflict không.
   - Không conflict: kéo về (`pull --rebase --autostash`).
   - Có conflict: dừng, exit 7, in danh sách file và các lựa chọn. Chưa đổi gì.
2. **Commit và đẩy.** Gọi `obsidian command id=git-vault-sync:sync vault=<tên vault>` (Obsidian CLI, app phải
   đang mở), rồi chờ tới khi các thay đổi (trừ `excludePaths` của plugin, như `workspace.json`) được commit và
   đẩy lên remote. Chờ tối đa `OBSIDIAN_SYNC_TIMEOUT` giây (mặc định 90). Lệnh có thể mất tới vài chục
giây: chạy nền (`run_in_background`) hoặc giao cho subagent `obsidian-vault:vault-syncer` khi còn việc
khác.

| Mã | Nghĩa | Nói với người dùng |
|---|---|---|
| 0 | `synced: ...` đã commit và đẩy; `started: ...` đã chạy, không chờ | kết quả một dòng |
| 3 | chưa cấu hình `OBSIDIAN_VAULT` | thêm vào `~/.dev-cli/.env` |
| 5 | Obsidian chưa mở, không có CLI, hoặc vault không phải gốc repo của nó | ghi chú đã nằm trong vault; mở Obsidian (plugin bật sync on startup thì tự đồng bộ) hoặc bật CLI ở Settings > General |
| 6 | đã chạy nhưng chưa commit/đẩy kịp, hoặc không fetch được remote | xem thông báo của Git Vault Sync trong Obsidian (lỗi mạng, token hết hạn); không chạy lại liên tục |
| 7 | kéo về sẽ conflict (chưa đổi gì), hoặc vault đang có conflict | làm theo mục Conflict bên dưới: người dùng chọn |

## Conflict: người dùng quyết

Khi exit 7, không tự chọn, không tự sửa file. Cách làm:

1. **Cho người dùng thấy.** Liệt kê các file mà script in ra, kèm phía nào đổi gì. Muốn xem nội dung thì
   chạy `git -C <vault> diff HEAD...@{u} -- <file>` (thay đổi ở remote) và `git -C <vault> diff -- <file>`
   (thay đổi trên máy). Chỉ đọc.
2. **Hỏi bằng AskUserQuestion**, một câu cho tất cả file (thêm một câu cho từng file khi người dùng muốn chọn
   riêng). Bốn lựa chọn đúng như script in ra:
   - **Giữ cả hai** (`both`): gộp nội dung hai phía vào cùng ghi chú, không mất dòng nào. Bạn nên xem lại
     ghi chú sau khi gộp. Đây là lựa chọn nên đề xuất cho ghi chú `.md`. File trong `.obsidian/` luôn lấy
     bản trên máy. File nhị phân: giữ bản trên máy, bản remote lưu cạnh thành `<tên> (remote).<đuôi>`.
   - **Giữ bản trên máy này** (`local`): bản remote của các file đó được lưu vào thư mục backup
     (`OBSIDIAN_BACKUP_DIR`).
   - **Lấy bản remote** (`remote`): bản trên máy của các file đó được lưu vào thư mục backup.
   - **Để sau** (`later`): không làm gì. Người dùng tự giải quyết trong Obsidian (Git Vault Sync: review),
     hoặc gọi lại skill này sau. Thay đổi vẫn còn trong vault, chưa đẩy lên.
3. **Áp dụng đúng lựa chọn**, chỉ sau câu trả lời của người dùng:
   `python3 "$V" resolve --keep <cách chung> [--set <file>=<cách riêng> ...]`. Lệnh này:
   - commit các thay đổi trên máy;
   - gộp remote vào theo lựa chọn;
   - commit lần gộp;
   - **không đẩy lên**.
4. Chạy lại `python3 "$V" sync` để plugin đẩy lên. Báo lại kết quả và chỗ lưu các bản backup.

Người dùng muốn gộp từng đoạn theo ý mình: đọc cả hai phía, viết bản gộp, đưa người dùng xem. Họ đồng ý thì
chạy `resolve --keep local`, ghi bản gộp vào ghi chú, rồi chạy `sync`. Không `push --force`, không
`reset --hard`, không xóa ghi chú để thoát conflict. Vault đang dở rebase (`resolve` báo): hỏi người dùng có
hủy rebase đó không (`git -C <vault> rebase --abort`), chỉ làm khi họ đồng ý.

## Không làm

- Không tự đồng bộ khi người dùng không yêu cầu (trừ `OBSIDIAN_AUTO_SYNC=on`, xem skill `write`).
- Không chạy `git push` trong vault (plugin đẩy lên), không chạy `resolve` khi người dùng chưa chọn, không
  đọc hay in token của plugin
  (`.obsidian/plugins/git-vault-sync/data.json`), không thêm token vào remote URL.
- `doctor` báo `data.json` chưa nằm trong `.gitignore` của vault: nói cho người dùng; chỉ thêm dòng
  `.obsidian/plugins/git-vault-sync/data.json` vào `.gitignore` khi họ đồng ý.
