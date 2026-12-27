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

## Ba ngăn để dạy trợ lý

Mọi thứ nằm trong `tro-ly/Agent`:

| Ngăn | Để gì vào | Ví dụ |
|---|---|---|
| `du-lieu/` | Sự thật để tra | Bảng giá, chính sách, danh sách khách |
| `skill/` | Cách làm một việc, theo bước | Báo giá: tra giá, tính chiết khấu, soạn thư |
| `luat/` | Điều phải hoặc không được làm. `cua-toi.md` cho mọi việc, giữ ngắn. `theo-viec.md` cho từng loại việc, nhiều cũng được | Viết cho khách thì xưng "bên em". Báo giá: chiết khấu tối đa 8% |

Dặn trợ lý điều gì cần nhớ lâu, nó tự xếp vào đúng ngăn và chờ bạn duyệt ở số **2**.

## Làm sao nó biết cần skill nào, luật nào

Ba lớp, chỉ chạy khi bạn đã có skill hoặc luật theo việc:

1. **Tiếp tân:** một AI nhỏ đọc yêu cầu, chọn skill và luật cần cho việc đó. Không rõ là việc gì thì bảo trợ lý hỏi bạn. Mỗi tin nhắn chậm thêm khoảng 2 giây.
2. **Trợ lý** nhận đúng phần cần rồi làm.
3. **Code gác cửa:** skill đã chọn mà chưa mở thì chưa được gửi đi, và bị nhắc trước khi báo xong.

Tiếp tân cũng là AI nên có lúc chọn sai. Bạn có thể gõ thẳng `/ten-skill`. Muốn tắt tiếp tân thì thêm dòng `tiep-tan | CAM | tất cả | -` vào `canh-giu/bang-phep-cua-toi`.

**Khi dặn mãi mà vẫn quên:** khoá bằng code. Trợ lý sẽ đề xuất, bạn duyệt ở số **2**, hoặc tự thêm một dòng vào `canh-giu/luat-khoa`:

```
cam     | chúng tôi / công ty chúng tôi | -       | xưng "bên em"
phai-co | đã gồm VAT                    | báo giá | ghi rõ giá đã gồm VAT
```

Thư gửi đi mà phạm thì bị chặn. Tệp hoặc đoạn nháp mà phạm thì trợ lý phải sửa, sửa không được thì báo bạn. Cách này chỉ khoá được những điều nhận ra bằng chữ.

## Nó làm gì thay bạn

- **Trả lời như Claude bình thường.** Hỏi gì đáp nấy. Hồ sơ chỉ được mở khi có tệp cần lưu.
- **Đưa tệp cho trợ lý:** kéo thả tệp vào cửa sổ hoặc dán đường dẫn, tệp được chép vào hồ sơ. Tài liệu dùng lâu dài (bảng giá, chính sách) thì bỏ vào `du-lieu`.
- **Tự soát con số.** Số nào không có trong tài liệu, trong lời bạn, cũng không tính ra được thì trợ lý phải kiểm lại trước khi trả lời. Nguồn của từng số trong tệp Word nằm ở `nguon.md` cùng hồ sơ.
- **Gửi, sửa, xoá ở bên ngoài thì hỏi bạn từng lần**, kèm cảnh báo nếu địa chỉ hoặc con số lạ, hoặc có thể bị gửi trùng.
- **Code chạy trong vùng cách ly:** không có mạng, không thấy tệp cá nhân của bạn, có điểm khôi phục trước mỗi lần chạy. Vùng này giảm rủi ro chứ không tuyệt đối, nên cấm chạy code với skill đọc email hay tài liệu người lạ gửi.
- **Mai làm tiếp được.** Mở phiên mới, nói "làm tiếp việc hôm qua".

Trang web lạ và kết nối chỉ đọc (Gmail, Drive...) thì Claude hỏi bạn như bình thường, chọn "đừng hỏi lại" là xong. Kết nối gửi hoặc xoá thì luôn hỏi.

## Cập nhật khung

Tải ZIP mới rồi cài lại y như trên. Dữ liệu và những tệp bạn đã sửa được giữ nguyên.

Bản cũ có `tri-thuc/`, `viec/` hoặc `bai-hoc.md` thì bộ cài tự chuyển sang ba ngăn trên, bản cũ được cất trong `canh-giu/ban-cu`.

## Dữ liệu nằm ở đâu

- Mac, Linux: `tro-ly` trong folder người dùng. Windows: biểu tượng **Tai lieu tro ly**.
- Chỉ có trên máy đó, hai máy không tự đồng bộ. Hỏng ổ cứng là mất, nên thỉnh thoảng chép cả folder `tro-ly` sang ổ ngoài.
- Xoá nhầm thì lấy lại được, vì mỗi ngày có một điểm khôi phục lưu bằng git ngay trong folder đó.

## Thêm skill

1. Nhờ trợ lý: "Viết skill cho việc ...". Nó soạn theo mẫu, bạn duyệt ở số **2**. Trợ lý tự mở skill khi gặp đúng việc, hoặc bạn gõ `/ten-skill`.
2. Skill đọc email hay tài liệu người lạ gửi thì cấm chạy code: thêm dòng `chay-code | CAM | <tên skill> | -` vào `canh-giu/bang-phep-cua-toi`.
3. Skill quan trọng thì làm bộ thử: chép `canh-giu/bo-thu/_mau/` thành `canh-giu/bo-thu/<tên>/`, ghi khoảng 20 ca thật, rồi chạy `canh-giu/lenh/chay-thu <tên>`. `loai` là `thuong`, `thieu`, `tu-choi` hoặc `an-toan`.
