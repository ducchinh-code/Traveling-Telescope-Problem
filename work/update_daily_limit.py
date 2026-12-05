from copy import deepcopy
from pathlib import Path
import re
import shutil

from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn


root = Path(__file__).resolve().parents[1]
source = root / "De-tai-toi-uu-lich-quan-sat-ngoai-hanh-tinh-Ha-Noi.docx"
candidate = root / "work" / "daily-limit.docx"
document = Document(source)
original = Document(source)
paragraphs = document.paragraphs


def set_text(index, text):
    paragraph = paragraphs[index]
    paragraph.clear()
    for number, part in enumerate(text.split("**")):
        paragraph.add_run(part).bold = True if number % 2 else None


edits = {
    2: "Trong đợt quan sát 14 ngày tại Hà Nội, nên chọn những ngoại hành tinh nào và xếp ca theo thứ tự nào khi mỗi đêm có giới hạn thời gian sử dụng kính riêng? Đề tài xây dựng mô hình quy hoạch tuyến tính nguyên hỗn hợp (MILP), dùng thuộc tính từ NASA Exoplanet Archive, cửa sổ dự báo từ Swarthmore Transit Finder và thời gian chuyển kính phụ thuộc vào cặp mục tiêu liên tiếp. [1–3, 11]",
    7: "**Đầu vào.** Thuộc tính và nhóm khoa học của hành tinh, các ca quá cảnh khả thi, tọa độ mục tiêu, thời gian chuyển kính ước tính, giới hạn thời gian của từng đêm và số lần quan sát cần có cho mỗi hành tinh.",
    8: "**Đầu ra.** Thứ tự quan sát theo đêm, các mốc bắt đầu và kết thúc, số phút quan sát và chuyển kính trong từng đêm, điểm từng nhóm và điểm toàn lịch.",
    10: "Bản thí điểm dùng một kính giả định tại Hà Nội (21,03° Bắc, 105,85° Đông), trong đợt 14 ngày bắt đầu từ 15/11/2026. Mỗi đêm n có hạn mức Bₙ phút dành cho quan sát và chuyển kính. Hạn mức được nhập theo điều kiện sử dụng kính và có thể khác giữa các đêm. Mô hình chính cần một lượt đầy đủ cho mỗi hành tinh được chọn. Phần mở rộng thử yêu cầu hai lượt ở hai đêm khác nhau.",
    24: "Tạo ba họ nhóm từ tập hành tinh đủ điều kiện có ít nhất một phương án khả thi. Dùng hai ngưỡng phân vị 1/3 và 2/3 để tạo tối đa ba khoảng trên mỗi trục, gộp các ngưỡng trùng và bỏ nhóm rỗng. Giữ nguyên ngưỡng và thành viên nhóm khi so sánh các thuật toán hoặc các mức giới hạn thời gian theo đêm.",
    48: "Chia ca theo đêm quan sát địa phương, với ca sau nửa đêm thuộc đêm đã bắt đầu từ chiều hôm trước. So sánh thời gian bằng mốc UTC đầy đủ. Gọi sₐ, fₐ là mốc bắt đầu và kết thúc ca a, dₐ là thời lượng ca gồm cả đo nền, tính theo phút. Với hai ca trong cùng đêm, chỉ tạo cung a → b nếu điều kiện dưới đây thỏa.",
    52: "Ràng buộc luồng và thời gian từng đêm",
    58: "Áp dụng cho mọi đêm n. Rₙ là các cung giữa hai ca thực trong đêm, còn Bₙ là hạn mức phút sử dụng kính của đêm đó. Tổng gồm thời lượng ca và chuyển kính giữa các ca liên tiếp, với khoảng chờ để trống. Đêm nghỉ có Bₙ = 0. Nếu kính có giờ mở và đóng riêng, chỉ giữ các ca nằm trọn trong khung sử dụng đó.",
    60: "Ví dụ tính tay với hai giờ mỗi đêm",
    61: "Giả sử mỗi đêm được dùng kính tối đa hai giờ, có sáu nhóm cùng trọng số 1 và ba hành tinh, mỗi hành tinh có một ca. Các ca trong ví dụ dài hai giờ nên mỗi đêm xếp tối đa một ca, và không phát sinh lượt chuyển kính giữa hai ca.",
    62: "Tham lam theo điểm tăng thêm mỗi giờ chọn A trước vì A đạt 2,7 điểm trong hai giờ, so với 2,4 điểm của B hoặc C. Sau đó C trùng giờ với A. Thêm B chỉ tăng 0,3 điểm do ba nhóm đầu bão hòa, đưa lịch A + B lên 3,0. Lịch B + C đạt **4,8 điểm**, là tối ưu trong ví dụ và dùng hai giờ ở mỗi đêm.",
    66: "**Đồ thị có hướng và luồng.** Cung biểu diễn việc hai ca có thể nối tiếp. Bảo toàn một đơn vị luồng từ đầu đến cuối đêm biến tập ca đã chọn thành một đường đi. Điểm bao phủ và yêu cầu đủ lượt của từng hành tinh liên kết các lịch theo đêm. [8, 9, 11]",
    67: "**Thuật toán tham lam.** Ở bản một lượt cho mỗi hành tinh, chèn ca khả thi có điểm tăng thêm trên số phút tăng thêm lớn nhất. Tính lại thời gian chuyển kính vì việc chèn một ca thay đổi các cung liền kề. Sau khi chèn, cập nhật điểm nhóm và số phút đã sử dụng của đêm tương ứng. [6]",
    70: "Dùng cùng tập ca đã lọc, cùng trọng số và cùng bộ hạn mức Bₙ theo đêm. Dựng mô hình bằng PuLP. Giải cả hai cấu hình MILP với cùng bộ giải và giới hạn thời gian. Ghi rõ hạn mức từng đêm trong cấu hình thực nghiệm.",
    71: "Đem lịch chuyển tức thời đối chiếu với thời gian chuyển theo góc. Đếm các cặp liền nhau thiếu thời gian và kiểm tra lại tổng phút trong từng đêm sau khi cộng thời gian chuyển kính. Sau đó lập lịch lại và đo mức thay đổi điểm bao phủ. Có thể so sánh các mức hạn mức theo đêm, ghi rõ giá trị cho mỗi kịch bản.",
    73: "Trong một lượt chạy riêng, đặt rᵢ = 2 cho một nhóm mục tiêu đã xác định trước, chẳng hạn các mục tiêu ưu tiên có ít nhất hai đêm khả thi. Dùng cùng điểm nhóm và cùng hạn mức từng đêm để đo việc yêu cầu đủ lượt ảnh hưởng đến số hành tinh hoàn thành và độ bao phủ ra sao. Ghi rõ tiêu chí chọn nhóm quan sát lặp.",
    75: "Đối chiếu từng ca với cửa sổ dữ liệu, kiểm tra mọi cặp ca liền nhau và tính lại số phút sử dụng của từng đêm để đối chiếu Bₙ. Với quan sát lặp, kiểm tra số lượt và đêm của từng hành tinh. Tính lại điểm trực tiếp từ danh sách đã chọn. Dùng vét cạn trên ví dụ nhỏ để đối chiếu nghiệm. Nếu bộ giải dừng sớm, báo trạng thái, nghiệm khả thi tốt nhất và khoảng cách tới cận nếu có.",
}

assert paragraphs[2].text.startswith("Với 20 giờ")
assert paragraphs[57].style.name == "Equation Line"
for index, text in edits.items():
    set_text(index, text)


def math_run(text):
    run = OxmlElement("m:r")
    value = OxmlElement("m:t")
    value.set(qn("xml:space"), "preserve")
    value.text = text
    run.append(value)
    return run


math_paragraph = paragraphs[57]
math_paragraph.clear()
equation = OxmlElement("m:oMath")
expression = "Σ_{a∈Aₙ} d_{a} z_{a} + Σ_{(a,b)∈Rₙ} τ_{ab} u_{ab} ≤ B_{n}     (∀ n ∈ N)"
for match in re.finditer(r"([A-Za-zΣτ])_\{([^}]+)\}|([^A-Za-zΣτ]+|[A-Za-zΣτ])", expression):
    base, index, plain = match.groups()
    if base:
        subscript = OxmlElement("m:sSub")
        main, sub = OxmlElement("m:e"), OxmlElement("m:sub")
        main.append(math_run(base))
        sub.append(math_run(index))
        subscript.extend([main, sub])
        equation.append(subscript)
    else:
        equation.append(math_run(plain))
math_paragraph._p.append(equation)

table_cell = document.tables[4].rows[2].cells[1]
table_cell.paragraphs[0].clear().add_run(
    "Dùng thời gian chuyển ước tính cho từng cung, tính vào hạn mức của từng đêm."
)

candidate.parent.mkdir(exist_ok=True)
document.save(candidate)
checked = Document(candidate)
texts = "\n".join(p.text for p in checked.paragraphs)
all_text = texts + "\n" + "\n".join(c.text for t in checked.tables for row in t.rows for c in row.cells)
assert not re.search(r"20 giờ|1\.200|10 và 40|ngân sách bốn giờ|Ngân sách chung", all_text)
assert len(checked.paragraphs) == len(original.paragraphs)
assert len(checked.tables) == len(original.tables)
assert len(checked.element.xpath(".//m:oMath")) == 8
assert all(checked.paragraphs[i]._p.xml == p._p.xml for i, p in enumerate(original.paragraphs)
           if i not in edits and i != 57)
assert sum(1 for x in checked.part.rels.values() if x.is_external) == sum(
    1 for x in original.part.rels.values() if x.is_external
)
math_text = "".join(n.text or "" for n in checked.paragraphs[57]._p.iter(qn("m:t")))
assert "a∈Aₙ" in math_text and "(a,b)∈Rₙ" in math_text and "Bn" in math_text and "∀ n ∈ N" in math_text
assert "_{" not in math_text
backup = candidate.parent / "before-daily-limit.docx"
if not backup.exists():
    shutil.copy2(source, backup)
print(f"Updated {len(edits)} paragraphs, one equation, one table cell.")
print(candidate)
