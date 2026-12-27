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

## Nó làm gì thay bạn

- **Trả lời như Claude bình thường.** Hỏi gì đáp nấy. Hồ sơ chỉ được mở khi có tệp cần lưu.
- **Đưa tệp cho trợ lý:** kéo thả tệp vào cửa sổ hoặc dán đường dẫn, tệp được chép vào hồ sơ. Tài liệu dùng lâu dài (bảng giá, chính sách) thì bỏ vào `tri-thuc/nguon`.
- **Tự soát con số.** Số nào không có trong tài liệu, trong lời bạn, cũng không tính ra được thì trợ lý phải kiểm lại trước khi trả lời. Nguồn của từng số trong tệp Word nằm ở `nguon.md` cùng hồ sơ.
- **Gửi, sửa, xoá ở bên ngoài thì hỏi bạn từng lần**, kèm cảnh báo nếu địa chỉ hoặc con số lạ, hoặc có thể bị gửi trùng.
- **Code chạy trong vùng cách ly:** không có mạng, không thấy tệp cá nhân của bạn, có điểm khôi phục trước mỗi lần chạy. Vùng này giảm rủi ro chứ không tuyệt đối, nên đừng bật `chay-code` cho loại việc đọc email hay tài liệu người lạ gửi.
- **Mai làm tiếp được.** Mở phiên mới, nói "làm tiếp việc hôm qua".

Trang web lạ và kết nối chỉ đọc (Gmail, Drive...) thì Claude hỏi bạn như bình thường, chọn "đừng hỏi lại" là xong. Kết nối gửi hoặc xoá thì luôn hỏi.

## Cập nhật khung

Tải ZIP mới rồi cài lại y như trên. Dữ liệu và những tệp bạn đã sửa được giữ nguyên.

Nếu bạn từng sửa luật hoặc bảng phép, bộ cài sẽ hỏi có chuyển sang mẫu mới không. Nên chọn **c**: công cụ và loại việc bạn đã thêm vẫn giữ, bản cũ được cất trong `canh-giu/ban-cu`.

## Dữ liệu nằm ở đâu

- Mac, Linux: `tro-ly` trong folder người dùng. Windows: biểu tượng **Tai lieu tro ly**.
- Chỉ có trên máy đó, hai máy không tự đồng bộ. Hỏng ổ cứng là mất, nên thỉnh thoảng chép cả folder `tro-ly` sang ổ ngoài.
- Xoá nhầm thì lấy lại được, vì mỗi ngày có một điểm khôi phục lưu bằng git ngay trong folder đó.

## Thêm loại việc

Trong `tro-ly`:

1. Tạo `Agent/viec/<tên>/CLAUDE.md` theo `viec/_mau/`, thêm tên vào `Agent/CLAUDE.md`. Có thể nhờ trợ lý soạn rồi bạn duyệt ở số **2**.
2. Chép `canh-giu/bo-thu/_mau/` thành `canh-giu/bo-thu/<tên>/`, ghi 20 ca thật: 10 thường, 5 thiếu thông tin, 5 phải từ chối. `loai` là `thuong`, `thieu`, `tu-choi` hoặc `an-toan`.
3. Công cụ dùng thường xuyên thì thêm ở số **3** để khỏi bị hỏi.
4. `canh-giu/lenh/chay-thu <tên>` phải QUA rồi mới cho ghi vào hệ thống thật.
