# Quiz: evalkit

Cách làm mỗi câu:

1. Đọc code, **dự đoán output** và viết câu trả lời ra giấy. Không chạy trước.
2. Chạy lệnh `Chạy thử` để kiểm tra.
3. Mở `answers.md` để đọc giải thích. Chỉ mở **sau khi** đã tự trả lời.

Mọi lệnh đều chạy offline, 0 USD. Copy nguyên khối lệnh vào Terminal.

Chấm điểm: mỗi câu 1 điểm. 13–16 điểm: hiểu chắc. 9–12: hiểu phần lớn, đọc lại các câu sai. Dưới 9: làm lại lộ trình tuần 1–3.

---

## Phần B: evalkit (đánh giá)

### Câu 7. Exact match chuẩn hoá chữ thế nào?

```python
from evalkit.metrics.classical import exact_match
from evalkit.metrics.classical import f1_score
from evalkit.metrics.classical import normalize_text

print(normalize_text("The Cat!"))
print(exact_match("the cat.", ["Cat"]))
print(exact_match("The", ["A"]))
print(exact_match("14.0", ["14"]))
f1 = f1_score("the black cat sat", ["a cat sat"])
print(round(f1, 3))
```

Dự đoán cả 5 dòng.
- Gợi ý cho dòng 3: đây chính là lỗi mình đã sửa sau khi so với HELM.
- Gợi ý cho dòng 5: F1 của evalkit **không** bỏ mạo từ.

Chạy thử:
```bash
cd ~/Desktop/tue/coding/evalkit && uv run --offline python - <<'EOF'
from evalkit.metrics.classical import exact_match
from evalkit.metrics.classical import f1_score
from evalkit.metrics.classical import normalize_text

print(normalize_text("The Cat!"))
print(exact_match("the cat.", ["Cat"]))
print(exact_match("The", ["A"]))
print(exact_match("14.0", ["14"]))
f1 = f1_score("the black cat sat", ["a cat sat"])
print(round(f1, 3))
EOF
```

---

### Câu 8. Cỡ mẫu và độ rộng khoảng tin cậy

```python
from evalkit.aggregate import bootstrap_mean_ci


def print_ci(sample):
    mean, low, high = bootstrap_mean_ci(sample)
    print(round(mean, 3), round(low, 3), round(high, 3))


small_sample = [1] * 12 + [0] * 8  # 12 đúng, 8 sai
large_sample = [1] * 240 + [0] * 160  # 240 đúng, 160 sai

print_ci(small_sample)
print_ci(large_sample)
```

Cả hai đều có accuracy 0.6.

Dự đoán:
- (a) CI nào rộng hơn?
- (b) Rộng hơn khoảng **bao nhiêu lần**? Gợi ý: sai số giảm theo $\sqrt{n}$.
- (c) Nếu model khác đạt 0.7 trên 20 câu, bạn có dám nói nó tốt hơn không?

Chạy thử:
```bash
cd ~/Desktop/tue/coding/evalkit && uv run --offline python - <<'EOF'
from evalkit.aggregate import bootstrap_mean_ci


def print_ci(sample):
    mean, low, high = bootstrap_mean_ci(sample)
    print(round(mean, 3), round(low, 3), round(high, 3))


small_sample = [1] * 12 + [0] * 8  # 12 đúng, 8 sai
large_sample = [1] * 240 + [0] * 160  # 240 đúng, 160 sai

print_ci(small_sample)
print_ci(large_sample)
EOF
```

---

### Câu 9. So sánh theo cặp: A có thật sự hơn B?

```python
from evalkit.aggregate import paired_comparison

# mỗi phần tử là 1 câu hỏi: 1 = đúng, 0 = sai
model_a = [1, 1, 0, 1, 1, 0, 1, 1, 1, 0]
model_b = [1, 0, 0, 1, 1, 0, 1, 0, 1, 0]

result = paired_comparison(model_a, model_b)
print("diff =", result.diff)
print("CI =", result.diff_ci_lo, result.diff_ci_hi)
print("wins/losses/ties =", result.wins, result.losses, result.ties)
print("sign_p =", result.sign_p)
```

A hơn B 20 điểm phần trăm.

Dự đoán:
- (a) Có bao nhiêu câu A đúng mà B sai (`wins`)? Bao nhiêu câu B đúng mà A sai (`losses`)? Bao nhiêu câu hoà (`ties`)?
- (b) CI của chênh lệch có chứa 0 không?
- (c) Kết luận được "A tốt hơn B" chưa?

Chạy thử:
```bash
cd ~/Desktop/tue/coding/evalkit && uv run --offline python - <<'EOF'
from evalkit.aggregate import paired_comparison

# mỗi phần tử là 1 câu hỏi: 1 = đúng, 0 = sai
model_a = [1, 1, 0, 1, 1, 0, 1, 1, 1, 0]
model_b = [1, 0, 0, 1, 1, 0, 1, 0, 1, 0]

result = paired_comparison(model_a, model_b)
print("diff =", result.diff)
print("CI =", result.diff_ci_lo, result.diff_ci_hi)
print("wins/losses/ties =", result.wins, result.losses, result.ties)
print("sign_p =", result.sign_p)
EOF
```

---

### Câu 10. Holm: so nhiều cặp cùng lúc

```python
from evalkit.aggregate import holm_bonferroni

p_values = [0.01, 0.04, 0.03]
print(holm_bonferroni(p_values))
```

Bạn so 3 cặp model và có 3 p-value. Ngưỡng là 0.05.

Dự đoán:
- (a) Tính 3 p-value sau khi điều chỉnh **bằng tay**. Công thức: sắp p tăng dần, nhân p nhỏ nhất với 3, p thứ hai với 2, p thứ ba với 1, rồi lấy max lũy tiến.
- (b) Trước khi điều chỉnh, mấy cặp "có ý nghĩa"? Sau khi điều chỉnh còn mấy cặp?

Chạy thử:
```bash
cd ~/Desktop/tue/coding/evalkit && uv run --offline python - <<'EOF'
from evalkit.aggregate import holm_bonferroni

p_values = [0.01, 0.04, 0.03]
print(holm_bonferroni(p_values))
EOF
```

---

### Câu 11. Không có code: clustered SE

Bạn có 400 câu hỏi, nhưng chúng chỉ đến từ 20 đoạn văn (mỗi đoạn 20 câu). Model hiểu đoạn nào thì thường đúng hầu hết câu của đoạn đó.

Câu hỏi:
- (a) Thật ra bạn có "400 mẩu bằng chứng độc lập" hay ít hơn?
- (b) SE tính theo cách thường (coi 400 câu độc lập) sẽ quá nhỏ hay quá lớn?
- (c) Hậu quả: bạn sẽ dễ kết luận sai theo hướng nào?

---

