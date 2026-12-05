# Dữ liệu lập lại lịch quan sát Keck I

Bộ dữ liệu dùng ca minh họa **11/02/2024, 07:00–14:00 UTC** của Handley, Petigura và Mišić. Kịch bản thí nghiệm giả lập thời tiết ngừng quan sát từ **09:30 đến 10:15 UTC**. Tất cả cột tên kết thúc bằng `_s` chứa số giây. Các mốc giờ như `start_s`, `window_open_s` và `period_start_s` tính từ 07:00 UTC.

## Các tệp đầu vào

| Tệp | Nội dung |
| --- | --- |
| `muc_tieu.csv` | 86 sao. Tọa độ ICRS và thời lượng từ tutorial. `nasa_toi_prefix` nối sang `toipfx` của NASA. `has_nasa_pc` bằng 1 nếu sao có ít nhất một bản ghi `PC`. `nasa_pc_tois` liệt kê mã các ứng viên, phân cách bằng dấu `\|`. |
| `luot_quan_sat.csv` | 87 lượt gốc. Khóa `visit_id` phân biệt hai lượt của TOI-509. Cờ `fixed_completed_before_stop` đánh dấu 16 lượt đã hoàn tất trong kịch bản. `can_start_after_restart_individually` đánh dấu 36 lượt có thể thực hiện riêng lẻ xét cửa sổ, thời lượng và khoảng cách tới lượt đã đo của cùng sao. |
| `cua_so_quan_sat.csv` | 55 cửa sổ đủ dài cho ít nhất một lượt, thuộc 52 sao. Một sao có thể có nhiều cửa sổ. `window_close_s` là mốc hoàn thành muộn nhất. `latest_start_s` bằng mốc này trừ thời lượng lượt. `restart_earliest_start_s` trống nếu cửa sổ còn lại sau 10:15 UTC quá ngắn. |
| `thoi_gian_xoay_kinh.csv` | 22.188 giá trị cho các cặp sao có thứ tự và ba khoảng giờ. Đọc `slew_s` theo `from_star_id`, `to_star_id` và khoảng giờ chứa thời điểm bắt đầu xoay. |
| `lich_tham_chieu.csv` | 52 lượt theo lịch mẫu của tác giả, với giờ bắt đầu và kết thúc trích từ biểu đồ NightPlan. Hai cột `plot_*` lưu các giá trị hiển thị của biểu đồ để đối chiếu. |
| `tham_so.json` | Khung giờ, tham số kính và giả định của kịch bản. |

## Dùng dữ liệu để lập lại lịch

1. Cố định 16 lượt có `fixed_completed_before_stop = 1`. Xét 71 lượt còn lại, gồm cả 35 lượt gốc chưa được xếp vào lịch tham chiếu. Có năm lượt trong lịch mẫu giao với khoảng gián đoạn. Lượt TOI-1710 đang dở lúc 09:30 cần thực hiện lại đủ thời lượng nếu được chọn.
2. Giới hạn các lượt mới trong khoảng **10:15–14:00 UTC**. Với mỗi lượt được chọn, thời điểm bắt đầu phải thuộc một cửa sổ hợp lệ và toàn bộ lượt phải kết thúc trước hoặc đúng `window_close_s`. Dùng `earliest_start_by_fixed_cadence_s` nếu có giá trị. Với lượt thứ hai của TOI-509, thời điểm kết thúc phải cách lúc kết thúc lượt đã cố định ít nhất 7.200 giây.
3. Giả định kính hướng về **TOI-1710** lúc 10:15 UTC. Tính lần xoay đầu từ sao này. Các lượt tiếp theo dùng cặp sao và khoảng giờ tra trong bảng xoay kính. Khoảng giờ gồm biên trái và bỏ biên phải, riêng biên cuối của đêm thuộc khoảng cuối. Các cặp cùng sao có thời gian xoay bằng 0. Điều kiện thời gian giữa các lượt và khả năng kết hợp nhiều lượt do mô hình tối ưu xử lý.
4. Với mục tiêu ưu tiên NASA, gom các lượt theo `star_id`. Cộng một điểm cho mỗi sao có `new_pc_star_after_restart = 1` nếu lịch chọn ít nhất một lượt của sao đó. Trong ca này, **TOI-1436** là sao duy nhất thuộc nhóm đó còn vừa cửa sổ sau 10:15. TOI-1471 cũng có ứng viên `PC` và nằm trong 16 lượt hoàn tất trước khi gián đoạn.

| `weather_status` | Số lượt | Ý nghĩa |
| --- | ---: | --- |
| `completed_before_stop` | 16 | Kết thúc trước hoặc đúng 09:30. |
| `interrupted_at_stop` | 1 | Đang phơi sáng vào lúc 09:30. |
| `starts_during_stop` | 4 | Giờ bắt đầu dự kiến nằm trong thời gian ngừng quan sát. |
| `planned_after_restart` | 31 | Giờ bắt đầu dự kiến từ 10:15 trở đi. |
| `unplanned` | 35 | Có trong yêu cầu gốc, chưa xuất hiện trong lịch mẫu. |

## Phương pháp và nguồn

- **Dữ liệu bài báo.** `nguon/TKStargets.csv`, `inputs.txt`, `ObserveOrder_2024-02-11.txt` và `TTPstatistics.txt` lấy từ commit `531412eba8c6a26002cb330291b35e6c1ef022ee`. Tệp `NightPlan_trace.json` trích các mảng và hình chữ nhật thể hiện lượt quan sát từ HTML của tác giả. 52 tên mục tiêu và giờ bắt đầu đến phút khớp tệp ObserveOrder. Tổng thời lượng quan sát trong biểu đồ là 389,1167 phút. Số liệu bound trong tệp thống kê gốc thấp hơn 52 lượt đã xếp, nên không dùng để kết luận tối ưu. [Bài báo](https://arxiv.org/abs/2310.18497) · [Tutorial tại commit gốc](https://github.com/lukehandley/ttp/tree/531412eba8c6a26002cb330291b35e6c1ef022ee/tutorial) · [NightPlan nguồn](https://raw.githubusercontent.com/lukehandley/ttp/531412eba8c6a26002cb330291b35e6c1ef022ee/tutorial/outputs/NightPlan_2024-02-11.html)
- **Dữ liệu NASA.** `nguon/NASA_TOI.csv` là ảnh chụp truy vấn ngày 01/12/2026 theo giờ Việt Nam. Giữ nguyên 114 đối tượng ghép được với 86 sao. Bảy bản ghi `PC` thuộc sáu sao. Dùng trạng thái này cho phân tích hồi cứu ca năm 2024. `NASA_TOI_query.txt` ghi truy vấn, thời điểm UTC và mã SHA-256. [Định nghĩa bảng TOI](https://exoplanetarchive.ipac.caltech.edu/docs/API_TOI_columns.html)
- **Cửa sổ quan sát.** Dùng Astropy đổi tọa độ ICRS thành độ cao và phương vị tại Keck, không hiệu chỉnh khúc xạ. Lấy mẫu mỗi 10 giây. Gom các mẫu đạt giới hạn hướng kính liền nhau và lấy hai mẫu biên làm cửa sổ. Các giới hạn độ cao là trên 18° và dưới 84°, với ngưỡng dưới tăng lên 33,3° khi phương vị nằm giữa 5,3° và 146,2°. Đã kiểm tra cả 52 lượt của lịch mẫu đều nằm trong các cửa sổ tính được. [Định nghĩa Keck I trong mã tác giả](https://raw.githubusercontent.com/lukehandley/ttp/531412eba8c6a26002cb330291b35e6c1ef022ee/ttp/telescope.py) · [Tọa độ Keck trong danh mục Astropy](https://raw.githubusercontent.com/astropy/astropy-data/gh-pages/coordinates/sites.json)
- **Thời gian xoay.** Chia ca thành ba khoảng 140 phút. Lấy mẫu mỗi 60 giây, kể cả ở biên, và dùng giá trị lớn nhất trong các mẫu. Hai trục xoay đồng thời với vận tốc 0,6°/giây. Chuyển phương vị sang hệ có giới hạn quay tại 270° trước khi tính chênh lệch. Đây là xấp xỉ theo mẫu dùng chung cho các phương án lập lịch, nên thời gian xoay tính được có thể khác thống kê lịch mẫu. [Mã tính thời gian xoay của tác giả](https://raw.githubusercontent.com/lukehandley/ttp/531412eba8c6a26002cb330291b35e6c1ef022ee/ttp/model.py)

## Tạo lại các bảng CSV

Chạy trong thư mục này với Python 3.12. Tệp `NightPlan_trace.json` đã có sẵn để có thể tạo lại bảng từ bộ dữ liệu đính kèm.

```powershell
python -m pip install numpy==2.3.5 astropy==7.2.0 pyerfa==2.0.1.5 astropy-iers-data==0.2026.11.30.0.36.9 PyYAML==6.0.3
python tao_du_lieu.py
```

Để kiểm tra lại phần trích từ HTML gốc sau khi tải HTML, truyền thêm `--night-plan-html` và đường dẫn tệp. Việc tạo lại cửa sổ và thời gian xoay dùng bảng IERS đi kèm gói thư viện, với tải tự động đã tắt.
