# Đáp án quiz: evalkit

Chỉ đọc file này **sau khi** đã tự trả lời. Mọi output dưới đây đã được chạy thật trên code hiện tại (2026-11-06, sau Phase N và O).

---

## Phần B: evalkit

### Câu 7
Output:
```
cat
1.0
0.0
0.0
0.571
```

1. `normalize_text("The Cat!")` → `cat`: chuyển chữ thường, bỏ mạo từ "the", bỏ dấu câu.
2. `"the cat."` và `"Cat"` đều chuẩn hoá thành `cat`, nên khớp (1.0).
3. `"The"` và `"A"`: trước đây cả hai bị chuẩn hoá thành chuỗi rỗng nên **khớp sai**. Sau khi sửa, nếu bỏ mạo từ xong mà rỗng thì giữ lại mạo từ, nên "the" ≠ "a", ra 0.0. Lỗi này chỉ lộ ra khi so từng câu với HELM.
4. `"14.0"` và `"14"` khác chuỗi nên exact match = 0. Đây là lý do toán học dùng `numeric_match` thay vì exact match.
5. F1: dự đoán có 4 từ {the, black, cat, sat}, đáp án có 3 từ {a, cat, sat}. Trùng 2 từ (cat, sat). Precision = 2/4, recall = 2/3, F1 = 2·P·R/(P+R) = **0.571**.

### Câu 8
Output:
```
0.6 0.355 0.8     # n=20,  rộng 0.445
0.6 0.555 0.647   # n=400, rộng 0.092
```

- **(a)** n=20 rộng hơn.
- **(b)** Rộng hơn khoảng **4.8 lần**, gần với $\sqrt{400/20} = \sqrt{20} \approx 4.5$.
- **(c)** **Không.** 0.7 nằm trong CI [0.355, 0.8] của model kia. Với 20 câu, chênh lệch 10 điểm vẫn có thể chỉ là may rủi.

Liên hệ dự án: power analysis cho thấy cần khoảng **1.093 câu** mới thấy được chênh lệch nhỏ.

### Câu 9
Output:
```
diff = 0.2
CI = 0.0 0.5
wins/losses/ties = 2 0 8
sign_p = 0.5
```

- **(a)** 2 câu A thắng, 0 câu A thua, 8 câu hoà.
- **(b)** CI là [0.0, 0.5], **chạm 0**.
- **(c)** **Chưa kết luận được.** Chênh lệch 20 điểm nghe lớn, nhưng nó đến từ **chỉ 2 câu**. Sign test cho p = 0.5: nếu hai model ngang nhau, xác suất A thắng cả 2 câu khác biệt là (1/2)² · 2 = 0.5.

Bài học: so sánh **theo cặp** cho thấy bằng chứng thật nằm ở các câu hai model trả lời khác nhau, không nằm ở chênh lệch trung bình.

### Câu 10
Output: `[0.03, 0.06, 0.06]`

- **(a)** Sắp tăng dần: 0.01, 0.03, 0.04.
  - 0.01 × 3 = 0.03
  - 0.03 × 2 = 0.06
  - 0.04 × 1 = 0.04, nhưng lấy max lũy tiến với 0.06, nên ra 0.06

  Trả lại theo thứ tự gốc: [0.03, 0.06, 0.06].
- **(b)** Trước: **3 cặp** < 0.05. Sau: chỉ **1 cặp**.

Lý do: so 3 cặp thì cơ hội "ăn may" một kết quả có ý nghĩa tăng gần gấp 3. Holm bù cho điều đó. Code: `holm_bonferroni` trong `~/Desktop/tue/coding/evalkit/src/evalkit/aggregate.py`.

### Câu 11
- **(a)** Ít hơn nhiều. Các câu cùng đoạn văn có kết quả giống nhau, nên bằng chứng độc lập gần với **20 đoạn** hơn là 400 câu.
- **(b)** SE thường **quá nhỏ**.
- **(c)** Bạn sẽ quá tự tin: CI quá hẹp, và dễ kết luận "có khác biệt" khi thật ra không có.

Liên hệ dự án: mô phỏng ở Phase I cho thấy với ICC 0.3, CI thường chỉ phủ 78–82% thay vì 95%. Clustered SE sửa được điều này khi có đủ cụm. **Giới hạn cũ và cách sửa:** với ít cụm (20), SE cụm theo công thức Miller vẫn phủ thiếu (0.915–0.936 trong stats-check đầu tiên), vì chính SE cũng là ước lượng từ 20 cụm. Từ Phase O, `clustered_se` mặc định có hiệu chỉnh CR1: nhân SE với $\sqrt{C/(C-1)}$ và dùng phân vị $t_{C-1}$ thay cho 1.96. Quy tắc đăng ký trước đạt trên ba seed mới: số ô phủ thiếu trên 72 ô giảm 29 → 1, 34 → 2, 29 → 1, không có ô phủ thừa (`small_sample=False` cho lại công thức Miller).

---

