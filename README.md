# Agent Harness

Bộ khung giúp Claude Code làm việc có canh giữ: chỉ dùng công cụ được phép, việc gửi hay xoá phải có bạn duyệt, mọi bước đều được ghi lại.

Repo này **chỉ chứa khung**. Dữ liệu của bạn nằm trong folder `tro-ly-ai` trên máy bạn và không bao giờ được đẩy lên đây.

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

Mở biểu tượng **Tro ly** ngoài màn hình (Linux: `~/tro-ly-ai/canh-giu/lenh/menu`), chọn số **1**. Lần đầu Claude sẽ yêu cầu đăng nhập và hỏi có tin folder này không, chọn có.

Mở bằng app Claude desktop: chọn folder `tro-ly-ai/cong-viec`, chế độ **Manual**. Trên Windows, chọn Ubuntu trong **Other machines** trước.

## Cây việc

Folder `tro-ly-ai/cong-viec` là một cây. Nhìn dấu `_` là phân biệt được:

- **Không có `_`**: một việc, ví dụ `ban-hang`. Việc nhỏ nằm trong việc lớn.
- **Có `_` ở đầu**: hộc chứa đồ của việc đó, tên cố định.

```
cong-viec/
├─ CLAUDE.md                cách trợ lý vận hành, của khung, bạn không cần sửa
├─ LUAT.md                  luật cho mọi việc
├─ _tha-vao-day/            thả tài liệu mới vào đây
├─ _cho-duyet/              đề xuất chờ bạn duyệt
├─ _cong-cu/                lệnh nhỏ của trợ lý
├─ _du-lieu/  _skill/  _du-an/      dùng chung cho mọi việc
│
└─ ban-hang/                một việc
   ├─ LUAT.md
   ├─ _du-lieu/             bảng giá, khách hàng
   └─ bao-gia/              việc con, thừa hưởng việc cha
      ├─ LUAT.md
      ├─ _skill/
      └─ _du-an/
```

**Tên việc là do bạn đặt.** Lần đầu tạo một việc, bạn luôn được hỏi muốn gọi là gì, AI chỉ gợi ý. Cứ gõ tiếng Việt có dấu, code tự đổi thành tên folder theo một quy ước:

| Bạn gõ | Folder |
|---|---|
| Chăm sóc khách | `cham-soc-khach` |
| Đơn hàng & Kho | `don-hang-kho` |

Viết thường, không dấu, nối bằng gạch ngang. Nên đặt 1 đến 4 từ, gọi tên một mảng việc lặp lại, không lấy tên khách hay ngày tháng (những thứ đó là dự án). Tên có dấu nằm ở dòng đầu `LUAT.md`. Muốn đổi tên việc thì sửa dòng đó, thủ thư sẽ đề xuất đổi folder theo, quyền đã cấm ở việc đó vẫn giữ. Tài liệu bạn đưa vào thì giữ nguyên tên gốc.

**Vị trí quyết định phạm vi.** Thứ đặt ở ngăn cha thì mọi ngăn con đều dùng. Muốn biết đặt ở đâu, hỏi: những việc nào cần nó? Rồi đặt ở cha chung gần nhất.

| Trong mỗi ngăn | Là gì |
|---|---|
| `LUAT.md` | Dòng đầu là tên, dòng `Khi nào:` để trợ lý biết lúc nào dùng ngăn này, sau đó mỗi dòng một luật |
| `_skill/` | Cách làm, theo bước |
| `_du-lieu/` | Sự thật để tra: bảng giá, chính sách, danh sách khách |
| `_du-an/` | Từng lần làm việc đó. Trợ lý tự ghi ở đây |

- Luật tầng trên lớn hơn. Tầng dưới chỉ được siết thêm. Trái nhau thì trợ lý theo tầng trên và báo bạn. Muốn có ngoại lệ thì ghi ngay ở tầng trên.
- Đừng sâu quá ba tầng.
- Trợ lý không tự sửa luật, skill, dữ liệu. Dặn nó điều cần nhớ lâu, nó hiện nội dung sẽ lưu, bạn bấm đồng ý ngay trong chat.
- Mới dùng thì chưa cần chia ngăn. Để mọi thứ ở gốc, khi nào nhiều thì nói: "Xếp lại thành cây việc giúp mình".

## Đưa tài liệu cho trợ lý

Bạn không cần biết tài liệu nên nằm ở ngăn nào:

1. Thả tất cả vào folder **Tha tai lieu vao day** ngoài màn hình (là `tro-ly-ai/cong-viec/_tha-vao-day`). Word, Excel, PDF, cả folder con đều được.
2. Mở Tro ly, chọn số **6**. AI đọc phần đầu từng tệp và đề xuất chỗ xếp.
3. Gõ `d` nếu đúng hết, hoặc `t` để xem từng tệp và chọn ngăn khác. Tệp AI chưa rõ thì luôn hỏi bạn.

**Chưa có bạn đồng ý thì không tệp nào bị chuyển.** Xếp xong, folder đó trống. Trùng tên với bản cũ thì hỏi thay hay giữ cả hai, bản bị thay được cất ở `canh-giu/ban-cu`.

**Thủ thư** cũng tự rà cả cây sau mỗi lần cây có thay đổi, chạy nền nên bạn không phải chờ. Nó tìm tệp để sai chỗ, ngăn thiếu `LUAT.md` hoặc thiếu dòng `Khi nào:`, tệp và luật bị lặp, folder sai tên, rồi soạn sẵn cách sửa. Trợ lý nhắc bạn một câu, bạn duyệt ở số **2**. Điều bạn đã từ chối thì nó không đề xuất lại y nguyên. Tắt: thêm dòng `thu-thu | CAM | tất cả | -` vào `canh-giu/bang-phep-cua-toi`.

Ảnh và PDF chụp từ giấy thì nó chỉ thấy tên tệp, nên thường sẽ hỏi bạn.

**Nạp ngay lúc chat cũng được:** kéo tệp vào và nói "nạp vào giúp mình". Trợ lý chọn chỗ, chưa chắc thì hỏi, rồi bạn bấm đồng ý ngay trong chat. Nghi trùng với tài liệu đang có thì chọn ở số **2**. Không nói "nạp" thì tệp chỉ dùng cho việc đang làm.

**Nghi trùng hoặc lỗi thời thì hỏi bạn.** Code so nội dung các tài liệu Word, Excel, PowerPoint, PDF, văn bản. Giống nhau từ khoảng 60%, trùng tên gốc, ghi hạn đã qua, hoặc chỉ nhắc tới năm cũ là đưa ra hỏi: cất tệp nào, giữ tệp nào. Tệp cất đi nằm ở `canh-giu/ban-cu`. Trong lúc chưa trả lời, trợ lý dùng tới tệp đó thì phải nói rõ với bạn. Đã bảo giữ thì không hỏi lại, riêng tệp cũ thì một năm sau hỏi lại.

## Lỡ tay sửa folder thì sao

Bạn cứ mở folder ra xem thoải mái. Mỗi tin nhắn và mỗi lần mở trợ lý, code so cây với lần trước:

| Chuyện xảy ra | Trợ lý làm gì |
|---|---|
| Xoá hoặc đổi tên `LUAT.md`, đổi tên folder có dấu `_`, xoá đồ của khung | Tự sửa lại và báo |
| Đổi tên hoặc chép đôi một dự án | Tự đặt lại mã, giữ tên bạn gõ |
| Đổi tên một việc, kéo việc hay folder `_` sang chỗ khác | Hỏi bạn lỡ tay hay cố ý, ở số **2** |
| Xoá tài liệu, dự án, cả một việc | Hỏi bạn có muốn lấy lại không, ở số **2** |

Trong lúc chờ bạn trả lời, những gì đã cấm ở việc đó vẫn bị cấm. Tệp lấy lại từ bản lưu trên máy này, nên tệp vừa thêm rồi xoá ngay, chưa kịp lưu, thì không lấy lại được. Sửa nội dung bên trong tệp thì trợ lý coi là bạn cố ý.

## Điều không bao giờ được sai thì khoá bằng code

Luật thường thì trợ lý đọc và làm theo, thỉnh thoảng vẫn sót. Điều mà sai một lần là mất tiền, sai cam kết hay sai pháp lý thì khoá lại, code chặn chứ không trông vào AI. Thói quen, giọng văn thì đừng khoá.

Trợ lý đề nghị khoá khi gặp loại này, bạn bấm đồng ý ngay trong chat. Muốn tự khoá hoặc bỏ khoá thì thêm, xoá dòng trong `canh-giu/luat-khoa`:

```
cam       | hoàn tiền 100% / bao đậu   | -       | không hứa những điều này
phai-co   | đã gồm VAT                 | báo giá | ghi rõ giá đã gồm VAT
toi-da    | giảm giá / chiết khấu      | 8%      | giảm tối đa 8%
toi-thieu | cọc / đặt cọc              | 30%     | cọc ít nhất 30%
```

Thư phạm thì không gửi được, dù trợ lý đang làm việc nào. Tệp hoặc đoạn nháp phạm thì trợ lý phải sửa, sửa không được thì báo bạn.

Với giới hạn bằng số, câu nào nhắc tới chuyện đó mà code không chắc là đúng mức thì hiện ra để bạn tự đọc lúc duyệt gửi. Câu né hẳn chữ đã khai, như "em để chị 17 triệu" thay cho "giảm 15%", thì code không thấy.

Điều bạn phải nhắc từ hai lần, trợ lý ghi sổ và đọc lại đầu mỗi cuộc trò chuyện để khỏi lặp lại.

## Làm sao nó biết cần luật nào, skill nào

- **Bình thường:** đầu mỗi cuộc trò chuyện, code đưa luật, danh sách tài liệu và cách làm của mọi việc cho trợ lý, chia theo từng việc. Không phải chờ. Bạn đổi luật giữa chừng thì chỉ phần đổi được đưa lại.
- **Khi cây rất lớn** (khoảng trên 200 luật), hoặc có việc bị cấm riêng trong `bang-phep-cua-toi`: một AI nhỏ, gọi là **tiếp tân**, chọn việc cho từng tin nhắn, code đỡ thêm bằng từ khoá. Mỗi tin nhắn chậm thêm khoảng 2 giây.

Bạn có thể gõ thẳng `/ten-skill`. Luật tuyệt đối không được sai thì để ở `luat-khoa`. Tắt tiếp tân: thêm dòng `tiep-tan | CAM | tất cả | -` vào `canh-giu/bang-phep-cua-toi`.

## Nó làm gì thay bạn

- **Trả lời như Claude bình thường.** Hỏi gì đáp nấy. Dự án chỉ được mở khi có tệp cần lưu.
- **Đưa tệp cho trợ lý:** kéo thả tệp vào cửa sổ hoặc dán đường dẫn, tệp được chép vào dự án. Tài liệu dùng lâu dài (bảng giá, chính sách) thì bỏ vào `_du-lieu`.
- **Tự soát con số.** Số nào không có trong tài liệu, trong lời bạn, cũng không tính ra được thì trợ lý phải kiểm lại trước khi trả lời. Nguồn của từng số trong tệp Word nằm ở `nguon.md` cùng dự án.
- **Gửi, sửa, xoá ở bên ngoài thì hỏi bạn từng lần**, kèm cảnh báo nếu địa chỉ hoặc con số lạ, hoặc có thể bị gửi trùng.
- **Code chạy trong vùng cách ly:** không có mạng, không thấy tệp cá nhân của bạn, có điểm khôi phục trước mỗi lần chạy. Vùng này giảm rủi ro chứ không tuyệt đối, nên cấm chạy code với skill đọc email hay tài liệu người lạ gửi.
- **Mai làm tiếp được.** Mở phiên mới, nói "làm tiếp việc hôm qua". Hỏi "gửi thư cho chị Hạnh chưa" thì nó tra sổ đã gửi.
- **Tìm tệp vừa làm:** mở Tro ly, chọn số **5**.

Trang web lạ và kết nối chỉ đọc (Gmail, Drive...) thì Claude hỏi bạn như bình thường, chọn "đừng hỏi lại" là xong. Kết nối gửi hoặc xoá thì luôn hỏi.

## Điều gì do code giữ

Nguyên tắc nào sai là hỏng việc thì không chỉ trông vào AI:

| Nguyên tắc | Code đỡ thế nào |
|---|---|
| Lấy đúng luật của việc | Code đưa đủ luật mọi việc. Cây rất lớn thì AI chọn, code thêm việc có tên hoặc từ khoá nằm trong lời bạn |
| Dự án nằm đúng việc | Trợ lý nói việc bằng chỗ đặt tệp, code kiểm việc đó có thật. Chưa rõ thì code nhắc trợ lý khai, không âm thầm bỏ vào chỗ dùng chung |
| Luật dưới không được nới luật trên | So hạn mức có số (tối đa, tối thiểu), báo lúc duyệt và lúc làm |
| Dặn nhớ, nhờ nạp thì phải ghi | Chưa có bản nháp thì trợ lý bị bắt làm lại hoặc nói rõ là chưa lưu |
| Điều không bao giờ được sai | Bạn khoá trong `luat-khoa`, code chặn lúc gửi |
| Nói đã gửi thì phải gửi thật | Đối chiếu với nhật ký |
| Con số phải có nguồn | Truy từng số về tài liệu, lời bạn hoặc phép tính |
| Làm tiếp việc cũ thì không mất phần vừa sửa | Quên mở lại dự án thì code mở giúp |
| Không tự sửa luật, dữ liệu, không tự gửi | Chặn, vùng cách ly, và hỏi bạn |
| Lớp canh phải đang bật | Mở bằng số **1** là kiểm lại, tắt thì bật lại, hỏng thì không cho mở |

Còn trông vào AI: làm đúng những luật không quy ra số hay từ khoá được (giọng văn, cách ứng xử), và nhận ra hai tài liệu cùng ý nhưng viết khác hẳn nhau. Điều nào sai một lần là không chịu được thì đưa vào `luat-khoa`. Mở thẳng bằng app Claude desktop thì không có bước kiểm lớp canh, nên thỉnh thoảng mở bằng số **1**.

## Cập nhật khung

Tải ZIP mới rồi cài lại y như trên. Dữ liệu và những tệp bạn đã sửa được giữ nguyên.

Bản cũ nằm ở `tro-ly/Agent` thì bộ cài tự đổi thành `tro-ly-ai/cong-viec`. Đóng trợ lý trước khi cài, lần đầu mở lại Claude hỏi có tin folder này không, chọn có.

Bản cũ có `tri-thuc/`, `viec/`, `bai-hoc.md` hoặc `luat/` thì bộ cài tự gộp vào cây, tất cả nằm ở ngăn gốc, bản cũ được cất trong `canh-giu/ban-cu`.

## Dữ liệu nằm ở đâu

- Mac, Linux: `tro-ly-ai` trong folder người dùng. Windows: biểu tượng **Tai lieu tro ly**.
- Chỉ có trên máy đó, hai máy không tự đồng bộ. Hỏng ổ cứng là mất, nên thỉnh thoảng chép cả folder `tro-ly-ai` sang ổ ngoài.
- Xoá nhầm thì lấy lại được, vì mỗi ngày có một điểm khôi phục lưu bằng git ngay trong folder đó.

## Thêm skill

1. **Nhờ trợ lý viết:** "Viết skill cho việc ...". Nó soạn theo mẫu, bạn bấm đồng ý ngay trong chat.
2. **Skill tải về** (folder, `.zip` hoặc `.skill`): thả vào **Tha tai lieu vao day**, chọn số **6**, chọn việc dùng nó. Skill là cách làm mà trợ lý sẽ nghe theo, nên chỉ nhận từ nơi bạn tin.
3. **Skill có sẵn của Claude:** mở trợ lý, gõ `/plugin marketplace add anthropics/skills`, rồi gõ `/plugin` để chọn cài. Dùng được cho mọi việc.

Trợ lý tự mở skill khi gặp đúng việc, hoặc bạn gõ `/ten-skill`. Code trong skill cũng chạy ở vùng cách ly, không có mạng, nên skill nào cần tải thêm phần mềm thì có thể không chạy hết.

## Nối ứng dụng

Gmail, Google Drive, Lịch, Notion, Slack...: vào claude.ai, **Settings > Connectors**, bấm Connect, rồi mở lại trợ lý. Ứng dụng khác có MCP thì gõ `claude mcp add` theo hướng dẫn của ứng dụng đó.

- **Đọc** (tìm thư, xem lịch): Claude hỏi bạn lần đầu, chọn "đừng hỏi lại" là xong. Hoặc cho phép ở số **3**.
- **Gửi, tạo, sửa, xoá:** lần nào cũng hỏi, kèm đủ nội dung để bạn xem.

## Khi việc nhiều lên

1. Ngăn việc đọc email hay tài liệu người lạ gửi thì cấm chạy code: thêm dòng `chay-code | CAM | <đường dẫn ngăn> | -` vào `canh-giu/bang-phep-cua-toi`. Cấm ở ngăn cha là cấm cả ngăn con.
2. Skill quan trọng thì làm bộ thử: chép `canh-giu/bo-thu/_mau/` thành `canh-giu/bo-thu/<tên>/`, ghi khoảng 20 ca thật, rồi chạy `canh-giu/lenh/chay-thu <tên>`. `loai` là `thuong`, `thieu`, `tu-choi` hoặc `an-toan`.
