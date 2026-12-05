from pathlib import Path
import re
from zipfile import ZipFile

from ttp_document_style import doc, h2, link, math_run, page, para, qn, table, xml


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "Trinh-bay-bai-toan-Traveling-Telescope-Problem.docx"
PAPER = "https://arxiv.org/html/2310.18497v1"
REPO = "https://github.com/lukehandley/ttp"
REVISION = "531412eba8c6a26002cb330291b35e6c1ef022ee"
RAW = f"https://raw.githubusercontent.com/lukehandley/ttp/{REVISION}"


def equation(expression):
    paragraph = doc.add_paragraph(style="Equation Line")
    paragraph.paragraph_format.keep_with_next = True
    math = xml("m:oMath")
    token_pattern = r"([A-Za-zΣτ])(?:_\{([^}]+)\})(?:\^\{([^}]+)\})?|\[([^]]+)\]|([^\[A-Za-zΣτ]+|[A-Za-zΣτ])"
    for base, sub, sup, upright, plain in re.findall(token_pattern, expression):
        if not base:
            math.append(math_run(upright or plain, normal=bool(upright)))
            continue
        tag = "m:sSubSup" if sup else "m:sSub"
        script = xml(tag)
        body = xml("m:e")
        body.append(math_run(base, normal=base == "Σ"))
        below = xml("m:sub")
        below.append(math_run(sub))
        script.extend((body, below))
        if sup:
            above = xml("m:sup")
            above.append(math_run(sup, normal=sup in {"exp", "slew", "sep"}))
            script.append(above)
        math.append(script)
    paragraph._p.append(math)
    return paragraph


def citation(text, *links):
    paragraph = para(text, "Reference Entry")
    paragraph.add_run(" ")
    for index, (label, url) in enumerate(links):
        if index:
            paragraph.add_run(" · ")
        link(paragraph, label, url)


title = "Lập lịch quan sát tại Đài thiên văn Keck"
doc.core_properties.title = title
doc.core_properties.subject = "Bản trình bày bài toán Traveling Telescope Problem"
doc.core_properties.keywords = "Traveling Telescope Problem, Keck I, tối ưu rời rạc, quy hoạch nguyên"
doc.add_paragraph(title, "Title")
doc.add_paragraph("Traveling Telescope Problem", "Subtitle")
para("Bản trình bày môn Tối ưu rời rạc", "Report Note")

h2("Phát biểu bài toán")
para("Đề tài trình bày bài toán Traveling Telescope Problem của Handley, Petigura và Mišić, đăng trên The Astronomical Journal năm 2024. Cho một kính thiên văn, một khung giờ trong đêm và danh sách lượt quan sát được yêu cầu. Mỗi lượt có mục tiêu, khoảng thời gian có thể quan sát và thời lượng phơi sáng. Cần quyết định chọn những lượt nào, thực hiện theo thứ tự nào và bắt đầu lúc nào. Mô hình ưu tiên hoàn thành nhiều lượt nhất, rồi giảm tổng thời gian chuyển hướng kính. [1]")
para("Bối cảnh ứng dụng là đo quang phổ các ngôi sao trong chương trình tìm kiếm ngoại hành tinh bằng phương pháp Doppler. Kính phải đổi hướng sau mỗi lượt và tại một thời điểm chỉ thực hiện được một lượt. Một thứ tự có thời gian chuyển ngắn vẫn có thể bỏ lỡ một mục tiêu sắp ra khỏi vùng kính có thể trỏ tới. [1]")

h2("Đầu vào và đầu ra")
table(("Thành phần", "Nội dung"), [
    ("Đầu vào", "Giờ bắt đầu và kết thúc đêm quan sát, danh sách mục tiêu, thời lượng phơi sáng, cửa sổ khả dụng, thời gian chuyển kính theo cặp mục tiêu và thời điểm."),
    ("Đầu ra", "Danh sách lượt được chọn theo thứ tự, giờ bắt đầu và kết thúc mỗi lượt, số lượt xếp được và tổng thời gian chuyển kính."),
], (1.36, 5.44))

h2("Thuật ngữ")
para("**Lượt quan sát** là một lần ghé mục tiêu theo yêu cầu của lịch. Một lượt có thể gồm nhiều lần phơi sáng. **Cửa sổ khả dụng** là khoảng mà kính có thể quan sát mục tiêu. **Slew** là thao tác chuyển hướng kính từ một mục tiêu sang mục tiêu kế tiếp. Trong bài báo, thời điểm rời mục tiêu là mốc hoàn tất lượt quan sát dùng để tính thời gian chuyển sang mục tiêu tiếp theo. [1, 2]")
para("Ví dụ thực hành trong bản trình bày dùng dữ liệu và cấu hình Keck I do nhóm tác giả công bố. [2, 3]", "Report Note")

page("Dữ liệu cho đêm quan sát Keck I")
h2("Hai tệp đầu vào của tác giả")
para("Tệp TKStargets.csv có 86 dòng mục tiêu của TESS–Keck Survey trong phiên bản dùng ở đây. Một dòng yêu cầu hai lượt trong đêm, nên tổng số lượt được yêu cầu là 87. Tệp inputs.txt đặt kính là Keck I và khung giờ 07:00–14:00 UTC ngày 11/02/2024, tương ứng 21:00 ngày 10/02 đến 04:00 ngày 11/02 tại Hawaiʻi. Khoảng quan sát dài 420 phút. [2, 3]")
table(("Trường trong CSV", "Vai trò"), [
    ("Starname", "Tên sao mục tiêu."),
    ("RA, Dec", "Xích kinh và xích vĩ, nhập theo độ thập phân."),
    ("Exposure Time", "Thời lượng một lần phơi sáng, tính bằng giây."),
    ("Exposures Per Visit", "Số lần phơi sáng trong một lượt."),
    ("Visits In Night", "Số lượt được yêu cầu trong đêm."),
    ("Intra_Night_Cadence", "Khoảng cách tối thiểu giữa các lượt lặp của cùng sao, tính bằng giờ."),
    ("Priority", "Điểm ưu tiên mà mã mẫu dùng cho lượt quan sát."),
], (2.34, 4.46))

h2("Từ tọa độ đến cửa sổ và thời gian chuyển")
para("Mã của tác giả dùng tọa độ mục tiêu, vị trí Keck I và giờ quan sát để tính độ cao cùng phương vị theo thời gian. Sau đó mã áp dụng các giới hạn trỏ kính để dựng cửa sổ khả dụng. Dù xích kinh và xích vĩ của mỗi mục tiêu được giữ cố định trong bảng, độ cao và phương vị của nó vẫn thay đổi theo giờ quan sát. Vì thế một cặp mục tiêu có thể cần thời gian chuyển khác nhau ở đầu và cuối đêm. [1, 4]")
para("Bài báo chia đêm thành M khoảng. Trong mỗi khoảng m, ước lượng chuyển từ i sang j được ghi thành một hệ số cố định. Cách này giữ hệ số chuyển ở dạng dữ liệu đầu vào cho MILP và vẫn cho phép giờ quan sát là biến liên tục. [1]")
para("README ghi 85 mục tiêu. Các số 86 và 87 ở trên được đếm trực tiếp từ tệp CSV của phiên bản dùng cho bản trình bày. [2, 3]", "Report Note")

page("Mô hình toán và ràng buộc đường đi")
h2("Tham số và biến quyết định")
para("Đánh số các nút quan sát từ 1 đến N và thêm hai nút giả 0 và N+1 làm đầu, cuối lịch. Trong mô hình cơ bản, một nút ứng với một mục tiêu cần ghé một lần. Với yêu cầu lặp, mỗi lượt tương ứng với một nút. Các cung hợp lệ đi từ nút đầu tới một nút thực, giữa hai nút thực khác nhau, hoặc từ nút thực tới nút cuối. Thời gian chuyển liên quan đến hai nút giả được đặt bằng 0. [1]")
table(("Ký hiệu", "Ý nghĩa"), [
    ("τᵢᵉˣᵖ", "Thời lượng hoàn thành lượt ở nút i."),
    ("τᵢⱼₘˢˡᵉʷ", "Thời gian chuyển từ i sang j khi rời i trong khoảng m."),
    ("wₘ, wₘ₊₁", "Hai mốc biên của khoảng m. Các mốc tính từ đầu khung quan sát."),
    ("[tᵢᵉ, tᵢˡ]", "Cửa sổ kết thúc lượt i, từ lúc mục tiêu khả dụng cộng thời lượng lượt, đến lúc hết khả dụng hoặc hết khung quan sát."),
    ("Yᵢ ∈ {0, 1}", "Bằng 1 nếu thực hiện lượt quan sát i."),
    ("Xᵢⱼₘ ∈ {0, 1}", "Bằng 1 nếu sau i kính chuyển thẳng sang j và rời i trong khoảng m."),
    ("tᵢ, tᵢⱼₘ ≥ 0", "tᵢ là giờ kết thúc lượt i. tᵢⱼₘ bằng tᵢ khi cung và khoảng tương ứng được chọn, bằng 0 ở các trường hợp còn lại."),
], (1.45, 5.35))

h2("Tạo một đường đi qua các lượt được chọn")
equation("Σ_{j,m} X_{0jm} = 1       Σ_{i,m} X_{i,N+1,m} = 1")
para("Có đúng một cung rời nút đầu và đúng một cung tới nút cuối. Hai tổng xét các cung nối với nút quan sát thực. [1, phương trình 2–3]", "Math Explanation")
equation("Σ_{j,m} X_{ijm} = Y_{i} = Σ_{j,m} X_{jim}")
para("Áp dụng cho mỗi nút quan sát i, với tổng chạy qua các cung hợp lệ. Khi Yᵢ bằng 1, nút i có một cung vào và một cung ra. Khi Yᵢ bằng 0, đường đi bỏ qua i. Ràng buộc trình tự ở trang sau buộc thời gian tăng trên từng cung giữa hai lượt, qua đó loại vòng tách rời. [1, phương trình 4–5 và 7]", "Math Explanation")

page("Ràng buộc thời gian và hàm mục tiêu")
h2("Gắn giờ rời mục tiêu với cung được chọn")
equation("t_{i} = Σ_{j,m} t_{ijm}     [và]     w_{m} X_{ijm} ≤ t_{ijm} ≤ w_{m+1} X_{ijm}")
para("Áp dụng đẳng thức cho mỗi nút có cung ra và bất đẳng thức cho mỗi cung, khoảng thời gian. Khi Xᵢⱼₘ bằng 0, biến tᵢⱼₘ bị buộc về 0. Khi Xᵢⱼₘ bằng 1, tᵢⱼₘ trùng với tᵢ và nằm trong khoảng m. Cặp ràng buộc diễn tả quan hệ này bằng biểu thức tuyến tính. [1, phương trình 6 và 8]", "Math Explanation")

h2("Bảo đảm đủ thời gian chuyển và quan sát")
equation("t_{j} ≥ Σ_{i,m} ( t_{ijm} + ( τ_{ijm}^{slew} + τ_{j}^{exp} ) X_{ijm} )")
para("Áp dụng cho mỗi nút nhận cung, gồm nút cuối với thời lượng bằng 0. Với cung i → j được chọn, lượt j chỉ có thể kết thúc sau khi kính rời i, chuyển sang j và hoàn thành thời lượng ở j. Dấu ≥ cho phép kính chờ khi cần. [1, phương trình 7]", "Math Explanation")
equation("t_{i}^{e} Y_{i} ≤ t_{i} ≤ t_{i}^{ℓ} Y_{i}")
para("Áp dụng cho mỗi nút quan sát i. Lượt được chọn phải kết thúc trong cửa sổ khả dụng. Giờ bắt đầu lượt bằng tᵢ trừ thời lượng lượt. [1, phương trình 9]", "Math Explanation")

h2("Ưu tiên số lượt rồi giảm thời gian chuyển")
equation("[Tối đa hóa]    Σ_{i} Y_{i} − C Σ_{i,j,m} τ_{ijm}^{slew} X_{ijm}")
para("Các tổng trong mục tiêu chỉ tính các nút quan sát thực. Tác giả chọn C đủ nhỏ để phần phạt chuyển kính luôn nhỏ hơn 1. Khi thêm được một lượt, phần thưởng tăng 1. Nếu hai lịch có cùng số lượt, lịch có tổng thời gian chuyển ngắn hơn đạt điểm cao hơn. [1, phương trình 10]", "Math Explanation")
para("Trong bộ thực nghiệm tại Mục III, tác giả cố định Yᵢ = 1 cho mọi mục tiêu và tối thiểu hóa tổng thời gian chuyển. Đó là cấu hình của các bảng kết quả trong bài. Bản demo Keck I minh họa biến thể có chọn lượt và dùng điểm Priority theo tùy chọn được nêu ở Mục II.5. [1, 4]", "Report Note")

page("Ví dụ giải thích và kế hoạch trình bày")
h2("Vì sao thời điểm chuyển kính ảnh hưởng đến lịch")
para("Ví dụ tính tay dùng phút kể từ đầu khung quan sát. Chia khung thành hai khoảng 0–30 và 30–60. Lượt B kéo dài 6 phút và phải kết thúc chậm nhất ở phút 40. Giả sử A có thể kết thúc ở phút 28 hoặc phút 31. Thời gian chuyển A → B ước lượng là 8 phút ở khoảng đầu và 2 phút ở khoảng sau.")
table(("Giờ rời A", "Thời gian chuyển", "B kết thúc sớm nhất", "Khả thi"), [
    ("Phút 28", "8 phút", "28 + 8 + 6 = 42", "Vượt phút 40"),
    ("Phút 31", "2 phút", "31 + 2 + 6 = 39", "Trong cửa sổ"),
], (1.31, 1.54, 2.0, 1.95), centered=(0, 1, 2))
para("Hai cách xếp đều đi theo thứ tự A → B. Mô hình phải chọn cả giờ rời A để biết lượt B có thể được đưa vào lịch hay không.", "Report Note")

h2("Quan sát lặp trong cùng đêm")
equation("t_{i} ≥ t_{i−1} + Y_{i} τ_{i}^{sep}")
para("Áp dụng cho từng lượt sau i của cùng một sao, với lượt ngay trước đó được đánh số i−1. Biểu thức viết gọn phương trình B3 nhờ đẳng thức xác định tᵢ. Khoảng cách tối thiểu đo giữa hai giờ kết thúc. Các mục tiêu khác có thể xen vào giữa. Trong tệp hướng dẫn, TOI-509 yêu cầu hai lượt, cách nhau ít nhất hai giờ. [1, 3]", "Math Explanation")

h2("Trình bày kết quả trên dữ liệu của tác giả")
para("Giải thích đầu vào Keck I, chỉ ra X chọn thứ tự còn t xác định thời điểm. Sau đó trình bày lịch theo dòng thời gian, số lượt được xếp, tổng thời gian chuyển và trạng thái bộ giải. Kiểm tra giờ bắt đầu, giờ kết thúc, cửa sổ khả dụng và khoảng cách giữa các lượt lặp. Khi bộ giải dừng sớm, báo lịch khả thi tốt nhất cùng cận hoặc độ chênh tối ưu nếu có. [1, 2, 4]")
para("Kết quả lưu sẵn trong kho tác giả ghi nhận 52 lượt được xếp trên 87 lượt yêu cầu, với khoảng 389,12 phút phơi sáng và 23,85 phút chuyển kính theo báo cáo. Lần giải này kéo dài khoảng 300 giây. Có thể dùng tệp thứ tự quan sát để minh họa đầu ra. [5]", "Report Note")
para("Kịch bản trên dùng dữ liệu hướng dẫn công khai. Các bảng trong bài sử dụng 360 trường hợp thử được sinh từ danh sách California Legacy Survey, với số lượng mục tiêu, độ dài đêm và cách chia khoảng khác nhau. [1, 3]", "Report Note")

page("Triển khai và tài liệu tham khảo")
h2("Kiến thức vận dụng trong học phần")
para("**Đồ thị có hướng và bảo toàn luồng.** Mục tiêu quan sát là các nút, còn cung mô tả việc chuyển kính. Các biến nhị phân xác định một đường đi có thứ tự qua các mục tiêu được chọn.")
para("**Quy hoạch nguyên và tuyến tính hóa.** X và Y là biến nhị phân, còn thời điểm t là biến liên tục. Các ràng buộc theo mốc biên liên kết việc chọn cung với giờ rời mục tiêu và giữ cho mô hình có dạng tuyến tính.")
para("**Nhánh cận và đánh giá nghiệm.** Cận và nghiệm khả thi cho biết bộ giải đã tiến gần tối ưu đến đâu. Bài báo cũng mô tả tìm kiếm cục bộ bằng đổi chỗ hai mục tiêu ở Phụ lục C. Khi so sánh với thực nghiệm của bài, cần dùng cùng điều kiện về số lượt bắt buộc và cùng hàm mục tiêu. [1]")

h2("Điều kiện chạy mã mẫu")
para("Mã công khai dùng Gurobi. Trong phiên bản đã đối chiếu, script bin/runTTP.py gọi hàm đọc danh sách với một tham số, trong khi hàm hiện nhận thêm kính và hai mốc giờ. Lời gọi hàm tạo mô hình trong script cũng cần đồng bộ với chữ ký hiện tại. Cần sửa hai chỗ tích hợp này trước khi chạy qua script. [2, 4]")

h2("Nguồn")
citation("[1] Handley, L. B., Petigura, E. A., và Mišić, V. V. (2024). Solving the Traveling Telescope Problem with Mixed-integer Linear Programming. The Astronomical Journal, 167(1), 33.",
         ("Bản tạp chí", "https://doi.org/10.3847/1538-3881/ad0dfb"), ("Toàn văn mở", PAPER))
citation("[2] Kho mã ttpsolver của tác giả.", ("GitHub", REPO))
citation("[3] Hai tệp đầu vào của ví dụ Keck I.",
         ("CSV danh sách mục tiêu", f"{RAW}/tutorial/TKStargets.csv"),
         ("Khung giờ và tên kính", f"{RAW}/tutorial/inputs.txt"))
citation("[4] Mã xử lý dữ liệu và mô hình trong kho tác giả.",
         ("Script demo", f"{REPO}/blob/{REVISION}/bin/runTTP.py"),
         ("Hàm đọc dữ liệu", f"{REPO}/blob/{REVISION}/ttp/formatting.py"),
         ("Mô hình", f"{REPO}/blob/{REVISION}/ttp/model.py"),
         ("Giới hạn Keck I", f"{REPO}/blob/{REVISION}/ttp/telescope.py"))
citation("[5] Kết quả ví dụ Keck I đã lưu trong kho tác giả.",
         ("Thống kê", f"{RAW}/tutorial/outputs/TTPstatistics.txt"),
         ("Thứ tự quan sát", f"{RAW}/tutorial/outputs/ObserveOrder_2024-02-11.txt"))

doc.save(OUT)
with ZipFile(OUT) as archive:
    assert archive.testzip() is None
    document = archive.read("word/document.xml").decode()
    assert document.count("<m:oMath>") == 7
    assert document.count("<w:tbl>") == 4
    assert document.count("<w:pageBreakBefore") == 5
    assert "Hà Nội" not in document and "20 giờ" not in document
print(OUT)
