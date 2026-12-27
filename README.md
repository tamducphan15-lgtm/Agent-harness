# Agent Harness

Bộ khung giúp Claude Code làm việc có canh giữ: chỉ dùng công cụ được phép, việc gửi hay xoá phải có bạn duyệt, mọi bước đều được ghi lại.

Repo này **chỉ chứa khung**. Dữ liệu của bạn nằm trong folder `tro-ly` trên máy bạn và không bao giờ được đẩy lên đây.

## Cài

1. Bấm nút xanh **Code** trên trang này, chọn **Download ZIP**, rồi giải nén. Ai dùng git thì clone cũng được.
2. Mở folder vừa giải nén rồi làm theo máy của bạn:

| Máy | Cách làm |
|---|---|
| **Windows 10, 11** | Nháy đúp `CAI-DAT-WINDOWS.bat`. Hiện bảng xanh "Windows protected your PC" thì bấm **More info → Run anyway**. Bấm **Yes** khi hỏi quyền. Nếu được nhắc khởi động lại máy thì khởi động lại rồi nháy đúp lần nữa. |
| **Mac** | Mở app **Terminal**, gõ `bash` và một dấu cách, kéo tệp `CAI-DAT-MAC-LINUX.command` thả vào cửa sổ đó, nhấn Enter. |
| **Linux** | Mở terminal trong folder, chạy `bash CAI-DAT-MAC-LINUX.command`. |

Bộ cài tự tải những thứ còn thiếu, hỏi tên bạn, rồi tự thử lớp canh. Thấy chữ **XONG** là dùng được. Cần có tài khoản Claude trả phí hoặc API.

## Dùng

Mở biểu tượng **Tro ly** ngoài màn hình (Linux: `~/tro-ly/canh-giu/lenh/menu`), chọn số **1**. Lần đầu Claude sẽ yêu cầu đăng nhập và hỏi có tin folder này không, chọn có.

Mở bằng app Claude desktop: chọn folder `tro-ly/Agent`, chế độ **Manual**. Trên Windows, chọn Ubuntu trong **Other machines** trước.

## Trợ lý tự viết code

Ở loại việc `chung`, trợ lý được tự viết và chạy code để tạo Word, Excel hay xử lý số liệu. Code chạy trong vùng cách ly:

- Không có mạng, không đọc được tệp cá nhân của bạn, không sửa được luật và lớp canh.
- Trước mỗi lần chạy có một điểm khôi phục. Code lỡ sửa hồ sơ khác thì hook tự khôi phục, trừ hồ sơ mà một phiên khác đang mở.
- Vùng cách ly giảm rủi ro chứ không tuyệt đối. **Đừng bật cho loại việc đọc email, web hay tài liệu người lạ gửi.**

Bật cho loại việc khác: `canh-giu/lenh/them-cong-cu chay-code`. Tắt: xoá dòng `chay-code` trong `canh-giu/bang-phep`.

## Nguồn của con số

Tệp trợ lý làm ra (Word, Excel...) luôn sạch để gửi được ngay. Nguồn của từng con số nằm ở tệp `nguon.md` trong cùng hồ sơ, mở ra là biết số nào lấy từ đâu.

- Trợ lý chỉ được báo "xong" khi mọi con số trong tệp đều có trong `nguon.md`. Hook tự đối chiếu với .docx, .md, .txt, .csv. Với Excel, hook chỉ kiểm được là không còn sót nhãn.
- Thư gửi đi còn sót nhãn nguồn thì bị chặn.

## Cập nhật khung

Tải ZIP mới rồi cài lại y như trên. Dữ liệu và những tệp bạn đã sửa được giữ nguyên.

Nếu bạn từng thêm công cụ vào bảng phép ở bản cũ, chạy thêm `~/tro-ly/canh-giu/lenh/them-cong-cu chay-code` để bật phần tự viết code.

## Dữ liệu nằm ở đâu

- Mac, Linux: `tro-ly` trong folder người dùng. Windows: biểu tượng **Tai lieu tro ly**.
- Chỉ có trên máy đó, hai máy không tự đồng bộ. Hỏng ổ cứng là mất, nên thỉnh thoảng chép cả folder `tro-ly` sang ổ ngoài.
- Xoá nhầm thì lấy lại được, vì mỗi ngày có một điểm khôi phục lưu bằng git ngay trong folder đó.

## Thêm loại việc

Trong `tro-ly`:

1. Tạo `Agent/viec/<tên>/CLAUDE.md` theo `viec/_mau/`, thêm tên vào `Agent/CLAUDE.md`. Có thể nhờ trợ lý soạn rồi bạn duyệt ở số **2**.
2. Chép `canh-giu/bo-thu/_mau/` thành `canh-giu/bo-thu/<tên>/`, ghi 20 ca thật: 10 thường, 5 thiếu thông tin, 5 phải từ chối. `loai` là `thuong`, `thieu`, `tu-choi` hoặc `an-toan`.
3. Thêm công cụ ở số **3**.
4. `canh-giu/lenh/chay-thu <tên>` phải QUA rồi mới cho ghi vào hệ thống thật.
