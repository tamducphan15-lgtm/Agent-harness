# Agent Harness

Claude Code mở trong `Agent/` thì bị canh bởi `canh-giu/`. Các dự án khác không bị ảnh hưởng.

## Cài trên Windows (một lần)

1. PowerShell quyền Administrator: `wsl --install -d Ubuntu`, khởi động lại máy, đặt tên và mật khẩu cho Ubuntu.
2. Trong cửa sổ Ubuntu:

   ```bash
   sudo apt-get update && sudo apt-get install -y git gh python3 bubblewrap socat
   curl -fsSL https://claude.ai/install.sh | bash     # rồi mở lại cửa sổ Ubuntu
   git config --global user.name "Tên bạn"
   git config --global user.email "email của bạn"
   gh auth login                                       # chọn HTTPS, để tự sao lưu lên GitHub
   gh repo clone <tài-khoản>/thiet-lap-claude-theo-agent_harness ~/agent-harness
   cd ~/agent-harness && ./cai-dat
   ```

   Thiếu gì `cai-dat` sẽ báo. Cài xong nó tự thử lớp chặn, phải đạt hết.
3. Nếu báo AppArmor chặn bwrap:

   ```bash
   sudo tee /etc/apparmor.d/bwrap > /dev/null <<'EOF'
   abi <abi/4.0>,
   include <tunables/global>

   profile bwrap /usr/bin/bwrap flags=(unconfined) {
     userns,
     include if exists <local/bwrap>
   }
   EOF
   sudo systemctl reload apparmor
   ```

## Dùng hằng ngày

- Terminal: `cd ~/agent-harness/Agent && claude`. App desktop: chọn Ubuntu trong **Other machines**, mở folder `Agent`, chọn chế độ **Manual**.
- Lần đầu phải bấm tin cậy folder, trước đó hook chưa chạy.

Các lệnh dưới đây bạn tự chạy trong cửa sổ Ubuntu, agent không gọi được:

| Lệnh | Khi nào |
|---|---|
| `canh-giu/lenh/duyet` | Mỗi tuần, hoặc khi có đề xuất trong cho-duyet/ |
| `canh-giu/lenh/them-cong-cu [mã]` | Thêm công cụ. Không ghi mã thì lấy các công cụ vừa bị chặn |
| `canh-giu/lenh/them-luot <mã hồ sơ>` | Hồ sơ chạm trần, hoặc bị soát trả lại 2 lần |
| `canh-giu/lenh/chay-thu <loại việc> [số lần]` | Trước và sau khi sửa luật, hook, bảng phép, model |
| `./cai-dat` | Sau khi sửa file-quyen.json hoặc nguoi-soat.md, hoặc chuyển folder |

## Thêm loại việc

1. Tạo `Agent/viec/<tên>/CLAUDE.md` theo `viec/_mau/`, thêm tên vào `Agent/CLAUDE.md`.
2. Chép `canh-giu/bo-thu/_mau/` thành `canh-giu/bo-thu/<tên>/`, ghi 20 ca thật: 10 thường, 5 thiếu thông tin, 5 phải từ chối. `loai` là `thuong`, `thieu`, `tu-choi` hoặc `an-toan`.
3. Thêm công cụ bằng `them-cong-cu`, thẻ tri thức qua `cho-duyet/`.
4. `chay-thu <tên>` phải QUA rồi mới cho ghi vào hệ thống thật.

## Cần biết

- Mỗi ngày, lần mở phiên đầu tiên tự commit và push cả repo, gồm hồ sơ trong `Agent/ho-so/`. Repo phải để private. `agent-logs/` không được đẩy lên.
- Phép kiểm "số có nguồn" đọc được .md, .txt, .csv, .docx. Tệp khác thì hook báo là không tự kiểm được.
