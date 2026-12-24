# Hiểu sâu đánh giá mô hình qua evalkit

Trang này giải thích **tại sao** `evalkit` làm từng việc theo cách nó làm, không phải chỉ làm gì. Mỗi phần gắn một khái niệm với một hàm cụ thể trong `~/Desktop/tue/coding/evalkit/src/evalkit/`, một đoạn code đã chạy thật (kết quả in nguyên văn), và một con số mà dự án này đo được.

Quy ước:

- Mọi đoạn code chạy từ thư mục repo bằng `cd ~/Desktop/tue/coding/evalkit && uv run --offline python - <<'EOF' ... EOF`. Không cần mạng, không cần API key.
- Đoạn nào ghi "tiếp nối đoạn trên" dùng biến của đoạn đứng ngay trước; dán các đoạn đó vào cùng một heredoc. Các đoạn còn lại chạy độc lập.
- `[INFERENCE]` là suy luận của người viết, repo không đo trực tiếp.
- Con số "README / docs" là con số đã commit trong repo. Con số "tôi tự chạy" là con số tôi tính lại bằng đoạn code hiển thị ngay trên trang. Con số từ tài liệu khoa học luôn có nguồn đi kèm.
- Các câu hỏi Q7 đến Q11 của [bài quiz](quiz.md) (tính `normalize_text`, `bootstrap_mean_ci`, `paired_comparison`, `holm_bonferroni`, khái niệm clustered SE) không được lặp lại; trang này đi sâu hơn và chỉ rõ chỗ nối.

## 1. Một phép đánh giá là một thí nghiệm, và nó hỏng ở ba tầng

**Ý tưởng.** Khi bạn chạy một mô hình trên 240 bài toán và thấy 72.9% đúng, bạn không "đo" được năng lực của mô hình. Bạn đã rút một **mẫu** (sample, tập con ngẫu nhiên) từ một "vũ trụ" vô hạn các bài toán mà bạn quan tâm, rồi đếm. Một mẫu khác sẽ cho một con số khác. Mọi thứ trong `evalkit` xoay quanh việc nhớ điều đó. Tài liệu umbrella `~/Desktop/tue/coding/ai-engineering-capstones/docs/techniques/eval.md` chia lỗi thành ba tầng:

| Tầng | Câu hỏi | Lỗi điển hình | Module trong repo |
|---|---|---|---|
| Scoring (chấm điểm) | Mỗi câu trả lời được cho điểm đúng chưa? | chuẩn hoá chuỗi sai, F1 khác định nghĩa, pass@k lệch | `metrics/classical.py`, `metrics/helm_compat.py`, `metrics/code_exec.py`, `metrics/calibration.py` |
| Statistics (thống kê) | Con số này bất định đến mức nào, và hai mô hình có thật sự khác nhau không? | khoảng tin cậy quá hẹp, bỏ qua ghép cặp, quên hiệu chỉnh so sánh bội, quên cụm | `aggregate.py`, `clustered.py`, `ranking.py` |
| Validity (hiệu lực) | Điểm số có đo đúng thứ ta muốn nói không? | rò rỉ dữ liệu test (contamination), judge thiên vị, benchmark không đại diện | `judge.py`, `panel.py`, `contamination.py`, `mink.py`, `irt_subset.py` |

```mermaid
flowchart LR
    A["Câu trả lời của mô hình"] --> B["Tầng 1: chấm điểm<br/>EM, F1, pass@k, ECE"]
    B --> C["Điểm theo từng item"]
    C --> D["Tầng 2: thống kê<br/>CI, so sánh cặp, Holm,<br/>cụm, xếp hạng"]
    D --> E["Kết luận: A hơn B?"]
    F["Tầng 3: hiệu lực<br/>judge, contamination,<br/>benchmark có đại diện?"] -.-> A
    F -.-> E
```

Quy tắc phân tầng này có hệ quả thực tế: **sửa tầng 2 không cứu được tầng 1**. Phép đối chiếu từng item với HELM ở mục 2 là một ví dụ: lỗi nằm ở tầng chấm điểm, và không phép thống kê nào phát hiện được nó.

**Toán.** Mô hình nền: mỗi item $i$ cho một điểm $s_i$, ta báo cáo $\bar s = \frac1n\sum s_i$. Nếu các item là mẫu độc lập từ vũ trụ có phương sai $\sigma^2$ thì $\mathrm{SE}(\bar s) = \sigma/\sqrt n$. Trong repo này, hai giả định (độc lập, và $n$ đủ lớn để $\bar s$ gần chuẩn) lần lượt bị phá ở mục 3 và mục 7.

**Code.** Đoạn dưới rút 5 mẫu 20 item từ một vũ trụ có độ chính xác thật 0.6, rồi đo độ phân tán của $\bar s$.

```python
import numpy as np

rng = np.random.default_rng(0)
universe = rng.random(100_000) < 0.6  # vũ trụ 100k item, độ chính xác thật = 0.6


def sample_accuracy(sample_size):
    # rút một mẫu không hoàn lại rồi tính độ chính xác của mẫu đó
    sample = rng.choice(universe, size=sample_size, replace=False)
    return float(sample.mean())


def spread_of_accuracy(sample_size, repeats=4000):
    # độ lệch chuẩn của độ chính xác qua nhiều lần rút
    accuracies = []
    for i in range(repeats):
        accuracies.append(sample_accuracy(sample_size))
    return float(np.std(accuracies))


five_draws = []
for i in range(5):
    five_draws.append(round(sample_accuracy(20), 2))
print("5 mẫu cỡ 20:", five_draws)

for sample_size in (20, 400):
    measured = spread_of_accuracy(sample_size)
    formula = (0.6 * 0.4 / sample_size) ** 0.5
    print(
        "n =",
        sample_size,
        "| SD đo được:",
        round(measured, 4),
        "| sqrt(p(1-p)/n):",
        round(formula, 4),
    )
```

```
5 mẫu cỡ 20: [0.65, 0.6, 0.75, 0.6, 0.75]
n = 20 | SD đo được: 0.1115 | sqrt(p(1-p)/n): 0.1095
n = 400 | SD đo được: 0.024 | sqrt(p(1-p)/n): 0.0245
```

Cùng một mô hình, 5 lần rút, điểm nằm giữa 0.60 và 0.75. Độ lệch chuẩn đo được khớp công thức $\sqrt{p(1-p)/n}$. Muốn SE nhỏ đi $\sqrt{400/20}\approx 4.47$ lần thì phải tăng số item lên 20 lần (từ 20 lên 400): SE chỉ giảm theo căn bậc hai của $n$.

**Dự án đo được.** README ghi: trên 240 bài GSM8K, Qwen2.5-1.5B đạt 0.617 và 3B đạt 0.729. Hai con số này chỉ có nghĩa kèm khoảng tin cậy và phép so sánh cặp (mục 3 và mục 4).

**Khi nào hỏng.** Mô hình "một mẫu từ vũ trụ" mặc định coi vũ trụ là cố định. Nếu vũ trụ đã bị rò rỉ vào dữ liệu huấn luyện (mục 10), không có SE nào cứu được điểm số.

**Tự kiểm tra.** Nếu bạn gấp đôi số item từ 240 lên 480, SE giảm bao nhiêu lần? Vì sao tăng gấp bốn số item mới giảm SE một nửa?

## 2. Tầng chấm điểm

### 2.1 Exact match và lỗi "The" bằng "A"

**Ý tưởng.** Exact match (EM, khớp chính xác) cần chuẩn hoá chuỗi trước khi so: hạ chữ thường, bỏ dấu câu, bỏ mạo từ `a/an/the`. Việc bỏ mạo từ có một cái bẫy: câu trả lời của một bài trắc nghiệm có thể chính là chữ `A`. Quiz Q7 đã cho bạn tính `normalize_text`; ở đây là lý do lỗi tồn tại và vì sao nó chỉ lộ ra khi so từng item với HELM.

**Thuật toán.** Phiên bản cũ: `lower → xoá \b(a|an|the)\b → xoá dấu câu → gộp khoảng trắng`. Với đầu vào `"A"` và `"The"`, mạo từ bị xoá hết, cả hai thành chuỗi rỗng `''`, nên `"The"` bằng `"A"`. Bản sửa (commit `f49ef20`) thêm một dòng: nếu sau khi xoá mạo từ mà không còn gì, giữ nguyên mạo từ. Hàm nằm ở `~/Desktop/tue/coding/evalkit/src/evalkit/metrics/classical.py:15` đến `:27`.

```python
import re
import string

from evalkit.metrics.classical import exact_match
from evalkit.metrics.classical import normalize_text


def old_normalize(text):
    # bản trước commit f49ef20: xoá mạo từ rồi không kiểm tra chuỗi rỗng
    text = re.sub(r"\b(a|an|the)\b", " ", text.lower())
    kept_chars = []
    for char in text:
        if char not in string.punctuation:
            kept_chars.append(char)
    return " ".join("".join(kept_chars).split())


print("old The:", repr(old_normalize("The")))
print("old A  :", repr(old_normalize("A")))
print("new The:", repr(normalize_text("The")))
print("new A  :", repr(normalize_text("A")))
print("exact_match('The', ['A']) =", exact_match("The", ["A"]))
print("exact_match('the cat', ['cat']) =", exact_match("the cat", ["cat"]))
```

```
old The: ''
old A  : ''
new The: 'the'
new A  : 'a'
exact_match('The', ['A']) = 0.0
exact_match('the cat', ['cat']) = 1.0
```

Đoạn thứ hai chạy bộ chuẩn hoá và phép chấm trắc nghiệm của HELM với cùng hai đầu vào (chạy độc lập):

```python
from evalkit.metrics.helm_compat import helm_normalize_text
from evalkit.metrics.helm_compat import score_helm_multiple_choice

choices = ["Paris", "Rome"]
is_correct = [True, False]  # đáp án đúng là lựa chọn đầu, tức chữ "A"

print("HELM normalise 'The':", repr(helm_normalize_text("The")))
print("HELM normalise 'A'  :", repr(helm_normalize_text("A")))

for prediction in ("The", "A"):
    score = score_helm_multiple_choice("quasi_exact_match", prediction, choices, is_correct)
    print("HELM MCQ, pred", repr(prediction), "->", score)
```

```
HELM normalise 'The': ''
HELM normalise 'A'  : ''
HELM MCQ, pred 'The' -> 0.0
HELM MCQ, pred 'A' -> 1.0
```

Đoạn thứ hai cho thấy bộ chuẩn hoá của HELM vẫn có đặc tính cũ (`The` và `A` đều thành chuỗi rỗng). HELM không bị lỗi vì nó **ánh xạ chữ cái sang nội dung lựa chọn trước khi chấm** (`score_helm_multiple_choice`, `helm_compat.py:129`): `"The"` không phải một chữ cái hợp lệ, ánh xạ thành `None`, điểm 0.

**Dự án đo được.** `docs/results/helm-lite-metric-check.md` so từng item evalkit với HELM trên các lần chạy HELM Lite. Trước bản sửa, các kịch bản exact-match khớp item-by-item 99.7% đến 100%; sau bản sửa, 100%. Cả 23 điểm bất đồng đều là cùng một mẫu: `"The"` được tính đúng với đáp án `"A"`. Lỗi này nhỏ (dưới 0.3%) và không làm đảo thứ hạng, nên **không ai thấy nó nếu chỉ nhìn điểm trung bình**; chỉ phép so từng item với một cài đặt tham chiếu mới bắt được. Đó là lý do repo có bước "metric check" riêng.

**Khi nào hỏng / đánh đổi.** Bỏ mạo từ giúp khớp `"the Eiffel Tower"` với `"Eiffel Tower"` nhưng tạo va chạm khi đáp án chỉ gồm mạo từ. Cách chữa "giữ mạo từ khi rỗng" xử lý được `"A"`, `"An"`, `"The"` đứng một mình, không xử lý được trường hợp `"A"` đứng trong `"A or B"`. Chuẩn hoá luôn là một quy ước, không có quy ước đúng tuyệt đối.

**Tự kiểm tra.** `normalize_text("An")` trả về gì sau bản sửa? Viết một test hồi quy cho nó (xem Bài tập 1).

### 2.2 Token F1: multiset hay set

**Ý tưởng.** F1 theo token đo độ trùng giữa dự đoán và đáp án dựa trên các từ chung. Câu hỏi nhỏ nhưng quyết định kết quả: nếu một từ xuất hiện ba lần trong dự đoán, ta đếm ba lần (multiset, đa tập) hay một lần (set, tập)?

**Toán.** Với $c$ là số token chung, $P = c/|pred|$, $R = c/|gold|$, $F_1 = 2PR/(P+R)$. Multiset tính $c$ bằng giao có đếm lặp (`Counter`); set tính $c$ bằng giao của hai tập, và `evalkit` ở chế độ HELM còn bỏ mạo từ trước khi tách từ.

```python
from evalkit.metrics.classical import single_token_f1
from evalkit.metrics.helm_compat import helm_f1_score

pairs = [
    ("go go go home", "go home now"),
    ("the black cat sat", "a cat sat"),
]

for prediction, gold in pairs:
    evalkit_f1 = single_token_f1(prediction, gold)
    helm_f1 = helm_f1_score(gold, prediction)  # HELM nhận gold trước, prediction sau
    print(repr(prediction), "vs", repr(gold))
    print("   evalkit (multiset):", round(evalkit_f1, 3))
    print("   HELM (set, no articles):", round(helm_f1, 3))
```

```
'go go go home' vs 'go home now'
   evalkit (multiset): 0.571
   HELM (set, no articles): 0.8
'the black cat sat' vs 'a cat sat'
   evalkit (multiset): 0.571
   HELM (set, no articles): 0.8
```

Cả hai ví dụ cho cùng cặp số 0.571 và 0.800 bởi hai lý do khác nhau: ví dụ đầu do lặp từ (`go` ba lần bị phạt ở multiset, chỉ tính một lần ở set), ví dụ sau do mạo từ (HELM xoá `the`, `a`).

**Dự án đo được.** Trong `helm-lite-metric-check.md`, F1 chỉ khớp item-by-item từ 58.85% đến 79.87% ở chế độ mặc định, vì cả hai cách đếm khác nhau và cách tách từ khác nhau. Cờ `--metric-mode helm` đưa đồng thuận lên 81,543/81,543 = 100.0000% trên các kịch bản kiểm tra. Cài đặt multiset (`classical.py:91`) là lựa chọn đúng theo kiểu SQuAD; cài đặt set tồn tại để **tái hiện** HELM, không phải vì nó tốt hơn.

**Khi nào hỏng.** Hai định nghĩa đều thưởng câu trả lời dài chứa nhiều từ trùng. F1 không phân biệt thứ tự từ: `"home go"` và `"go home"` điểm bằng nhau.

**Tự kiểm tra.** Với dự đoán rỗng, F1 là bao nhiêu? Vì sao `helm_f1_score` trả 0.0 thay vì ném lỗi?

### 2.3 So khớp số cho GSM8K

**Ý tưởng.** Với bài toán, mô hình viết cả lời giải; ta chỉ cần **con số cuối**. Phải trích đúng con số và so sánh theo giá trị số, không theo chuỗi.

**Thuật toán.** `extract_final_number` (`classical.py:55`) tìm dấu hiệu như `####` hoặc `answer:`, lấy số đầu tiên **sau dấu hiệu cuối cùng**; nếu không có dấu hiệu, lấy số cuối cùng của văn bản; bỏ dấu phẩy ngăn cách nghìn và ký hiệu `$`. `numeric_match` (`:73`) so sánh giá trị `float`.

```python
from evalkit.metrics.classical import extract_final_number

texts = [
    "The answer is $1,234.00",
    "so 18.0 apples. #### 18",
    "half of 10 is 5, answer: 1/2",
    "eighteen",
    "3-4 items",
    "Total: 7.00.",
]

for text in texts:
    print(repr(text).ljust(34), "->", extract_final_number(text))
```

```
'The answer is $1,234.00'          -> 1234.0
'so 18.0 apples. #### 18'          -> 18.0
'half of 10 is 5, answer: 1/2'     -> 1.0
'eighteen'                         -> None
'3-4 items'                        -> 4.0
'Total: 7.00.'                     -> 7.0
```

Đoạn tiếp theo (chạy độc lập) so khớp theo giá trị số và đối chiếu với HELM:

```python
from evalkit.metrics.classical import numeric_match
from evalkit.metrics.helm_compat import helm_final_number_exact_match

prediction = "... The answer is $7.00."

print("numeric_match:", numeric_match(prediction, "7"))
print("helm_final_number_exact_match:", helm_final_number_exact_match("7", prediction))
print("numeric_match('5.10', '5'):", numeric_match("5.10", "5"))
```

```
numeric_match: 1.0
helm_final_number_exact_match: 0.0
numeric_match('5.10', '5'): 0.0
```

Ba hành vi đáng chú ý: `1/2` bị đọc thành `1.0` (số đầu tiên sau dấu hiệu, phân số bị cắt), `eighteen` không phải số nên là `None`, và `3-4 items` lấy `4.0` (dấu trừ không được coi là âm ở giữa hai chữ số). Đây là các lựa chọn có chủ đích kèm giới hạn đã biết.

**Dự án đo được.** So với HELM, `numeric_match` khớp item-by-item 98.60% (README): evalkit dễ tính hơn trên 146 item (ví dụ `7.00` bằng `7`, HELM đòi hai chuỗi giống nhau), chặt hơn trên 8 item. Chênh lệch theo hướng dễ tính nghĩa là điểm evalkit trên GSM8K thường cao hơn một chút so với HELM; khi so với số công bố, dùng `--metric-mode helm`.

**Khi nào hỏng.** Câu trả lời `1/2` ở trên là một lỗi thật nếu đáp án là phân số. Quy tắc "số cuối" cũng sai khi mô hình tiếp tục viết thêm một phép tính sau câu trả lời.

**Tự kiểm tra.** Mô hình viết `"The answer is 5. (Check: 5 + 0 = 5)"`. Hàm trả về số nào? Nó có đúng không, và bằng cách nào dấu hiệu `####` giúp?

### 2.4 pass@k: ước lượng không chệch

**Ý tưởng.** Với bài lập trình, mô hình sinh nhiều lời giải; "pass@k" là xác suất ít nhất một trong $k$ lời giải qua hết test. Cách ngây thơ: sinh đúng $k$ lời giải mỗi bài, đếm bài có ít nhất một lời giải đúng. Cách đó có phương sai lớn. Chen et al. 2021 ([arXiv 2107.03374](https://arxiv.org/abs/2107.03374), bài Codex, được trích trong `docs/sota-review.md`) sinh $n \ge k$ lời giải rồi dùng công thức bên dưới.

**Toán (suy dẫn).** Với một bài có $c$ lời giải đúng trong $n$ mẫu, chọn ngẫu nhiên đều $k$ mẫu trong $n$. Bài "trượt" khi cả $k$ mẫu cùng rơi vào $n-c$ mẫu sai. Xác suất đó là $\binom{n-c}{k}/\binom nk$. Vậy

$$\widehat{\text{pass@}k} = 1 - \frac{\binom{n-c}{k}}{\binom nk}.$$

Vì $k$ mẫu chọn đều từ $n$ mẫu i.i.d. cũng là $k$ mẫu i.i.d., kỳ vọng của $1 - \binom{n-c}{k}/\binom nk$ đúng bằng $1-(1-p)^k$, tức không chệch. Ước lượng thay thế "plug-in" $1-(1-\hat c/n)^k$ **chệch xuống** vì hàm $x\mapsto 1-(1-x)^k$ lõm (bất đẳng thức Jensen). Hàm repo: `estimate_pass_at_k`, `~/Desktop/tue/coding/evalkit/src/evalkit/metrics/code_exec.py:183`; một biến thể $\binom ck/\binom nk$ (xác suất cả $k$ đều đúng, "pass^k") ở `samples.py:23`.

```python
import numpy as np

from evalkit.metrics.code_exec import estimate_pass_at_k

n_samples = 10
k = 5
true_p = 0.3

rng = np.random.default_rng(0)
n_correct = rng.binomial(n_samples, true_p, size=400_000)  # mỗi bài: c lời giải đúng trong n mẫu

unbiased_by_c = []
for c in range(n_samples + 1):
    unbiased_by_c.append(estimate_pass_at_k(n_samples, c, k))
unbiased_by_c = np.array(unbiased_by_c)

true_pass = 1 - (1 - true_p) ** k
unbiased = unbiased_by_c[n_correct].mean()
plug_in = np.mean(1 - (1 - n_correct / n_samples) ** k)

print("true pass@5       =", round(true_pass, 4))
print("mean of unbiased  =", round(float(unbiased), 4))
print("mean of plug-in   =", round(float(plug_in), 4))
```

```
true pass@5       = 0.8319
mean of unbiased  = 0.8321
mean of plug-in   = 0.7599
```

Kiểm tra bằng tay một ca cụ thể và hai ca biên $c=n$, $c=0$ (chạy độc lập):

```python
from math import comb

from evalkit.metrics.code_exec import estimate_pass_at_k

print("estimate_pass_at_k(10, 3, 5) =", estimate_pass_at_k(10, 3, 5))
print("1 - C(7,5) / C(10,5)         =", 1 - comb(7, 5) / comb(10, 5))
print("c = n:", estimate_pass_at_k(10, 10, 5), "| c = 0:", estimate_pass_at_k(10, 0, 5))
```

```
estimate_pass_at_k(10, 3, 5) = 0.9166666666666667
1 - C(7,5) / C(10,5)         = 0.9166666666666666
c = n: 1.0 | c = 0: 0.0
```

Ước lượng không chệch khớp giá trị thật 0.8319 đến chữ số thứ ba; plug-in thấp hơn gần 7 điểm phần trăm. Kiểm tra bằng tay (đoạn thứ hai ở trên): `estimate_pass_at_k(10, 3, 5)` cho 0.9167 = $1-\binom75/\binom{10}5$ (0.9166666666666667 so với 0.9166666666666666 ở tính trực tiếp).

**Khi nào hỏng.** Công thức cần $n \ge k$ mẫu **độc lập**; nếu sinh lời giải ở nhiệt độ rất thấp, các mẫu gần như trùng nhau và pass@k tính ra quá lạc quan so với thực tế dùng. Trong GSM8K subset của dự án chỉ có 1 mẫu mỗi item, nên mục này chủ yếu minh hoạ cho module `code_exec`.

**Tự kiểm tra.** Với $c = 0$ và $c = n$ thì pass@k là bao nhiêu mà không cần bấm máy? (Gợi ý: kết quả (10,10,5) → 1.0 và (10,0,5) → 0.0 trong đoạn kiểm tra tay ở trên.)

### 2.5 ECE: bin chia đều chiều rộng hay chia đều số lượng

**Ý tưởng.** Một mô hình "được hiệu chỉnh" (calibrated) khi nói chắc 80% thì đúng khoảng 80% số lần. **Expected Calibration Error** (ECE, sai số hiệu chỉnh kỳ vọng) chia độ tin cậy thành các bin, trong mỗi bin so độ chính xác với độ tin cậy trung bình, rồi lấy trung bình có trọng số.

**Toán.**
$$\mathrm{ECE} = \sum_{b=1}^{B}\frac{|B_b|}{n}\,\bigl|\,\mathrm{acc}(B_b)-\mathrm{conf}(B_b)\,\bigr|.$$
Hai cách chia bin: **equal-width** (mỗi bin rộng $1/B$; `calibration.py:55`) và **equal-mass** (mỗi bin chứa cùng số item, như HELM `ece_10_bin`; `calibration.py:87`). Với mô hình hiện đại, phần lớn độ tin cậy dồn vào khoảng 0.9 đến 1.0, nên equal-width để vài bin chứa gần hết dữ liệu còn các bin còn lại gần như rỗng.

```python
import numpy as np

from evalkit.metrics.calibration import expected_calibration_error
from evalkit.metrics.calibration import expected_calibration_error_equal_mass

rng = np.random.default_rng(3)
confidence = rng.beta(12, 1.3, 500)  # mô hình tự tin quá mức: dồn gần 1
correct = rng.random(500) < np.clip(confidence - 0.09, 0, 1)  # độ đúng thật thấp hơn ~9 điểm

gap = abs(confidence.mean() - correct.mean())
print(
    "accuracy",
    correct.mean().round(3),
    "| mean confidence",
    confidence.mean().round(3),
    "| gap",
    gap.round(4),
)

width_1 = expected_calibration_error(confidence, correct, n_bins=1)
mass_1 = expected_calibration_error_equal_mass(confidence, correct, n_bins=1)
width_10 = expected_calibration_error(confidence, correct, n_bins=10)
mass_10 = expected_calibration_error_equal_mass(confidence, correct, n_bins=10)
width_15 = expected_calibration_error(confidence, correct, n_bins=15)

print("1 bin          :", round(width_1, 4), round(mass_1, 4))
print("10 equal-width :", round(width_10, 4))
print("10 equal-mass  :", round(mass_10, 4))
print("15 equal-width :", round(width_15, 4))
print(
    "items per equal-width bin (10):", np.histogram(confidence, bins=10, range=(0, 1))[0].tolist()
)
```

```
accuracy 0.846 | mean confidence 0.905 | gap 0.0593
1 bin          : 0.0593 0.0593
10 equal-width : 0.0634
10 equal-mass  : 0.0603
15 equal-width : 0.0637
items per equal-width bin (10): [0, 0, 0, 0, 0, 1, 5, 41, 141, 312]
```

Với một bin duy nhất, ECE bằng đúng hiệu giữa độ tin cậy trung bình và độ chính xác (0.0593), cả hai cách chia đều cho cùng kết quả. Với 10 bin, dữ liệu giả lập này chứa 312 trên 500 item ở bin cuối. ECE tăng nhẹ khi chia nhỏ vì mỗi bin thêm nhiễu mẫu (trị tuyệt đối của nhiễu luôn dương).

**Dự án đo được.** README ghi ECE trên các lần chạy HELM: Phi-3 trên openbookqa 0.0870 so với 0.0890 (hai cách chia), Jurassic trên medqa 0.2768 so với 0.2802. Chế độ `--metric-mode helm` cho ECE trùng `ece_10_bin` trên 6 trên 6 lần chạy kiểm tra. Kết luận thực dụng: chênh lệch giữa hai cách chia nhỏ hơn mức bất định mẫu ở $n$ cỡ nghìn, nên khi so với số HELM hãy dùng cùng cách chia, và **đừng bao giờ báo ECE mà không nói số bin và kiểu bin**.

**Khi nào hỏng.** ECE là một thống kê có chệch (nhiễu mẫu làm nó dương ngay cả khi mô hình hiệu chỉnh hoàn hảo), và chỉ đo hiệu chỉnh trên mức tin cậy cao nhất chứ không đo khả năng phân biệt đúng-sai. Brier score (`calibration.py:118`) bù một phần điểm yếu đó.

**Tự kiểm tra.** Mô hình luôn nói "tin cậy 0.5" và đúng 50% số lần. ECE bằng bao nhiêu? Mô hình đó hữu ích không?

## 3. Bất định: mẫu, SE, và bootstrap

**Ý tưởng.** Ta chỉ có **một** mẫu nhưng muốn biết con số sẽ dao động bao nhiêu nếu có mẫu khác. Có ba cách trả lời: công thức đóng (Wald, Wilson), mô phỏng lại mẫu từ chính mẫu đã có (bootstrap), và giả định về phân phối. `bootstrap_mean_ci` (`aggregate.py:113`) cho bốn lựa chọn `percentile`, `bca`, `studentized`, `auto`.

**Toán.**
- **Wald:** $\hat p \pm 1.96\sqrt{\hat p(1-\hat p)/n}$. Hỏng khi $\hat p$ gần 0 hoặc 1, hoặc $n$ nhỏ: 20 trên 20 đúng cho khoảng $(1,1)$, nghĩa là độ bất định bằng 0.
- **Wilson:** giải bất phương trình $|\hat p - p|\le z\sqrt{p(1-p)/n}$ theo $p$, cho $\dfrac{\hat p + z^2/2n}{1+z^2/n}\pm\dfrac{z}{1+z^2/n}\sqrt{\dfrac{\hat p(1-\hat p)}{n}+\dfrac{z^2}{4n^2}}$ (`statscheck.py:77`).
- **Bootstrap percentile:** rút lại $n$ item có hoàn lại $B$ lần, tính $\bar s^*$ mỗi lần, lấy phân vị 2.5% và 97.5%.
- **BCa:** percentile có hiệu chỉnh độ chệch $z_0$ và độ gia tốc $a$ (đo bằng jackknife, `aggregate.py:35`); sai số bậc hai (Efron 1987).
- **Studentized (bootstrap-t):** bootstrap thống kê $T^* = (\bar s^*-\bar s)/\mathrm{SE}^*$ rồi đảo: khoảng là $[\bar s - t^*_{0.975}\mathrm{SE},\ \bar s - t^*_{0.025}\mathrm{SE}]$ (Efron & Tibshirani 1993).
- **`auto`** (`aggregate.py:97`): `studentized` khi $n < 400$ và không quá 50% hiệu cặp bằng 0, ngược lại `percentile`.

**Vì sao percentile thất bại ở $n$ nhỏ.** Hesterberg 2015 (trích trong README) chỉ ra khoảng percentile hẹp hơn khoảng t chuẩn khoảng $\sqrt{(n-1)/n}$ và dùng $z$ thay vì $t$. Phần trăm phủ thật của một khoảng "nominal 95%" kiểu này là $P(|T_{n-1}| < 1.96\sqrt{(n-1)/n})$:

```python
import numpy as np

rng = np.random.default_rng(0)

print("n    P(true mean inside the 'z=1.96' percentile-style interval)")
for n in (10, 20, 50, 115, 240, 400):
    t_draws = rng.standard_t(n - 1, size=3_000_000)
    half_width = 1.96 * np.sqrt((n - 1) / n)
    coverage = np.mean(np.abs(t_draws) < half_width)
    print(f"{n:<4} {coverage:.3f}")
```

```
n    P(true mean inside the 'z=1.96' percentile-style interval)
10   0.904
20   0.929
50   0.942
115  0.946
240  0.949
400  0.949
```

Đây chính là lý do ngưỡng `SMALL_N_CI = 400` (`aggregate.py:22`): ở $n=400$ phủ gần 0.949, ở $n=20$ chỉ 0.929 và ở $n=10$ là 0.904, ngay cả trong trường hợp dữ liệu chuẩn lý tưởng.

**Code trên dữ liệu quiz Q8.** Quiz Q8 cho 12/20 đúng và trả khoảng `(0.355, 0.8)`. Kết quả dưới cho thấy con số đó **không** phải percentile mà là bootstrap-t, vì `auto` chọn `studentized` khi $n=20$ (`answers.md` không nói điều này).

```python
import numpy as np

from evalkit.aggregate import bootstrap_mean_ci
from evalkit.aggregate import resolve_ci_method

scores_n20 = [1.0] * 12 + [0.0] * 8  # 12/20 đúng (quiz Q8)
rng = np.random.default_rng(0)
scores_n400 = list(rng.permutation([1.0] * 240 + [0.0] * 160))  # cùng độ chính xác 0.6, n = 400


def ci_bounds(scores, method):
    # bootstrap_mean_ci trả (mean, lo, hi); chỉ lấy hai cận
    _, low, high = bootstrap_mean_ci(scores, 10_000, method=method)
    return round(low, 3), round(high, 3)


for label, scores in (("n=20 ", scores_n20), ("n=400", scores_n400)):
    print(label, "auto ->", resolve_ci_method("auto", len(scores)))
    for method in ("percentile", "bca", "studentized", "auto"):
        print("   ", method.ljust(12), ci_bounds(scores, method))
```

```
n=20  auto -> studentized
    percentile   (0.4, 0.8)
    bca          (0.4, 0.8)
    studentized  (0.355, 0.8)
    auto         (0.355, 0.8)
n=400 auto -> percentile
    percentile   (0.552, 0.647)
    bca          (0.55, 0.645)
    studentized  (0.551, 0.647)
    auto         (0.552, 0.647)
```

Cùng ba ca (12/20, 240/400, 20/20), đây là khoảng Wald và Wilson (chạy độc lập), cộng bootstrap percentile cho ca 20 trên 20:

```python
from evalkit.aggregate import bootstrap_mean_ci
from evalkit.statscheck import wilson_interval

cases = [(12, 20), (240, 400), (20, 20)]  # (số đúng, tổng số)

for correct, n in cases:
    p_hat = correct / n
    standard_error = (p_hat * (1 - p_hat) / n) ** 0.5
    wald = (round(p_hat - 1.96 * standard_error, 3), round(p_hat + 1.96 * standard_error, 3))
    wilson_low, wilson_high = wilson_interval(correct, n, 0.95)
    print(
        correct, "/", n, "| Wald", wald, "| Wilson", (round(wilson_low, 3), round(wilson_high, 3))
    )

all_correct = [1.0] * 20
_, low, high = bootstrap_mean_ci(all_correct, 10_000, method="percentile")
print("20/20 correct | bootstrap percentile", (low, high))
```

```
12 / 20 | Wald (0.385, 0.815) | Wilson (0.387, 0.781)
240 / 400 | Wald (0.552, 0.648) | Wilson (0.551, 0.647)
20 / 20 | Wald (1.0, 1.0) | Wilson (0.839, 1.0)
20/20 correct | bootstrap percentile (1.0, 1.0)
```

Ở $n=400$ mọi phương pháp gần như trùng nhau, đúng như lý thuyết. Ở $n=20$ chúng tách ra, và Wilson (0.387 đến 0.781) là khoảng đáng tin nhất. Ca 20 trên 20 là bằng chứng rõ nhất: Wald và percentile bootstrap đều cho khoảng rộng 0, còn Wilson cho (0.839, 1.0).

**Dự án đo được (README, stats-check).** Vòng 1 của `statscheck` (harness Monte Carlo trong `statscheck.py`) phát hiện percentile phủ thiếu ở $n$ nhỏ. Commit `eab49a9` đưa studentized thành mặc định cho $n<400$, chọn trên dev seed 1 (20 so với 43 ô phủ thiếu). Vòng 2 báo rằng bootstrap-t chỉ được sửa hẳn khi tỷ lệ cặp hoà bằng 0; vì vậy mới có ngưỡng 50% hoà (`MAX_TIE_FRACTION_CI`, `aggregate.py:28`).

**Phát hiện của tôi (tôi tự chạy, không có trong README).** `auto` được hiệu chỉnh cho **hiệu cặp** của hai mô hình. Dùng nó cho một độ chính xác đơn lẻ gần trần ở $n$ nhỏ thì khác:

```python
import numpy as np

from evalkit.aggregate import bootstrap_mean_ci
from evalkit.statscheck import wilson_interval


def measure(method, true_p, n, reps=1000):
    # lặp reps lần: rút mẫu, dựng khoảng 95%, đếm số lần khoảng chứa true_p
    rng = np.random.default_rng(0)
    hits = 0
    total_width = 0.0
    for rep in range(reps):
        scores = (rng.random(n) < true_p).astype(float)
        if method == "wilson":
            low, high = wilson_interval(int(scores.sum()), n, 0.95)
        else:
            _, low, high = bootstrap_mean_ci(scores, 1000, method=method, seed=rep)
        hits += low <= true_p <= high
        total_width += high - low
    return hits / reps, total_width / reps


for true_p, n in [(0.6, 20), (0.9, 20), (0.9, 100)]:
    print("true accuracy", true_p, "n =", n)
    for method in ("wilson", "percentile", "bca", "studentized"):
        coverage, width = measure(method, true_p, n)
        print(
            "  ", method.ljust(12), "coverage", round(coverage, 3), "| mean width", round(width, 3)
        )
```

```
true accuracy 0.6 n = 20
   wilson       coverage 0.952 | mean width 0.386
   percentile   coverage 0.951 | mean width 0.402
   bca          coverage 0.965 | mean width 0.412
   studentized  coverage 0.981 | mean width 0.455
true accuracy 0.9 n = 20
   wilson       coverage 0.964 | mean width 0.262
   percentile   coverage 0.878 | mean width 0.215
   bca          coverage 0.872 | mean width 0.259
   studentized  coverage 0.573 | mean width 0.172
true accuracy 0.9 n = 100
   wilson       coverage 0.94 | mean width 0.117
   percentile   coverage 0.955 | mean width 0.114
   bca          coverage 0.968 | mean width 0.118
   studentized  coverage 0.954 | mean width 0.127
```

Ở độ chính xác thật 0.9 với $n=20$, khoảng studentized chỉ phủ 57.3% (mục tiêu 95%); Wilson phủ 96.4%. Đây là cùng họ hành vi thất thường mà README nêu cho bootstrap-t với nhị phân ở $n^*=20$ và hiệu ứng lớn (phủ 0.782; README đoán nguyên nhân là SE lấy lại mẫu nhỏ và bất ổn, đánh dấu `[INFERENCE, not tested]`). Tôi cũng không kiểm chứng cơ chế cho trường hợp 0.9; chỉ đo được hậu quả. Cách dùng thận trọng: **với một độ chính xác đơn lẻ nhị phân ở $n$ nhỏ, báo Wilson**; bảng xếp hạng của repo dùng bootstrap percentile cho điểm macro (`bootstrap_macro_ci`), còn bootstrap-t thuộc đường so sánh cặp.

**Tự kiểm tra.** Nếu một mô hình đúng 100 trên 100 bài, khoảng Wilson 95% có cận dưới khoảng bao nhiêu? (Gợi ý: cận dưới xấp xỉ $n/(n+z^2)$.)

## 4. So sánh hai mô hình: ghép cặp, và hai phép kiểm định

**Ý tưởng.** So hai mô hình A và B bằng hai khoảng tin cậy riêng rồi xem có chồng nhau không là cách làm yếu. Hai mô hình chạy trên **cùng** các item, và item khó thì khó với cả hai, nên điểm của hai mô hình tương quan. Ta nên phân tích **hiệu cặp** $d_i = s^A_i - s^B_i$ trên từng item. Quiz Q9 đã cho bạn gọi `paired_comparison` trên đồ chơi 10 item; ở đây là lý do việc ghép cặp có lợi, và lúc nó không lợi.

**Toán.**
$$\mathrm{Var}(\bar d) = \frac{\sigma_A^2+\sigma_B^2-2\rho\sigma_A\sigma_B}{n}.$$
Với phương sai bằng nhau, SE của phép so sánh ghép cặp bằng SE không ghép nhân $\sqrt{1-\rho}$. Tương quan $\rho$ dương càng lớn, ghép cặp càng có lợi; $\rho=0$ thì không lợi gì.

**Code trên dữ liệu thật.** GSM8K 240 item, Qwen 1.5B và 3B.

```python
import json

import numpy as np

MODEL_3B = "hf:Qwen/Qwen2.5-3B-Instruct@aa8e7253"
MODEL_1_5B = "hf:Qwen/Qwen2.5-1.5B-Instruct@989aa798"

scores_by_model = {}  # model -> {example_id: score}
with open("runs/gsm8k/results.jsonl") as results_file:
    for line in results_file:
        row = json.loads(line)
        model_scores = scores_by_model.setdefault(row["model"], {})
        model_scores[row["example_id"]] = row["score"]

example_ids = sorted(scores_by_model[MODEL_3B])  # cùng thứ tự item cho cả hai mô hình
scores_3b = np.array([scores_by_model[MODEL_3B][i] for i in example_ids])
scores_1_5b = np.array([scores_by_model[MODEL_1_5B][i] for i in example_ids])

print("items:", len(example_ids))
print("acc 3B:", round(scores_3b.mean(), 4), "| acc 1.5B:", round(scores_1_5b.mean(), 4))
```

```
items: 240
acc 3B: 0.7292 | acc 1.5B: 0.6167
```

Đoạn dưới **tiếp nối đoạn trên** (dùng lại `scores_3b` và `scores_1_5b`):

```python
from evalkit.aggregate import paired_comparison
from evalkit.aggregate import randomization_test_p

n = scores_3b.size
acc_3b = scores_3b.mean()
acc_1_5b = scores_1_5b.mean()
diff = acc_3b - acc_1_5b
diffs = scores_3b - scores_1_5b

se_unpaired = np.sqrt(acc_3b * (1 - acc_3b) / n + acc_1_5b * (1 - acc_1_5b) / n)
se_paired = diffs.std(ddof=1) / np.sqrt(n)
correlation = np.corrcoef(scores_3b, scores_1_5b)[0, 1]

print("diff", round(diff, 4), "| corr(A,B)", round(float(correlation), 3))
print("SE unpaired", round(float(se_unpaired), 4), "| SE paired", round(float(se_paired), 4))
print("SE ratio", round(float(se_unpaired / se_paired), 2))
print(
    "z unpaired",
    round(float(diff / se_unpaired), 2),
    "| z paired",
    round(float(diff / se_paired), 2),
)
print(paired_comparison(scores_3b.tolist(), scores_1_5b.tolist()))
print("randomisation p", randomization_test_p(diffs))
```

```
diff 0.1125 | corr(A,B) 0.252
SE unpaired 0.0425 | SE paired 0.0369
SE ratio 1.15
z unpaired 2.65 | z paired 3.05
PairedComparison(n=240, mean_a=0.7291666666666666, mean_b=0.6166666666666667, diff=0.1125, diff_ci_lo=0.041666666666666664, diff_ci_hi=0.18333333333333332, wins=54, losses=27, ties=159, sign_p=0.0035963477188240634, ci_method='percentile', clustering=None)
randomisation p 0.0037996200379962005
```

Hai điều cần đọc kỹ. Thứ nhất, tương quan chỉ 0.25, nên ghép cặp chỉ cải thiện SE 1.15 lần ($1/\sqrt{1-0.252}=1.156$, khớp). Thứ hai, `ci_method='percentile'` chứ không phải `studentized`: 159 trên 240 cặp hoà (66%) vượt ngưỡng 50%, nên `auto` rút về percentile (`resolve_ci_method`, `aggregate.py:97`).

**Mô phỏng: độ khó item được khử ra sao.** Để thấy cơ chế, tôi dựng hai mô hình có độ khó item chung (đưa vào qua thang logit) và tăng độ biến thiên độ khó:

```python
import numpy as np


def sigmoid(x):
    return 1 / (1 + np.exp(-x))


def mean_correlation(scores_a, scores_b, n_pairs=300):
    # tương quan A-B, lấy trung bình trên n_pairs lần lặp đầu tiên
    correlations = []
    for i in range(n_pairs):
        correlations.append(np.corrcoef(scores_a[i], scores_b[i])[0, 1])
    return float(np.mean(correlations))


rng = np.random.default_rng(0)
n_items = 240
repeats = 4000

for difficulty_sd in (0.0, 1.0, 2.0):
    difficulty = rng.normal(
        0, difficulty_sd, size=(repeats, n_items)
    )  # độ khó item chung cho hai mô hình
    scores_a = (rng.random((repeats, n_items)) < sigmoid(0.4 - difficulty)).astype(float)
    scores_b = (rng.random((repeats, n_items)) < sigmoid(0.0 - difficulty)).astype(float)
    diffs = scores_a - scores_b
    variance_sum = scores_a.var(axis=1, ddof=1) / n_items + scores_b.var(axis=1, ddof=1) / n_items
    se_unpaired = np.sqrt(variance_sum).mean()
    se_paired = (diffs.std(axis=1, ddof=1) / np.sqrt(n_items)).mean()
    correlation = mean_correlation(scores_a, scores_b)
    print("item-difficulty SD", difficulty_sd, "| corr", round(correlation, 2))
    print("   SE unpaired", round(float(se_unpaired), 4), "| SE paired", round(float(se_paired), 4))
    print("   ratio", round(float(se_unpaired / se_paired), 2))
```

```
item-difficulty SD 0.0 | corr 0.0
   SE unpaired 0.0452 | SE paired 0.0452
   ratio 1.0
item-difficulty SD 1.0 | corr 0.17
   SE unpaired 0.0453 | SE paired 0.0412
   ratio 1.1
item-difficulty SD 2.0 | corr 0.39
   SE unpaired 0.0455 | SE paired 0.0354
   ratio 1.28
```

Khi mọi item khó như nhau, ghép cặp không giúp (tỷ lệ 1.0); item càng khác nhau về độ khó, tương quan càng lớn và SE ghép cặp càng nhỏ so với SE không ghép. Qwen 1.5B và 3B có tương quan chỉ 0.25 trên điểm đúng-sai, nên lợi ích 1.15 lần là khiêm tốn. Miller 2024 ([arXiv 2411.00640](https://arxiv.org/abs/2411.00640), được `docs/sota-review.md` đối chiếu) coi tương quan giữa điểm hai mô hình là một đại lượng cần báo cáo cùng phân tích hiệu cặp.

**Sign test và randomisation test: khác nhau ở đâu.** Cả hai kiểm định giả thuyết "A và B không khác nhau", nhưng trả lời hai câu hỏi khác nhau.

- **Sign test** (`sign_test_p`, `aggregate.py:409`) chỉ đếm số item A thắng và B thắng, bỏ qua độ lớn; p-value là xác suất nhị thức với tỷ lệ 0.5 trên các item không hoà.
- **Randomisation test** (`randomization_test_p`, `aggregate.py:504`) lật dấu ngẫu nhiên từng hiệu cặp $d_i$ (nếu A và B hoán đổi được thì dấu của mỗi $d_i$ là ngẫu nhiên) và hỏi độ lệch trung bình quan sát được cực đoan đến đâu. Nó dùng cả độ lớn. Liệt kê chính xác tất cả $2^k$ dấu khi $k \le 20$ hiệu khác 0, ngược lại Monte Carlo với $(\text{hits}+1)/(\text{draws}+1)$.

```python
import numpy as np

from evalkit.aggregate import randomization_test_p
from evalkit.aggregate import sign_test_p

diffs = np.array([0.9, 0.8, 0.7, 0.6, 0.5, 0.4, -0.05, -0.05, -0.1, -0.05])
wins = int((diffs > 0).sum())
losses = int((diffs < 0).sum())

print("wins", wins, "| losses", losses)
print("sign p =", round(sign_test_p(wins, losses), 3))
print("randomisation p =", round(randomization_test_p(diffs), 4))
print("mean diff =", diffs.mean())
```

```
wins 6 | losses 4
sign p = 0.754
randomisation p = 0.0312
mean diff = 0.365
```

Sáu thắng bốn thua trông không có gì (p = 0.754), nhưng sáu lần thắng lớn gấp mười lần bốn lần thua. Randomisation test thấy sự khác biệt về độ lớn (p = 0.0312). Với điểm nhị phân (đúng-sai) $|d_i|\in\{0,1\}$ nên hai kiểm định gần như cùng thông tin: trên GSM8K cặp 1.5B và 3B, sign p = 0.0036 (trong `PairedComparison`) và randomisation p = 0.0038, rất sát nhau. Với điểm liên tục (F1, điểm judge) chúng có thể khác hẳn.

**Cổng bất đối xứng và bootstrap-t.** Kiểm định lật dấu giả định phân phối của $d_i$ đối xứng quanh 0 khi giả thuyết rỗng đúng. Điểm F1 lệch phải (nhiều 0, ít điểm cao) phá giả định này, và tỷ lệ dương tính giả vượt 5%. Vòng 3 của stats-check giải bằng một chiến lược hai nhánh:

```mermaid
flowchart TD
    P["Hiệu cặp d_i"] --> Z{"Có cluster_id?"}
    Z -- "có" --> CL["cluster_randomization_test_p<br/>aggregate.py:556"]
    Z -- "không" --> G{"asymmetry_gate:<br/>k < 25 g^2 ?<br/>aggregate.py:599"}
    G -- "bắn: lệch + ít mẫu" --> BT["bootstrap_t_test_p<br/>aggregate.py:619"]
    G -- "không" --> SF["randomization_test_p<br/>lật dấu, aggregate.py:504"]
    BT --> H["holm_bonferroni khi so nhiều cặp<br/>aggregate.py:808"]
    SF --> H
    CL --> H
```

`asymmetry_gate` (`aggregate.py:599`) tính hệ số bất đối xứng mẫu $g$ trên các hiệu khác 0 và bắn khi điểm không nhị phân **và** số hiệu khác 0 $k < 25g^2$: vừa lệch vừa ít mẫu. Ngưỡng này là quy tắc Cochran (1977) bỏ các hiệu bằng 0 (`docs/protocol-skew-fix.md`, dòng định nghĩa `auto`). Với điểm nhị phân cổng không bao giờ bắn. Khi cổng bắn, `bootstrap_t_test_p` thay cho lật dấu (trừ khi bạn bật đường hoà, xem cuối mục này).

**Dự án đo được (README, stats-check vòng 3).** Số ô trong dải chấp nhận tăng từ 4 lên 7 trên 12; số ô dương tính giả quá lạc quan giảm từ 9 xuống 6. Ô còn lại tệ nhất là tỷ lệ hoà 0.8, $n=115$, kịch bản lệch: dương tính giả 0.075 [0.067, 0.083]. Ở thời điểm vòng 3, README chưa giải thích phần dư này; tôi phân rã bằng mô phỏng lại (Phase N sau đó chẩn đoán nó chính thức, xem cuối mục):

```python
import numpy as np

from evalkit.aggregate import asymmetry_gate
from evalkit.aggregate import mean_test_p
from evalkit.aggregate import randomization_test_p
from evalkit.statscheck import Scenario
from evalkit.statscheck import simulate_pairs

n_items = 115
tie_fraction = 0.8
repeats = 8000
rng = np.random.default_rng(0)
scores_a, scores_b = simulate_pairs(Scenario("skewed", n_items, tie_fraction, 0.0), repeats, rng)

# với mỗi trạng thái cổng: [số lần, số lần lật dấu bác bỏ, số lần auto bác bỏ]
counts = {True: [0, 0, 0], False: [0, 0, 0]}
nonzero_counts = []
for i in range(repeats):
    diffs = scores_a[i] - scores_b[i]
    _, nonzero, gate_fired = asymmetry_gate(diffs)
    p_signflip = randomization_test_p(diffs, num_draws=2000, seed=i)
    p_auto, _ = mean_test_p(diffs, num_draws=2000, seed=i)
    counts[gate_fired][0] += 1
    counts[gate_fired][1] += p_signflip < 0.05
    counts[gate_fired][2] += p_auto < 0.05
    nonzero_counts.append(nonzero)

print("overall signflip", round((counts[True][1] + counts[False][1]) / repeats, 3))
print("overall auto    ", round((counts[True][2] + counts[False][2]) / repeats, 3))
```

```
overall signflip 0.078
overall auto     0.074
```

Đoạn dưới **tiếp nối đoạn trên** (dùng lại `counts`, `repeats`, `nonzero_counts`), tách kết quả theo trạng thái cổng:

```python
for gate_fired in (True, False):
    n_runs, signflip_rejects, auto_rejects = counts[gate_fired]
    print("gate fired" if gate_fired else "gate quiet", "| share", round(n_runs / repeats, 3))
    print("   signflip reject", round(signflip_rejects / n_runs, 3))
    print("   auto reject    ", round(auto_rejects / n_runs, 3))

print("mean nonzero k", round(float(np.mean(nonzero_counts)), 1))
print("min", min(nonzero_counts), "| max", max(nonzero_counts))
```

```
gate fired | share 0.717
   signflip reject 0.065
   auto reject     0.059
gate quiet | share 0.283
   signflip reject 0.112
   auto reject     0.112
mean nonzero k 23.0
min 9 | max 39
```

Tổng thể 0.078 giảm còn 0.074, khớp con số 0.080 giảm còn 0.075 của README. Phân rã cho thấy hai nguồn dư: (1) trong 28% số lần mà cổng im lặng, `auto` và lật dấu giống nhau và cùng bác bỏ sai 11.2%; (2) trong 72% lần cổng bắn, bootstrap-t vẫn bác bỏ sai 5.9%, hơi trên 5% vì chỉ có cỡ 23 hiệu khác 0. **[INFERENCE]**: nguyên nhân cho (1) là cổng chọn mẫu dựa trên độ lệch quan sát, mà độ lệch mẫu tương quan với thống kê kiểm định; tôi không kiểm chứng giả thuyết này. Điều chắc chắn là cổng chỉ sửa được khoảng một nửa độ chệch (0.078 xuống 0.074), nên README đúng khi giữ nhãn "anti-conservative" cho ô này.

**Giới hạn cũ đã được chẩn đoán ở Phase N, và cách sửa chỉ là tuỳ chọn.** README (vòng 4, protocol `docs/protocol-ties.md`, đăng ký trước ở `664c0e6`) giải thích phần dư: giả thuyết rỗng "trung bình mọi hiệu bằng 0" tương đương "trung bình các hiệu khác 0 bằng 0", nên các số 0 không mang thông tin về nó. Lấy lại mẫu cả các số 0 làm bootstrap-t mất khoảng 0.01 đến 0.016 độ chính xác type-I. Cách sửa là một đường riêng cho `auto`: khi cổng bất đối xứng bắn **và** hơn 50% hiệu bằng 0, chạy `boott_nz_cal` (bootstrap-t hiệu chỉnh hai tầng trên các hiệu khác 0, Beran 1987). Nó **mặc định tắt** (`tie_fallback="none"`); bật bằng tham số `tie_fallback` của `mean_test_p` hoặc `compare --all-pairs --tie-fallback boott_nz_cal`. Đoạn dưới tiếp nối đoạn trên (dùng lại `scores_a`, `scores_b`, `repeats`, `rng` đã dựng) và đo trên cùng mô phỏng; đây là bản chạy lại của tôi (hạt giống khác với seed 101 của README, nên con số hơi khác):

```python
rejects = {"none": 0, "boott_nz_cal": 0}
for i in range(repeats):
    diffs = scores_a[i] - scores_b[i]
    for tie_fallback in rejects:
        p_value, _ = mean_test_p(diffs, num_draws=2000, seed=i, tie_fallback=tie_fallback)
        rejects[tie_fallback] += p_value < 0.05

for tie_fallback, count in rejects.items():
    print("tie_fallback", tie_fallback.ljust(13), "false rejection", round(count / repeats, 3))
```

```
tie_fallback none          false rejection 0.074
tie_fallback boott_nz_cal  false rejection 0.058
```

Phép đo đã đăng ký (seed mới 101, 10.000 lần lặp, 36 ô H0 và 42 ô công suất): ô hoà 0.8, $n=115$ giảm từ 0.071 xuống 0.055 [0.050, 0.061]; số ô H0 trên 0.06 giảm từ 5 xuống 1; công suất trung bình mất +0.0009 [−0.0013, +0.0032] (không phát hiện được tác động). Quy tắc đăng ký trước đòi **cả 36 ô** $\le 0.06$ mới nhận làm mặc định, và một ô vẫn vượt: hoà 0.5, $n=20$ ở 0.083 [0.076, 0.090] (khoảng 10 hiệu khác 0, nơi bootstrap-t tự nó lệch dù không có hoà). Quyết định theo quy tắc: **không nhận làm mặc định, chỉ opt-in**; chi phí là khoảng 24 ms mỗi lần gọi (stats-check chạy 842 s thay vì 231 s). Vì thế các con số 0.074 của `auto` ở trên vẫn là hành vi mặc định.

**Khi nào hỏng / đánh đổi.** Ghép cặp cần cùng item cho hai mô hình, và không giúp khi tương quan gần 0. Sign test mất thông tin về độ lớn; randomisation test mất đối xứng khi dữ liệu lệch. Không có kiểm định nào đúng mọi nơi: repo chọn kiểm định theo đặc điểm dữ liệu rồi **đo** độ tin cậy bằng mô phỏng thay vì tin vào lý thuyết.

**Tự kiểm tra.** Hai mô hình cho kết quả giống hệt nhau trên 113 trên 115 item (bundled `tasks/`, README: p = 1). Vì sao tương quan gần 1 mà vẫn không kết luận được "hai mô hình bằng nhau"?

## 5. So sánh bội: Holm

**Ý tưởng.** So $m$ cặp mô hình ở mức 5%, mỗi kiểm định tự nó sai 5% khi không có khác biệt thật. Nếu có $m=10$ kiểm định độc lập thì xác suất ít nhất một lần "phát hiện" sai là $1-0.95^{10}=0.401$, tức 40%. Mục tiêu của hiệu chỉnh là kiểm soát **family-wise error rate** (FWER, xác suất có ít nhất một phát hiện sai trong cả họ kiểm định). Quiz Q10 đã cho bạn tính Holm bằng tay trên 3 p-value; phần này suy dẫn và đo.

**Thuật toán và chứng minh.** Sắp $p_{(1)}\le\dots\le p_{(m)}$. Holm-Bonferroni (Holm 1979) đặt
$$\tilde p_{(i)}=\max_{j\le i}\min\bigl(1,\ (m-j+1)\,p_{(j)}\bigr),$$
và bác bỏ khi $\tilde p<\alpha$. Bonferroni nhân **mọi** p với $m$; Holm nhân p nhỏ nhất với $m$, p thứ hai với $m-1$, và cứ thế, nên nó không bao giờ kém hơn. Vì sao FWER ≤ α: gọi $m_0$ là số giả thuyết rỗng thật. Gọi $p_{(i)}$ là p nhỏ nhất trong số p của các giả thuyết rỗng thật, thế thì phía trước nó chỉ có thể có tối đa $m-m_0$ giả thuyết sai nên $i \le m-m_0+1$, tức $m-i+1 \ge m_0$. Để Holm bác bỏ sai, cần $p_{(i)} \le \alpha/(m-i+1)\le\alpha/m_0$. Nhưng theo bất đẳng thức hợp, xác suất để **bất kỳ** giả thuyết rỗng thật nào có $p\le\alpha/m_0$ không quá $m_0\cdot\alpha/m_0=\alpha$. Chứng minh không giả định độc lập, đó là ưu điểm của Holm so với các phương pháp dựa trên độc lập. Hàm trong repo: `holm_bonferroni`, `~/Desktop/tue/coding/evalkit/src/evalkit/aggregate.py:808`.

```python
from evalkit.aggregate import holm_bonferroni

p_values = [0.001, 0.011, 0.012, 0.030, 0.600]
n_tests = len(p_values)

bonferroni = []
for p_value in p_values:
    bonferroni.append(round(min(1, p_value * n_tests), 3))

holm = []
for p_value in holm_bonferroni(p_values):
    holm.append(round(p_value, 3))

print("raw       ", p_values)
print("bonferroni", bonferroni)
print("holm      ", holm)
```

```
raw        [0.001, 0.011, 0.012, 0.03, 0.6]
bonferroni [0.005, 0.055, 0.06, 0.15, 1]
holm       [0.005, 0.044, 0.044, 0.06, 0.6]
```

Đoạn thứ hai đo FWER khi 10 p-value độc lập và đều thuộc giả thuyết rỗng (chạy độc lập):

```python
import numpy as np

from evalkit.aggregate import holm_bonferroni

rng = np.random.default_rng(0)
repeats = 20000
n_tests = 10
p_matrix = rng.random((repeats, n_tests))  # cả 10 giả thuyết rỗng đều đúng, p độc lập

unadjusted = (p_matrix.min(axis=1) < 0.05).mean()
bonferroni = ((p_matrix * n_tests).min(axis=1) < 0.05).mean()

holm_hits = 0
for row in p_matrix[:5000]:
    holm_hits += min(holm_bonferroni(row.tolist())) < 0.05

print(
    "unadjusted FWER:",
    round(float(unadjusted), 3),
    "| formula 1-0.95^10:",
    round(1 - 0.95**n_tests, 3),
)
print("bonferroni FWER:", round(float(bonferroni), 3))
print("holm FWER      :", round(holm_hits / 5000, 3))
```

```
unadjusted FWER: 0.398 | formula 1-0.95^10: 0.401
bonferroni FWER: 0.05
holm FWER      : 0.051
```

Đoạn thứ ba đo FWER khi 5 mô hình ngang nhau cùng chia sẻ độ khó item, nên các p-value phụ thuộc nhau (chạy độc lập):

```python
import numpy as np

from evalkit.aggregate import holm_bonferroni
from evalkit.aggregate import sign_test_p

n_items = 115
n_models = 5
repeats = 2000
rng = np.random.default_rng(0)


def all_pair_p_values(scores):
    # sign test cho mọi cặp trong n_models mô hình
    p_values = []
    for i in range(n_models):
        for j in range(i + 1, n_models):
            diffs = scores[i] - scores[j]
            wins = int((diffs > 0).sum())
            losses = int((diffs < 0).sum())
            p_values.append(sign_test_p(wins, losses))
    return p_values


unadjusted_hits = 0
holm_hits = 0
for rep in range(repeats):
    difficulty = rng.normal(0, 1.5, n_items)  # độ khó item chung -> p-value phụ thuộc nhau
    prob_correct = 1 / (1 + np.exp(difficulty))
    scores = (rng.random((n_models, n_items)) < prob_correct).astype(int)
    p_values = all_pair_p_values(scores)
    unadjusted_hits += min(p_values) < 0.05
    holm_hits += min(holm_bonferroni(p_values)) < 0.05

print("5 mô hình ngang nhau, 10 cặp")
print("unadjusted FWER:", round(unadjusted_hits / repeats, 3))
print("holm FWER      :", round(holm_hits / repeats, 3))
```

```
5 mô hình ngang nhau, 10 cặp
unadjusted FWER: 0.222
holm FWER      : 0.028
```

Bảng đầu minh hoạ lợi thế của Holm: Bonferroni giữ hai giả thuyết 0.011 và 0.012 ở mức không đạt (0.055, 0.06), Holm cứu được cả hai (0.044, 0.044). Phần mô phỏng cho FWER không hiệu chỉnh 0.398 đúng với công thức 0.401, còn Holm ở 0.051. Trường hợp 5 mô hình ngang nhau với độ khó item chung: FWER không hiệu chỉnh 0.222 (thấp hơn 0.40 vì các kiểm định phụ thuộc nhau), Holm 0.028 (bảo thủ vì sign test trên nhị phân rời rạc). README báo Holm giữ FWER 0.039 đến 0.050 cho dữ liệu liên tục và 0.022 đến 0.031 cho nhị phân, so với 8% đến 40% khi không hiệu chỉnh.

**Dự án đo được: nghiên cứu cặp liền kề trên HELM Lite.** `docs/results/helm-lite-study.md` kiểm tra 90 cặp liền kề trong bảng xếp hạng 91 mô hình (10,200 item). Tôi phân tích lại từ các p-value randomisation đã in trong báo cáo:

```python
import re

ROW_PATTERN = re.compile(
    r"\| (\d+)-(\d+) \| (.+?) vs (.+?) \| ([\d.]+) / ([\d.]+) \| ([+-][\d.]+) \| \[.*?\] "
    r"\| (\d+) / (\d+) / (\d+) \| ([\d.e-]+) \| ([\d.e-]+) \|"
)

mean_diffs = []
randomization_p = []
printed_holm_p = []
with open("docs/results/helm-lite-study.md") as report:
    for line in report:
        match = ROW_PATTERN.match(line)
        if match:
            mean_diffs.append(float(match.group(7)))
            randomization_p.append(float(match.group(11)))
            printed_holm_p.append(float(match.group(12)))

print("pairs parsed", len(mean_diffs))
```

```
pairs parsed 90
```

Đoạn dưới **tiếp nối đoạn trên** (dùng lại `mean_diffs`, `randomization_p`, `printed_holm_p`):

```python
from evalkit.aggregate import holm_bonferroni


def count_below(p_values, level=0.05):
    # đếm p-value nhỏ hơn mức ý nghĩa
    count = 0
    for p_value in p_values:
        if p_value < level:
            count += 1
    return count


holm_p = holm_bonferroni(randomization_p)
forward = 0  # cặp phân giải được, đúng chiều xếp hạng công bố
reversed_pairs = 0  # cặp phân giải được, ngược chiều
for mean_diff, p_value in zip(mean_diffs, holm_p):
    if p_value < 0.05 and mean_diff > 0:
        forward += 1
    elif p_value < 0.05 and mean_diff < 0:
        reversed_pairs += 1

print("resolved (recomputed Holm over 90):", count_below(holm_p))
print("printed Holm p < 0.05             :", count_below(printed_holm_p))
print("in published direction:", forward, "| reversed:", reversed_pairs)
print("unadjusted p < 0.05:", count_below(randomization_p))
```

```
resolved (recomputed Holm over 90): 41
printed Holm p < 0.05             : 41
in published direction: 25 | reversed: 16
unadjusted p < 0.05: 59
```

Kết quả khớp README: **41 trên 90** cặp liền kề phân giải được sau Holm, trong đó 25 cặp đúng chiều xếp hạng công bố và **16 cặp ngược chiều** (mô hình xếp dưới thực ra có điểm trung bình item cao hơn). Không hiệu chỉnh, 59 cặp "có ý nghĩa"; Holm loại 18 cặp, tức hơn 30% số phát hiện không hiệu chỉnh là kết quả của việc thử nhiều lần. README còn so sánh hai thủ tục xếp hạng: thống kê mean-win-rate của HELM chỉ phân giải được 5/90 (9/90 ở mức 95%, 19/90 ở mức 90%), còn Bradley–Terry (mục 8) giữ thứ tự cặp liền kề ở ít nhất 97.5% số lần bootstrap trong 41/90 cặp. Cùng một dữ liệu, thống kê kém hơn thì "không thấy gì".

**Khi nào hỏng / đánh đổi.** Holm kiểm soát FWER nên rất khắt khe khi $m$ lớn; nếu bạn chấp nhận một tỷ lệ phát hiện sai nhất định, Benjamini–Hochberg (kiểm soát FDR) mạnh hơn nhưng không phải là thứ repo dùng. Hiệu chỉnh chỉ có nghĩa với **họ kiểm định đã định trước**: chọn họ sau khi nhìn dữ liệu làm mất bảo đảm (mục 11).

**Tự kiểm tra.** Trong ví dụ bảng đầu, p = 0.03 có Holm 0.06 và Bonferroni 0.15. Vì sao Holm cho 0.06 chứ không phải $0.03\times 2=0.06$ hay $0.03\times 3 = 0.09$? (Gợi ý: nhìn vào phần $\max_{j\le i}$ và thứ hạng 4 trong 5.)

## 6. Công suất và cỡ mẫu: vì sao 1093 item

**Ý tưởng.** Khoảng tin cậy rộng và p = 0.12 nghĩa là "chưa kết luận", không phải "bằng nhau". **Công suất** (power) là xác suất một kiểm định phát hiện được khác biệt thật cho trước. Thiết kế đánh giá tốt hỏi từ đầu: để thấy chênh lệch 5 điểm phần trăm với xác suất 80%, cần bao nhiêu item?

**Toán.**
- Xấp xỉ chuẩn trên hiệu cặp: $n = \bigl((z_{1-\alpha/2}+z_{1-\beta})\,\sigma_d/\delta\bigr)^2$ và MDE (minimum detectable effect, hiệu ứng nhỏ nhất phát hiện được) $=(z_{1-\alpha/2}+z_{1-\beta})\,\sigma_d/\sqrt n$, với $z_{0.975}+z_{0.8}=2.8016$ (`aggregate.py:829`, `:852`).
- Với điểm nhị phân ghép cặp, chỉ các cặp bất đồng (discordant) mang thông tin. Gọi $\psi$ là tỷ lệ cặp bất đồng, $\delta$ là hiệu ứng; số A thắng B thua có xác suất $(\psi+\delta)/2$ và $(\psi-\delta)/2$. Công thức Connor 1987 (xấp xỉ chuẩn) là $n\approx\bigl(z_{1-\alpha/2}\sqrt\psi+z_{1-\beta}\sqrt{\psi-\delta^2}\bigr)^2/\delta^2$ (`:879`). Công suất **chính xác** (Duffy 1984) cộng xác suất tam thức (A thắng, B thắng, hoà) trên mọi cặp $(w,l)$ mà exact sign test bác bỏ (`paired_binary_power_exact`, `:961`).

Cỡ mẫu theo xấp xỉ chuẩn với SD pilot 0.5586 (con số tiền đăng ký trong README):

```python
from evalkit.aggregate import minimum_detectable_effect
from evalkit.aggregate import required_sample_size

pilot_sd = 0.5586  # SD của hiệu cặp đo ở pilot

print("n for 80% power (effect 0.05):", required_sample_size(pilot_sd, 0.05))
print("MDE at n=240:", round(minimum_detectable_effect(pilot_sd, 240), 4))
```

```
n for 80% power (effect 0.05): 980
MDE at n=240: 0.101
```

Tính cỡ mẫu cho dữ liệu nhị phân ghép cặp cần hai số từ dữ liệu thật: tỷ lệ cặp bất đồng $\psi$ và SD của hiệu cặp. Đoạn này (chạy độc lập) đọc dữ liệu GSM8K và tính hai số đó:

```python
import json

import numpy as np

scores_3b = {}
scores_1_5b = {}
with open("runs/gsm8k/results.jsonl") as results_file:
    for line in results_file:
        row = json.loads(line)
        if row["model"] == "hf:Qwen/Qwen2.5-3B-Instruct@aa8e7253":
            scores_3b[row["example_id"]] = row["score"]
        elif row["model"] == "hf:Qwen/Qwen2.5-1.5B-Instruct@989aa798":
            scores_1_5b[row["example_id"]] = row["score"]

diffs = np.array([scores_3b[i] - scores_1_5b[i] for i in sorted(scores_3b)])
n_discordant = int((diffs != 0).sum())  # cặp mà hai mô hình bất đồng
discordant_fraction = float((diffs != 0).mean())
diff_sd = float(diffs.std(ddof=1))

print("discordant", n_discordant, "of", diffs.size)
print("psi =", round(discordant_fraction, 4), "| SD of diffs =", round(diff_sd, 4))
```

```
discordant 81 of 240
psi = 0.3375 | SD of diffs = 0.5711
```

Đoạn dưới **tiếp nối đoạn trên** (dùng lại `discordant_fraction` và `diff_sd`):

```python
from evalkit.aggregate import minimum_detectable_effect_binary
from evalkit.aggregate import paired_binary_power_exact
from evalkit.aggregate import required_sample_size
from evalkit.aggregate import required_sample_size_binary

print("normal-approx n (SD of diffs):", required_sample_size(diff_sd, 0.05))
print("Connor n:", required_sample_size_binary(discordant_fraction, 0.05, exact=False))
print("exact n :", required_sample_size_binary(discordant_fraction, 0.05))

print(
    "MDE binary exact at n=240:",
    round(minimum_detectable_effect_binary(discordant_fraction, 240), 4),
)
print(
    "power exact at n=240, gap 0.05:",
    round(paired_binary_power_exact(240, 0.05, discordant_fraction), 3),
)
print(
    "power exact at n=1093, gap 0.05:",
    round(paired_binary_power_exact(1093, 0.05, discordant_fraction), 4),
)
print(
    "size of the test at n=240, gap 0:",
    round(paired_binary_power_exact(240, 0.0, discordant_fraction), 4),
)
```

```
normal-approx n (SD of diffs): 1025
Connor n: 1058
exact n : 1093
MDE binary exact at n=240: 0.1079
power exact at n=240, gap 0.05: 0.229
power exact at n=1093, gap 0.05: 0.8001
size of the test at n=240, gap 0: 0.038
```

Đối chiếu công suất chính xác với phép liệt kê tam thức trực tiếp (chạy độc lập):

```python
import math

from evalkit.aggregate import paired_binary_power
from evalkit.aggregate import paired_binary_power_exact
from evalkit.aggregate import sign_test_p

n_pairs = 30
discordant = 0.4
gap = 0.2
p_win = (discordant + gap) / 2
p_loss = (discordant - gap) / 2
p_tie = 1 - discordant


def multinomial_probability(wins, losses, ties):
    # xác suất tam thức của (A thắng, B thắng, hoà) trong n_pairs cặp
    orderings = math.factorial(n_pairs) / (
        math.factorial(wins) * math.factorial(losses) * math.factorial(ties)
    )
    return orderings * p_win**wins * p_loss**losses * p_tie**ties


power_by_enumeration = 0.0
for wins in range(n_pairs + 1):
    for losses in range(n_pairs + 1 - wins):
        if sign_test_p(wins, losses) < 0.05:
            power_by_enumeration += multinomial_probability(wins, losses, n_pairs - wins - losses)

print("enumeration :", round(power_by_enumeration, 6))
print("exact       :", round(paired_binary_power_exact(n_pairs, gap, discordant), 6))
print("normal approx:", round(paired_binary_power(n_pairs, gap, discordant), 6))
```

```
enumeration : 0.307096
exact       : 0.307096
normal approx: 0.405121
```

Design effect cho dữ liệu có cụm (chạy độc lập):

```python
from evalkit.aggregate import required_sample_size_binary
from evalkit.clustered import design_effect

discordant_fraction = 81 / 240  # 81 cặp bất đồng trên 240 (đo ở trên)

for icc in (0.0, 0.1, 0.3, 0.35):
    print("ICC", icc, "| DEFF (cụm cỡ 5):", design_effect(5, icc))

print("n for 80% power, unclustered:", required_sample_size_binary(discordant_fraction, 0.05))
print(
    "n for 80% power, DEFF 2.4   :",
    required_sample_size_binary(discordant_fraction, 0.05, deff=2.4),
)
print("effective n of 200 items at DEFF 2.4:", round(200 / 2.4, 1))
```

```
ICC 0.0 | DEFF (cụm cỡ 5): 1.0
ICC 0.1 | DEFF (cụm cỡ 5): 1.4
ICC 0.3 | DEFF (cụm cỡ 5): 2.2
ICC 0.35 | DEFF (cụm cỡ 5): 2.4
n for 80% power, unclustered: 1093
n for 80% power, DEFF 2.4   : 2624
effective n of 200 items at DEFF 2.4: 83.3
```

Đọc kết quả theo thứ tự:

1. **980** (pilot SD 0.5586 cho hiệu ứng 0.05) là con số tiền đăng ký trong README. **1025** là cùng công thức với SD quan sát được 0.5711 trên dữ liệu thật. **1058** là Connor. **1093** là chính xác: lớn nhất vì kiểm định chính xác bảo thủ (kích thước thật chỉ 0.038 so với mức 0.05 danh nghĩa), nên cần thêm item để bù. Ba công thức cho ba câu trả lời cùng bậc nhưng khác nhau 10%, và ở đây **công thức chuẩn nhất quán thấp hơn công thức chính xác**.
2. **Công suất ở $n=240$ cho khoảng cách thật 0.05 chỉ khoảng 23%.** Một đánh giá cỡ 240 item "hầu như không thể" thấy khoảng cách 5 điểm; nó chỉ thấy khoảng cách ≥ MDE = 0.108. Cặp 1.5B và 3B có khoảng cách 0.1125, ngay trên MDE, nên "phân giải được".
3. **Công thức chuẩn lạc quan hơn công thức chính xác**: ở $n=30$, $\psi=0.4$, $\delta=0.2$ công suất xấp xỉ chuẩn là 0.405 còn công suất đúng là 0.307. Hàm `paired_binary_power_exact` đối chiếu bằng cách liệt kê hoàn toàn tam thức (cùng 0.307096 với liệt kê trực tiếp). Đây là phát hiện vòng 1 của stats-check: công suất nhị phân dùng công thức chuẩn lạc quan ở 13 trên 14 ô; sau khi chuyển sang công suất chính xác, 0 trên 14 ô lạc quan và công suất thực nghiệm 0.790 đến 0.813 (đích 0.80).
4. **Design effect**: $\mathrm{DEFF}=1+(m-1)\,\mathrm{ICC}$, với $m$ là cỡ cụm trung bình (mục 7). Cùng bài toán nếu các item xếp thành cụm 5 và ICC = 0.35 thì cần **2624** item thay vì 1093, vì 200 item chỉ đáng giá $200/2.4\approx 83$ item độc lập.

**Khi nào hỏng.** README ghi một thất bại thẳng thắn: cỡ mẫu đã nhân DEFF chỉ đạt công suất 0.70 đến 0.76 (đích 0.80) trong mô phỏng cụm (claim 4 thất bại). Công thức DEFF là xấp xỉ, không đảm bảo. Tương tự, tính cỡ mẫu từ một pilot nhỏ kế thừa độ bất định của pilot, nên báo cáo kèm giả định về $\psi$ hoặc SD.

**Tự kiểm tra.** Nếu mô hình mới hơn chỉ khác mô hình cũ ở 10% số item thay vì 33.75%, $n$ cần để thấy khoảng cách 0.05 tăng hay giảm? Vì sao? (Đáp án trong `<details>` dưới.)

<details>
<summary>Đáp án</summary>

Giảm. Chỉ các cặp bất đồng mang thông tin; $\psi$ nhỏ nghĩa là ít cặp bất đồng, nhưng khoảng cách 0.05 chiếm tỷ lệ lớn hơn trong số cặp bất đồng (so với $\psi = 0.3375$), nên tín hiệu rõ hơn. Trong công thức Connor, $n\approx(z_a\sqrt\psi+z_b\sqrt{\psi-\delta^2})^2/\delta^2$ giảm khi $\psi$ giảm với $\delta$ cố định, miễn $\psi\ge\delta$. Hai mô hình giống nhau hơn thì so sánh chúng dễ hơn trên cùng $\delta$.
</details>

## 7. Dữ liệu có cụm: clustered SE

**Ý tưởng.** Nhiều bộ đánh giá không có các item độc lập: nhiều câu hỏi cùng bám một đoạn văn, nhiều bài toán cùng một chủ đề, nhiều lần lấy mẫu của cùng một item. Các item cùng cụm **tương quan**, nên $n$ item chỉ đáng giá ít hơn $n$ quan sát độc lập. Tính SE như thể độc lập sẽ cho khoảng hẹp giả. Quiz Q11 đã mô tả khái niệm; ở đây ta tính.

**Toán.** Miller 2024 (mục 3.2) cho SE cụm của trung bình:
$$\mathrm{SE}^2_{\text{clust}}=\mathrm{SE}^2_{\text{naive}}+\frac1{n^2}\sum_{c}\sum_{i\ne j\in c}(s_i-\bar s)(s_j-\bar s).$$
Số hạng thứ hai cộng thêm hiệp phương sai giữa các item cùng cụm; nó bằng 0 khi mọi cụm chỉ có một item. Với cụm cỡ $m$ và hệ số tương quan nội cụm **ICC** (intra-class correlation, mức độ giống nhau giữa các item cùng cụm) $\rho$, phương sai của trung bình được nhân với **DEFF** $=1+(m-1)\rho$. Hàm trong repo: `clustered_se` (`clustered.py:62`), `estimate_icc` (`:241`), `design_effect` (`:264`), `cluster_bootstrap_ci` (`:201`, rút lại cả cụm), `cluster_randomization_test_p` (`aggregate.py:556`, lật dấu cả cụm cùng lúc).

**Hiệu chỉnh cụm nhỏ (CR1).** Công thức Miller ước lượng phương sai từ chính $C$ cụm, nên khi $C$ nhỏ nó hơi thấp, và khoảng $\pm 1.96\,\mathrm{SE}$ phủ thiếu. Từ Phase O, repo nhân SE với $\sqrt{C/(C-1)}$ (hiệu chỉnh CR1, Cameron & Miller 2015) và dùng phân vị $t_{C-1}$ thay cho 1.96 trong `clustered_normal_ci`. Đó là mặc định (`small_sample=True`); `small_sample=False` cho đúng công thức Miller như đã công bố. Giới hạn cũ và cách sửa được đo ở dưới.

Trước hết, kiểm tra công thức Miller và hệ số CR1 bằng cách tính tay trên ví dụ 5 cụm, mỗi cụm 4 item:

```python
import math

import numpy as np

from evalkit.clustered import clustered_se
from evalkit.clustered import naive_se

# 5 cụm, mỗi cụm 4 item
scores = np.array([1, 1, 1, 0, 0, 0, 0, 0, 1, 1, 0, 1, 0, 0, 1, 0, 1, 1, 1, 1], dtype=float)
cluster_codes = np.repeat(np.arange(5), 4)
errors = scores - scores.mean()
n = scores.size
n_clusters = 5


def same_cluster_cross_sum():
    # tổng e_i * e_j qua mọi cặp i != j nằm cùng một cụm
    total = 0.0
    for cluster in range(n_clusters):
        members = np.flatnonzero(cluster_codes == cluster)
        for i in members:
            for j in members:
                if i != j:
                    total += errors[i] * errors[j]
    return total


miller_by_hand = math.sqrt(errors.var(ddof=1) / n + same_cluster_cross_sum() / n**2)
cr1_by_hand = miller_by_hand * math.sqrt(n_clusters / (n_clusters - 1))
print("naive SE           :", round(naive_se(scores), 4))
print("Miller, by hand    :", round(miller_by_hand, 4))
print(
    "Miller, small_sample=False:", round(clustered_se(scores, cluster_codes, small_sample=False), 4)
)
print("CR1, by hand       :", round(cr1_by_hand, 4))
print("CR1, default       :", round(clustered_se(scores, cluster_codes), 4))
```

```
naive SE           : 0.1141
Miller, by hand    : 0.1663
Miller, small_sample=False: 0.1663
CR1, by hand       : 0.1859
CR1, default       : 0.1859
```

Đoạn tiếp theo mô phỏng độ phủ của bốn loại khoảng khi ICC thay đổi (chạy độc lập; đoạn này mới chạy ca ICC 0.0 với 50 cụm). `miller` là công thức gốc với 1.96 (`small_sample=False`); `cr1` là mặc định hiện nay (SE nhân $\sqrt{C/(C-1)}$, phân vị $t_{C-1}$):

```python
import math

import numpy as np

from evalkit.clustered import cluster_bootstrap_ci
from evalkit.clustered import clustered_normal_ci
from evalkit.clustered import design_effect
from evalkit.clustered import naive_se


def simulate_scores(rng, icc, n_clusters, cluster_size):
    # điểm = hiệu ứng chung của cụm + nhiễu từng item; trung bình thật = 0
    cluster_effect = np.repeat(rng.normal(0, math.sqrt(icc), n_clusters), cluster_size)
    item_noise = rng.normal(0, math.sqrt(1 - icc), n_clusters * cluster_size)
    return cluster_effect + item_noise


def report(icc, n_clusters, cluster_size=5, reps=3000):
    rng = np.random.default_rng(int(icc * 100) + n_clusters)
    codes = np.repeat(np.arange(n_clusters), cluster_size)
    hits = {"naive": 0, "miller": 0, "cr1": 0, "cluster_boot": 0}
    means = []
    for rep in range(reps):
        scores = simulate_scores(rng, icc, n_clusters, cluster_size)
        means.append(scores.mean())
        hits["naive"] += abs(scores.mean()) <= 1.96 * naive_se(scores)
        _, low, high = clustered_normal_ci(scores, codes, small_sample=False)
        hits["miller"] += low <= 0 <= high
        _, low, high = clustered_normal_ci(scores, codes)  # mặc định: CR1 và t(C - 1)
        hits["cr1"] += low <= 0 <= high
        _, low, high = cluster_bootstrap_ci(scores, codes, num_resamples=400, seed=rep)
        hits["cluster_boot"] += low <= 0 <= high
    variance_ratio = (
        np.var(means, ddof=1) * n_clusters * cluster_size
    )  # so với sigma^2 / n, sigma^2 = 1
    print("ICC", icc, "|", n_clusters, "clusters x", cluster_size)
    for method, count in hits.items():
        print("   coverage", method.ljust(12), round(float(count) / reps, 3))
    print(
        "   Var(mean) / (sigma^2/n):",
        round(float(variance_ratio), 2),
        "| DEFF formula:",
        design_effect(cluster_size, icc),
    )


report(0.0, 50)
```

```
ICC 0.0 | 50 clusters x 5
   coverage naive        0.955
   coverage miller       0.945
   coverage cr1          0.957
   coverage cluster_boot 0.944
   Var(mean) / (sigma^2/n): 0.97 | DEFF formula: 1.0
```

Đoạn dưới **tiếp nối đoạn trên** (dùng lại hàm `report`) và chạy ba ca còn lại:

```python
for icc, n_clusters in [(0.1, 50), (0.3, 50), (0.3, 20)]:
    report(icc, n_clusters)
```

```
ICC 0.1 | 50 clusters x 5
   coverage naive        0.898
   coverage miller       0.94
   coverage cr1          0.949
   coverage cluster_boot 0.934
   Var(mean) / (sigma^2/n): 1.45 | DEFF formula: 1.4
ICC 0.3 | 50 clusters x 5
   coverage naive        0.81
   coverage miller       0.943
   coverage cr1          0.957
   coverage cluster_boot 0.941
   Var(mean) / (sigma^2/n): 2.19 | DEFF formula: 2.2
ICC 0.3 | 20 clusters x 5
   coverage naive        0.819
   coverage miller       0.927
   coverage cr1          0.947
   coverage cluster_boot 0.923
   Var(mean) / (sigma^2/n): 2.16 | DEFF formula: 2.2
```

Năm điều đọc được: (1) hàm `clustered_se` khớp tính tay từng cặp đến 4 chữ số (0.1663 theo Miller; 0.1859 sau hệ số $\sqrt{5/4}$ của CR1); (2) khi ICC bằng 0, SE ngây thơ đúng (0.955); (3) khi ICC = 0.3 khoảng "95%" ngây thơ phủ chỉ 0.81, trong khi SE cụm và bootstrap cụm phủ khoảng 0.94; (4) tỷ lệ phương sai đo trực tiếp (2.19) khớp DEFF lý thuyết 2.2, đây là cách kiểm công thức DEFF mà không cần tin vào nó; (5) **giới hạn cũ và cách sửa.** Với chỉ 20 cụm, khoảng Miller phủ 0.927, dưới 0.95: SE cụm là ước lượng từ $C$ cụm nên ít cụm thì chính nó thấp và bất định, và 1.96 lại hẹp hơn $t_{19} = 2.09$. Hiệu chỉnh CR1 đưa độ phủ ở ca đó lên 0.947 (ở 50 cụm: 0.949 đến 0.957 so với 0.940 đến 0.945), với giá là SE nhích lên 1.0% (50 cụm) hoặc 2.6% (20 cụm). Cột `cluster_boot` không dùng CR1 nên vẫn 0.923 ở 20 cụm. Đây là mô phỏng nhỏ của tôi (3.000 lần, một hạt giống); phép đo đã đăng ký trước nằm ngay dưới.

**Dự án đo được.** Stats-check cụm đầu tiên (README, seed 0, ≥ 50 cụm, chưa có CR1): phủ ngây thơ 0.951, 0.894, 0.801 ở ICC 0, 0.1, 0.3 so với cụm 0.946, 0.942, 0.944; kiểm định lật dấu cụm có tỷ lệ dương tính giả 0.029 đến 0.059. Khớp các cột `naive` và `miller` của mô phỏng ở trên. Ở 20 cụm, cùng báo cáo đó đo khoảng chuẩn cụm phủ 0.915 đến 0.936 (bị đánh dấu `undercovers` ở 24/24 ô), và README ghi đúng là hiện tượng "ít cụm" của Cameron & Miller. Repo sửa nó bằng CR1 sau khi đăng ký quy tắc trước (`82407bb`): nhận làm mặc định nếu trên mỗi seed trong ba seed mới (2001 đến 2003, cùng lưới 72 ô, 2.000 lần lặp) khoảng chuẩn cụm bị đánh dấu `undercovers` ở tối đa 16 ô và tối đa một nửa số ô của khoảng chưa hiệu chỉnh, và không ô nào `overcovers`. Kết quả: số ô bị đánh dấu **29 → 1, 34 → 2, 29 → 1** trên 72 ô, không có ô phủ thừa; quy tắc đạt nên CR1 là mặc định (`docs/results/cluster-small-sample.md`). Bootstrap cụm và các kiểm định lật dấu không đổi, và bootstrap cụm vẫn bị đánh dấu ở 17 đến 20 trong 24 ô có 20 cụm. Trên dữ liệu minh hoạ `runs/clustered-demo/results.jsonl` (200 item trong 40 cụm):

```python
import json

import numpy as np

scores = {}  # model -> {example_id: [điểm của từng lần chạy]}
cluster_of = {}  # example_id -> cluster_id
with open("runs/clustered-demo/results.jsonl") as results_file:
    for line in results_file:
        row = json.loads(line)
        model_scores = scores.setdefault(row["model"], {})
        model_scores.setdefault(row["example_id"], []).append(row["score"])
        cluster_of[row["example_id"]] = row["cluster_id"]

example_ids = sorted(scores["model_a"])
diffs_list = []
cluster_ids = []
for example_id in example_ids:
    mean_a = np.mean(scores["model_a"][example_id])
    mean_b = np.mean(scores["model_b"][example_id])
    diffs_list.append(mean_a - mean_b)
    cluster_ids.append(cluster_of[example_id])
diffs = np.array(diffs_list)

print(
    "items", diffs.size, "| clusters", len(set(cluster_ids)), "| mean diff", round(diffs.mean(), 3)
)
```

```
items 200 | clusters 40 | mean diff 0.093
```

Đoạn dưới **tiếp nối đoạn trên** (dùng lại `diffs` và `cluster_ids`):

```python
from evalkit.aggregate import cluster_randomization_test_p
from evalkit.aggregate import randomization_test_p
from evalkit.clustered import cluster_stats
from evalkit.clustered import encode_clusters

codes = encode_clusters(cluster_ids)
stats = cluster_stats(diffs, codes)

print("naive SE", round(stats.naive_se, 4), "| clustered SE", round(stats.cluster_se, 4))
print(
    "SE ratio",
    round(stats.se_ratio, 2),
    "| ICC",
    round(stats.icc, 2),
    "| DEFF",
    round(stats.deff, 2),
)
print(
    "z naive",
    round(diffs.mean() / stats.naive_se, 2),
    "| z clustered",
    round(diffs.mean() / stats.cluster_se, 2),
)
print("item sign-flip p   ", round(randomization_test_p(diffs), 4))
print("cluster sign-flip p", round(cluster_randomization_test_p(diffs, cluster_ids), 4))
```

```
naive SE 0.0282 | clustered SE 0.0439
SE ratio 1.56 | ICC 0.35 | DEFF 2.4
z naive 3.31 | z clustered 2.13
item sign-flip p    0.0021
cluster sign-flip p 0.0478
```

SE cụm lớn hơn SE ngây thơ 1.56 lần (Miller $\approx\sqrt{2.4}=1.55$, nhân thêm hệ số CR1 $\sqrt{40/39}=1.013$), nên $z$ giảm từ 3.31 xuống 2.13 và p từ 0.0021 lên 0.0478 (kiểm định lật dấu cụm không dùng CR1 nên p không đổi; trước khi có CR1 các số này là 1.54 lần và $z=2.16$). Trong `docs/results/clustered-demo.md`, sign test cấp item cho 0.00328 còn kiểm định cụm cho 0.0478 và sau Holm (3 cặp) 0.054: **kết luận đổi từ "rõ ràng" thành "chưa chắc"**. Trên MT-Bench (72 câu hỏi là cụm), ICC 0.46, SE cụm lớn hơn 1.10 lần; cặp gpt-3.5-turbo và claude-v1 có sign p 0.037 so với cụm 0.064 (báo cáo này sinh trước khi có CR1, nên là SE Miller chưa hiệu chỉnh). Trên HELM Lite, README ghi các cụm theo tập con (một phân tích hậu nghiệm "post-hoc sensitivity") làm số cặp phân giải được tụt từ 41 xuống 8 trên 90, DEFF khoảng 40, SE lớn hơn 3.8 đến 4.1 lần (cũng là SE Miller). Cụm theo đoạn văn (8 cụm, 17 item) thì không đổi gì.

**Khi nào hỏng.** Cụm sai (nhóm sai, hoặc thiếu `cluster_id`) làm SE cụm không có tác dụng; item không có cụm tự thành cụm một item. Cần đủ số cụm: CR1 chỉ vá phần thiếu nhỏ ở lưới đã đo (từ 20 cụm trở lên), còn với vài cụm thì nó không được kiểm, và bootstrap cụm vẫn phủ thiếu ở 20 cụm. DEFF dùng $m$ trung bình nên cụm không đều làm công thức kém chính xác. Mục 6 đã nhắc DEFF-inflated n chỉ đạt công suất 0.70 đến 0.76.

**Tự kiểm tra.** Một bộ đánh giá có 1000 câu hỏi nhưng chúng đến từ 20 bài đọc (mỗi bài 50 câu). Với ICC = 0.1, DEFF là bao nhiêu và "số mẫu hiệu dụng" là bao nhiêu? (Đáp án: $1+49\times 0.1=5.9$, hiệu dụng khoảng 169.)

## 8. Xếp hạng: Elo và Bradley–Terry

**Ý tưởng.** Từ các kết quả "A thắng B" trên từng item, ta muốn một thứ hạng. **Elo** (hệ chấm điểm cờ vua) cập nhật điểm từng trận một, nên kết quả phụ thuộc thứ tự trận. **Bradley–Terry** (BT) là mô hình xác suất tĩnh, tìm điểm số hợp lý nhất (maximum likelihood, MLE) cho **toàn bộ** các trận cùng lúc, không phụ thuộc thứ tự. Chatbot Arena chuyển từ Elo sang BT chính vì lý do đó (Chiang et al. 2024, [arXiv 2403.04132](https://arxiv.org/abs/2403.04132), trích trong `docs/sota-review.md`).

**Toán.** Elo: $E_A = 1/(1+10^{(R_B-R_A)/400})$, $R_A \leftarrow R_A + K(S_A-E_A)$ với $K=32$ (`compute_elo_ratings`, `aggregate.py:230`). BT: $P(A\succ B)=\sigma(\theta_A-\theta_B)$. Gọi $W_i$ là số trận thắng của $i$ và $N_{ij}$ là số trận giữa $i$ và $j$; MLE thoả phương trình điểm $W_i=\sum_j N_{ij}\,\sigma(\theta_i-\theta_j)$ cho mọi $i$: số thắng quan sát bằng số thắng kỳ vọng. `fit_theta` (`ranking.py:66`) giải bằng Newton có giảm bước; `bradley_terry_ratings` (`:124`) quy về thang Elo.

```python
import numpy as np

from evalkit.aggregate import build_pairwise_matches

rng = np.random.default_rng(0)
true_accuracy = {"strong": 0.8, "mid": 0.6, "weak": 0.4}  # 3 mô hình, độ chính xác thật khác nhau
n_items = 60

examples = {}  # example_id -> {model: điểm 0/1}
for i in range(n_items):
    outcomes = {}
    for model, accuracy in true_accuracy.items():
        outcomes[model] = float(rng.random() < accuracy)
    examples[f"e{i:03d}"] = outcomes

matches = build_pairwise_matches(examples)
print("games", len(matches), "(incl. ties)")
```

```
games 180 (incl. ties)
```

Đoạn dưới **tiếp nối đoạn trên** (dùng lại `matches`), chạy Elo và BT trên ba thứ tự trận:

```python
from evalkit.aggregate import compute_elo_ratings
from evalkit.ranking import bradley_terry_ratings


def pair_key(match):
    # sắp theo cặp mô hình (hai phần tử đầu của mỗi trận)
    return (match[0], match[1])


def rounded(ratings):
    # làm tròn rating, sắp theo tên mô hình cho dễ so
    result = {}
    for name, rating in sorted(ratings.items()):
        result[name] = round(rating)
    return result


orders = {
    "item order": matches,
    "grouped by pair": sorted(matches, key=pair_key),
    "reversed": matches[::-1],
}
for order_name, ordered in orders.items():
    print("Elo", order_name.ljust(16), rounded(compute_elo_ratings(ordered)))
for order_name, ordered in orders.items():
    print("BT ", order_name.ljust(16), rounded(bradley_terry_ratings(ordered, ridge=0.0)))
```

```
Elo item order       {'mid': 1048, 'strong': 991, 'weak': 961}
Elo grouped by pair  {'mid': 1051, 'strong': 999, 'weak': 950}
Elo reversed         {'mid': 970, 'strong': 1080, 'weak': 950}
BT  item order       {'mid': 1002, 'strong': 1049, 'weak': 949}
BT  grouped by pair  {'mid': 1002, 'strong': 1049, 'weak': 949}
BT  reversed         {'mid': 1002, 'strong': 1049, 'weak': 949}
```

Đoạn dưới **tiếp nối đoạn trên** (dùng lại `matches`, `compute_elo_ratings`, `bradley_terry_ratings`), xáo trộn thứ tự 20 lần:

```python
import random

elo_mid = []
bt_mid = []
for seed in range(20):
    shuffled = matches[:]
    random.Random(seed).shuffle(shuffled)
    elo_mid.append(compute_elo_ratings(shuffled)["mid"])
    bt_mid.append(bradley_terry_ratings(shuffled)["mid"])

print("20 shuffles, rating of 'mid':")
print("   Elo min", round(min(elo_mid)), "| max", round(max(elo_mid)))
print("   BT  min", round(min(bt_mid), 3), "| max", round(max(bt_mid), 3))
```

```
20 shuffles, rating of 'mid':
   Elo min 970 | max 1051
   BT  min 1001.971 | max 1001.971
```

Đoạn dưới **tiếp nối đoạn trên** (dùng lại `matches`, `bradley_terry_ratings`), kiểm tra phương trình điểm của BT:

```python
import numpy as np

from evalkit.ranking import win_matrix

names, wins = win_matrix(matches)  # wins[i][j] = số lần i thắng j
ratings = bradley_terry_ratings(matches)
theta = np.array(
    [(ratings[name] - 1000) / 400 * np.log(10) for name in names]
)  # đổi thang Elo về logit
games = wins + wins.T
win_probability = 1 / (1 + np.exp(-(theta[:, None] - theta[None, :])))

print(names)
print("observed wins  ", wins.sum(axis=1).round(3))
print("expected at MLE", (games * win_probability).sum(axis=1).round(3))
```

```
['mid', 'strong', 'weak']
observed wins   [60.5 72.5 47. ]
expected at MLE [60.5 72.5 47. ]
```

Đây là dữ liệu mô phỏng 60 item, ba mô hình có độ chính xác thật 0.8, 0.6, 0.4. Elo xếp `mid` (1048) **trên** `strong` (991) khi chơi theo thứ tự item, và xếp `strong` (1080) trên `mid` (970) khi đảo ngược thứ tự: cùng một dữ liệu, hai thứ hạng đối nghịch; qua 20 lần xáo trộn, điểm `mid` dao động từ 970 đến 1051, tức rộng 81 điểm. BT cho cùng một kết quả (`mid` = 1001.971) cho mọi thứ tự, và nghiệm thoả đúng phương trình điểm (thắng quan sát = thắng kỳ vọng ở cả ba mô hình). Cơ chế chung của Elo: mỗi trận dịch điểm tối đa $K=32$ nên các trận về sau ảnh hưởng nhiều hơn các trận đầu (**[INFERENCE]**: đây là giải thích tiêu chuẩn về Elo; tôi không tách riêng vai trò của $K$ và của các trận hoà trong mô phỏng này). Mô phỏng chỉ có 60 item nên nhiễu mẫu cũng góp phần vào việc `mid` vượt `strong`; điểm cần nhớ là thứ hạng của Elo đổi theo thứ tự trận còn BT thì không.

**Dự án đo được.** README ghi tài liệu `docs/results/helm-lite-study.md`: Kendall $\tau$ giữa BT và xếp hạng công bố là 0.866, trong khi dự đoán tiền đăng ký là $\ge 0.9$ (**dự đoán sai**, và repo báo cáo là sai). Cặp liền kề giữ thứ tự ở ít nhất 97.5% số lần bootstrap trong 41/90 cặp. Một ví dụ cụ thể: DeepSeek v3 được công bố hạng 3 nhưng BT xếp hạng 10 (khoảng 8 đến 12).

**Khi nào hỏng.** BT cần các mô hình **nối được** bằng một đồ thị so sánh; nếu một mô hình thắng tất cả hoặc thua tất cả thì MLE không tồn tại (theta vô hạn) và repo ném lỗi, hoặc dùng `ridge > 0` để sửa (`test_missing_mle_raises_and_ridge_repairs`). BT cũng giả định xếp hạng một chiều, không mô tả được các vòng thắng "kéo-búa-bao" giữa các mô hình.

**Tự kiểm tra.** Vì sao `build_pairwise_matches` (`aggregate.py:274`) sắp trận theo `example_id` (xen kẽ các cặp) thay vì theo cặp mô hình? Nhìn vào dòng "grouped by pair" ở trên: nó vẫn cho `mid` > `strong`. Có phải cách xen kẽ đã "đủ tốt" cho Elo không?

## 9. LLM làm giám khảo

**Ý tưởng.** Với câu hỏi mở ("viết email xin việc"), không có đáp án để khớp chuỗi. Giải pháp phổ biến: dùng một mô hình lớn làm giám khảo (judge) so hai câu trả lời. Zheng et al. 2023 ([arXiv 2306.05685](https://arxiv.org/abs/2306.05685), bài MT-Bench, trích trong `docs/sota-review.md`) chỉ ra giám khảo GPT-4 đồng thuận với người ngang mức người với nhau. Nhưng giám khảo là một đối tượng cần được **kiểm định** như mọi bộ chấm điểm khác (tầng validity).

### 9.1 Thiên vị vị trí và quyết định theo hai thứ tự

**Ý tưởng.** Giám khảo có xu hướng chọn câu trả lời xuất hiện ở vị trí nhất định. Cách chữa: hỏi hai lần, hoán đổi thứ tự, và chỉ giữ phán quyết nếu cả hai lần cùng chỉ một câu; khác nhau thì coi là hoà. Hàm: `resolve` (`~/Desktop/tue/coding/evalkit/src/evalkit/judge.py:224`), `position_flip_rate` (`:320`).

**Code.** Một giám khảo giả lập có độ thiên vị vị trí và nhiễu:

```python
import numpy as np

rng = np.random.default_rng(0)
n_items = 20_000
gap = 1.5  # chênh lệch chất lượng thật giữa hai câu trả lời
bias = 0.5  # giám khảo thiên về câu ở khe 1

a_is_better = rng.random(n_items) < 0.5
truth = np.where(a_is_better, "A", "B")
quality_gap = np.where(a_is_better, gap, -gap)  # A trừ B, theo cảm nhận của giám khảo

a_in_slot1 = quality_gap + bias + rng.normal(0, 1, n_items) > 0  # thứ tự 1: A ở khe 1
b_in_slot1 = -quality_gap + bias + rng.normal(0, 1, n_items) > 0  # thứ tự 2: B ở khe 1
verdict_1 = np.where(a_in_slot1, "A", "B")
verdict_2 = np.where(b_in_slot1, "B", "A")  # đã đổi về nhãn gốc
agree = verdict_1 == verdict_2


def fraction(flags):
    # tỷ lệ True, làm tròn 3 chữ số
    return round(float(flags.mean()), 3)


print(
    "one order : accuracy",
    fraction(verdict_1 == truth),
    "| says A",
    fraction(verdict_1 == "A"),
    "(truth 0.5)",
)
print("both orders: disagree on", fraction(~agree), "of items")
print("both orders: accuracy where they agree", fraction(verdict_1[agree] == truth[agree]))
```

```
one order : accuracy 0.91 | says A 0.565 (truth 0.5)
both orders: disagree on 0.171 of items
both orders: accuracy where they agree 0.996
```

Bảng `resolve` cho phán quyết lần một là `A` (chạy độc lập):

```python
from evalkit.judge import resolve

second_order_verdicts = ["A", "B", "tie", "invalid"]  # phán quyết lần hai, lần một luôn là "A"

for second in second_order_verdicts:
    print("resolve('A',", repr(second), ") ->", resolve("A", second))
```

```
resolve('A', 'A' ) -> A
resolve('A', 'B' ) -> tie
resolve('A', 'tie' ) -> tie
resolve('A', 'invalid' ) -> tie
```

Đây là mô phỏng đồ chơi (các tham số `gap` và `bias` do tôi chọn, không đo từ API). Nó cho thấy cơ chế: một thứ tự đơn có độ chính xác 0.91 nhưng thiên về `A` (56.5% so với thật 0.5); khi hai thứ tự đồng ý, độ chính xác lên 0.996, và cái giá là 17.1% item bị coi là hoà. Đoạn thứ hai (bảng `resolve`) cho thấy mọi bất đồng, kể cả một phán quyết `invalid`, đều thành hoà. Đánh đổi là **chi phí gấp đôi** số lần gọi và tăng số hoà.

**Dự án đo được (MT-Bench, README).** Giám khảo claude-sonnet-5-5 trên 1000 item (72 câu hỏi): tỷ lệ bất đồng giữa hai thứ tự (flip rate) 7.2% [5.5, 8.8]; trong đó 2.9% là "giữ nguyên vị trí" (luôn chọn cùng một khe, bất kể nội dung) tức thiên vị vị trí thuần tuý. Tỷ lệ hoà của giám khảo 14.5% so với người 23.3%: giám khảo "dứt khoát" hơn người.

### 9.2 Độ đồng thuận S1 và S2, và kappa

**Định nghĩa** (`judge_stats.py`, `ValItem` ở `:38`, `AgreementData` ở `:143`). Mỗi item có nhiều phiếu của người. **S1** (hoà tính như một nhãn): với mỗi item lấy tỷ lệ phiếu người trùng phán quyết của giám khảo (hoà khớp hoà), rồi trung bình qua item. **S2** (loại hoà): chỉ so các cặp mà cả hai bên đều không hoà. Hàm này lấy cấu trúc từ Zheng et al. Với **kappa** Cohen $\kappa=(p_o-p_e)/(1-p_e)$, trong đó $p_o$ là đồng thuận quan sát và $p_e$ là đồng thuận kỳ vọng do tình cờ khi biết tần suất nhãn của từng bên.

```python
import numpy as np

from evalkit.judge_stats import AgreementData
from evalkit.judge_stats import ValItem


def make_item(cluster, verdict, votes):
    # một item: phán quyết của giám khảo kèm các phiếu của người
    return ValItem(cluster=cluster, verdict=verdict, votes=tuple(votes), length_diff=0.0)


items = [
    make_item("q1", "A", [("h1", "A"), ("h2", "A")]),
    make_item("q2", "A", [("h1", "B"), ("h2", "tie")]),
    make_item("q3", "tie", [("h1", "A"), ("h2", "tie")]),
    make_item("q4", "B", [("h1", "B")]),
]
stats = AgreementData(items).statistics(np.ones(4))  # trọng số mỗi item = 1

for key in ("jh_s1", "jh_s2", "hh_s1", "hh_s2"):
    print(key, round(float(stats[key]), 4))
```

```
jh_s1 0.625
jh_s2 0.6667
hh_s1 0.3333
hh_s2 1.0
```

Hai ví dụ về kappa (chạy độc lập):

```python
import numpy as np

from evalkit.panel import codes
from evalkit.panel import cohen_kappa

judge_always_a = codes(["A"] * 100)
human_labels = codes(["A"] * 90 + ["B"] * 10)
agreement = float((judge_always_a == human_labels).mean())
print("always-A judge: agreement", agreement, "| kappa", cohen_kappa(judge_always_a, human_labels))

rng = np.random.default_rng(1)
human = rng.choice([1, -1], size=1000, p=[0.5, 0.5])
judge = np.where(rng.random(1000) < 0.9, human, -human)  # đúng 90% trên nhãn cân bằng
agreement = float((judge == human).mean())
print(
    "balanced labels: agreement",
    round(agreement, 3),
    "| kappa",
    round(cohen_kappa(judge, human), 3),
)
```

```
always-A judge: agreement 0.9 | kappa 0.0
balanced labels: agreement 0.902 | kappa 0.804
```

Kiểm tra tay đồng thuận giám khảo với người (`jh`): S1 qua bốn item là $(1+0+0.5+1)/4=0.625$; S2 chỉ lấy q1, q2, q4 (q3 bị loại vì giám khảo hoà) $=(1+0+1)/3=0.6667$. Đồng thuận người với người (`hh`): S1 $=(1+0+0)/3=0.333$; S2 chỉ còn q1 (các item khác thiếu cặp phiếu cùng không hoà) nên bằng 1.0, mẫu rất nhỏ. Đoạn kappa (đoạn thứ hai) là lý do dùng kappa: giám khảo luôn nói "A" khớp 90% phiếu người nhưng kappa = 0.0 (không có thông tin), trong khi giám khảo thật sự đúng 90% trên nhãn cân bằng có kappa 0.804.

**Dự án đo được.** Tôi chạy lại đường replay của repo (`uv run --offline python scripts/mtbench_judge.py score --split test --boot 300`, đọc từ cache có sẵn, không gọi API; dùng 300 lần bootstrap thay vì 2000 nên khoảng tin cậy hơi khác README, các điểm ước lượng giống nhau):

| Chỉ số (1000 item, 72 câu hỏi) | Giám khảo | Tham chiếu |
|---|---|---|
| Đồng thuận S1 (với người) | 67.8% | người–người 66.8%; GPT-4 65.2% |
| Đồng thuận S2 | 86.0% | người–người 84.2%; GPT-4 85.4% |
| kappa S1 (3 nhãn) / S2 (A, B) | 0.499 / 0.729 | |
| Giám khảo − GPT-4, S1 / S2 | +2.5 pp / +0.6 pp | biên quyết định δ = 5 pp |
| Tương quan Spearman với chênh lệch độ dài | 0.370 | người 0.379 |

(Số GPT-4 là con số phát hành kèm bộ dữ liệu của Zheng et al., đếm trên cùng các item.) Giám khảo đạt mức người–người và không kém GPT-4 trong biên 5 điểm phần trăm tiền đăng ký. Giám khảo cũng **thiên về câu dài** ở mức 0.370, gần như đúng mức của người (0.379), nên đây không phải thiên vị riêng của mô hình.

### 9.3 Hội đồng giám khảo và thiên vị tự ưu ái

**Ý tưởng.** Một hội đồng nhiều giám khảo nhỏ có thể tốt hơn một giám khảo lớn (ý tưởng PoLL của Verga et al. 2024, "Replacing Judges with Juries", được `docs/protocol-judge-panel.md` trích; tôi không đọc bài gốc). Hai cách gộp (`panel.py`): **majority** (`:55`) chọn bên có hơn nửa phán quyết, ngược lại hoà; **mean** (`:73`) lấy trung bình các phiếu theo thứ tự có dấu và so với dải hoà 0.2.

```python
from evalkit.panel import majority_vote

panels = [
    ("A", "A", "B"),
    ("A", "tie", "tie"),
    ("A", "B", "tie"),
    ("B", "B", "B"),
]

for votes in panels:
    print(votes, "->", majority_vote(votes))
```

```
('A', 'A', 'B') -> A
('A', 'tie', 'tie') -> tie
('A', 'B', 'tie') -> tie
('B', 'B', 'B') -> B
```

Cách gộp mean (chạy độc lập):

```python
from evalkit.panel import mean_vote

VOTE_VALUE = {"A": 1, "B": -1, "tie": 0}

panels = [
    ("A", "A", "A", "A", "tie", "B"),
    ("A", "A", "tie", "tie", "tie", "B"),
    ("A", "A", "A", "tie", "tie", "B"),
]


def average_vote(votes):
    # trung bình phiếu có dấu: A = +1, B = -1, tie = 0
    total = 0
    for vote in votes:
        total += VOTE_VALUE[vote]
    return total / len(votes)


for votes in panels:
    print(votes, "mean", round(average_vote(votes), 3), "->", mean_vote(votes))
```

```
('A', 'A', 'A', 'A', 'tie', 'B') mean 0.5 -> A
('A', 'A', 'tie', 'tie', 'tie', 'B') mean 0.167 -> tie
('A', 'A', 'A', 'tie', 'tie', 'B') mean 0.333 -> A
```

Độ ưu ái `excess` (chạy độc lập):

```python
from evalkit.panel import excess

split_humans = ["A", "tie", "B"]
agreeing_humans = ["A", "A", "A"]

print("judge says A; humans split A/tie/B -> excess", excess("A", split_humans, side=1))
print("judge says A; humans all say A     -> excess", excess("A", agreeing_humans, side=1))
```

```
judge says A; humans split A/tie/B -> excess 1.0
judge says A; humans all say A     -> excess 0.0
```

**Thiên vị tự ưu ái (self-preference).** Một giám khảo có thể ưu ái câu trả lời giống giọng của chính nó. `excess` (`panel.py:180`) đo: điểm giám khảo cho bên `claude-v1` (+1 thắng, 0 hoà, −1 thua) trừ điểm trung bình phiếu người cho cùng bên. Ví dụ đầu: người chia ba phiếu A, hoà, B (điểm trung bình 0), giám khảo cho A thắng (+1): excess = +1. Nếu người đồng ý thì excess = 0.

**Dự án đo được (`docs/results/judge-panel-mtbench.md`, 160 item, 96 có claude-v1).** Majority S1 73.5% [66.5, 80.1]; hội đồng hơn Sonnet đơn +2.9 pp [+0.4, +5.9], và theo quy tắc tiền đăng ký đây là "superior". Nhưng báo cáo tự cảnh báo: cận dưới chỉ 0.4 trên 0, không hiệu chỉnh so sánh bội, và hội đồng kém Opus đơn −1.3 pp [−3.9, +0.8], nên lợi ích chủ yếu đến từ Opus nằm trong hội đồng. Cách gộp mean so với Opus S1 cho −3.1 pp [−6.6, −0.2] (inferior): một so sánh thay đổi kết luận nếu chọn cách gộp khác, minh hoạ vì sao cách gộp chính phải đăng ký trước. Hội đồng giảm flip rate xuống 2.5%, giá 3.3 lần Sonnet ($57.13 so với $17.44 cho 1000 phán quyết, theo giá giả định). Tự ưu ái: excess Haiku +0.013 [−0.14, +0.17], Sonnet +0.034, Opus −0.008, GPT-4 làm đối chứng −0.029; tất cả các khoảng đều chứa 0 và có độ rộng cỡ ±0.15, nên chỉ có thể nói "không phát hiện được", không phải "không có".

**Khi nào hỏng.** Giám khảo chỉ đúng khi so với phiếu người, mà phiếu người cũng nhiễu (người–người chỉ 66.8% ở S1). Giám khảo thiên vị độ dài như người, nên không phát hiện được rằng câu dài không phải lúc nào cũng tốt. Một giám khảo được kiểm định trên MT-Bench không nhất thiết tin cậy trên miền khác.

**Tự kiểm tra.** Giám khảo cho 14.5% hoà, người cho 23.3% hoà. Chỉ số nào (S1 hay S2) bị ảnh hưởng bởi chênh lệch này, và vì sao S2 là cách an toàn hơn để nhìn "khả năng chọn đúng khi có người thắng rõ"?

## 10. Hiệu lực: contamination, Min-K%, IRT

### 10.1 Biến thể bài toán để thăm dò rò rỉ (GSM-Symbolic)

**Ý tưởng.** Nếu mô hình đã thấy bài test trong dữ liệu huấn luyện, điểm cao có thể chỉ là trí nhớ. Mirzadeh et al. 2024 (GSM-Symbolic, [arXiv 2410.05229](https://arxiv.org/abs/2410.05229), trích trong README) đổi các con số trong bài toán và hỏi lại: mô hình hiểu cách giải thì điểm không đổi, mô hình nhớ thì điểm giảm. `contamination.py` biến mỗi bài GSM8K thành **template** (câu hỏi có ô thay thế cùng các bước tính), sinh biến thể và tính đáp án bằng bộ giải xác định (không nhờ mô hình tính đáp án). Hàm: `build_template` (`:394`), `make_variants` (`:693`), `drop_analysis` (`:803`).

```python
import json

from evalkit.contamination import Template
from evalkit.contamination import make_variants
from evalkit.contamination import slot_grid
from evalkit.contamination import solve

with open("data/contamination/templates.jsonl") as templates_file:
    template = Template.from_json(json.loads(templates_file.readline()))

print(template.question)
for slot in template.slots:
    status = "frozen" if slot.frozen else "free"
    print("slot:", slot.text, slot.value, status, slot.freeze_reason)
print(
    "steps:", template.steps, "| gold:", template.gold, "| solver on original:", solve(template)[-1]
)
print("slot_grid of '20':", slot_grid(template.slots[1]))

for variant in make_variants(template, 2):
    print("variant gold", variant.gold, "| values", [str(value) for value in variant.values])
    print("  ", variant.question)
```

```
At a certain grade level, three-fourths of students have a desktop computer at home. If 20 students do not have desktop computers, how many students are there at that grade level?
slot: three 3 frozen part of a fraction
slot: 20 20 free 
steps: ('4*s1',) | gold: 80 | solver on original: 80
slot_grid of '20': (Fraction(5, 1), 2, 6)
variant gold 40 | values ['3', '10']
   At a certain grade level, three-fourths of students have a desktop computer at home. If 10 students do not have desktop computers, how many students are there at that grade level?
variant gold 120 | values ['3', '30']
   At a certain grade level, three-fourths of students have a desktop computer at home. If 30 students do not have desktop computers, how many students are there at that grade level?
```

Độ nhạy của thiết kế này (MDE) với 140 bài gốc (chạy độc lập):

```python
from evalkit.aggregate import minimum_detectable_effect

mde = minimum_detectable_effect(0.132, 140, alpha=0.025)  # 140 bài gốc, SD hiệu cặp 0.132
print("MDE at 140 sources:", round(mde, 4))
```

```
MDE at 140 sources: 0.0344
```

Điểm hay: ô `three` bị **đóng băng** vì là một phần của phân số `three-fourths`; thay nó làm vỡ nghĩa câu. Ô `20` được thay bằng bội số của 5 trong khoảng [10, 30], đáp án biến thể được tính từ bước `4*s1` (40 và 120). Bộ giải trên bài gốc phải trả đúng đáp án gốc (80), là một bài kiểm tra tính đúng đắn của template.

**Dự án đo được (`docs/results/contamination-gsm.md`).** 140 bài, mỗi bài 2 biến thể. Haiku: 96.4% giảm còn 94.3%, độ giảm +2.1 pp [0.0, +4.6], p Holm 0.219, MDE 3.4 pp (khớp 0.0344 ở trên). Sonnet 4.5: 95.7% tăng lên 97.1%, độ giảm −1.4 pp [−3.9, +0.4], p Holm 0.375. Kết luận theo quy tắc `verdict` (`contamination.py:846`): **không phát hiện được sự sụt giảm**.

**Khi nào hỏng.** Kết quả vô giá trị (null) không chứng minh không có rò rỉ: với MDE 3.4 pp, một sụt giảm 2 pp nằm dưới ngưỡng phát hiện. Hơn nữa, một mô hình có thể đã học cả **khuôn bài toán** (cấu trúc) chứ không chỉ con số, và biến thể số vẫn chỉ là dạng nhẹ nhất của khuôn đó. Repo ghi rõ hạn chế này trong protocol.

### 10.2 Min-K% Prob

**Ý tưởng.** Shi et al. 2023 ([arXiv 2310.16789](https://arxiv.org/abs/2310.16789), trích trong README) đề xuất đoán một văn bản có nằm trong dữ liệu huấn luyện: văn bản "đã thấy" ít có token có xác suất rất thấp. Lấy trung bình log-xác suất của $K\%$ token **thấp nhất** (`min_k_prob`, `mink.py:25`) làm điểm, càng cao càng giống "thành viên".

```python
from evalkit.mink import mean_logprob
from evalkit.mink import min_k_prob

seen = [-1.0, -1.1, -0.5, -2.0, -1.0, -0.8, -1.2, -0.9, -1.1, -1.0]
unseen = [-1.0, -1.1, -0.5, -9.0, -1.0, -0.8, -1.2, -0.9, -9.0, -1.0]  # hai token cực hiếm

print(
    "Min-K%(20): seen", round(min_k_prob(seen, 20), 3), "| unseen", round(min_k_prob(unseen, 20), 3)
)
print(
    "mean logprob: seen", round(mean_logprob(seen), 3), "| unseen", round(mean_logprob(unseen), 3)
)
```

```
Min-K%(20): seen -1.6 | unseen -9.0
mean logprob: seen -1.06 | unseen -2.55
```

Dữ liệu thật: 132 cặp bài GSM8K gốc và bản diễn đạt lại (chạy độc lập):

```python
import json

logprobs = {}  # (id, "original" | "paraphrase") -> log-xác suất từng token
with open("data/mink/logprobs-qwen2.5-0.5b.jsonl") as logprobs_file:
    for line in logprobs_file:
        record = json.loads(line)
        logprobs[(record["id"], record["kind"])] = record["logprobs"]

kept_ids = []  # chỉ giữ các cặp đã qua bước lọc
with open("data/mink/pairs.jsonl") as pairs_file:
    for line in pairs_file:
        pair = json.loads(line)
        if pair["status"] == "kept":
            kept_ids.append(pair["id"])

originals = []
paraphrases = []
for pair_id in kept_ids:
    originals.append(logprobs[(pair_id, "original")])
    paraphrases.append(logprobs[(pair_id, "paraphrase")])

print("kept pairs", len(kept_ids))
```

```
kept pairs 132
```

Đoạn dưới **tiếp nối đoạn trên** (dùng lại `originals` và `paraphrases`):

```python
from evalkit.mink import auroc
from evalkit.mink import mean_logprob
from evalkit.mink import min_k_prob
from evalkit.mink import paired_auroc_ci


def min_k_20(token_logprobs):
    return min_k_prob(token_logprobs, 20)


def score_all(score_function, texts_logprobs):
    # chấm điểm từng bài bằng một hàm điểm
    scores = []
    for token_logprobs in texts_logprobs:
        scores.append(score_function(token_logprobs))
    return scores


for label, score_function in (("Min-K% K=20", min_k_20), ("mean log-prob", mean_logprob)):
    original_scores = score_all(score_function, originals)
    paraphrase_scores = score_all(score_function, paraphrases)
    value, low, high = paired_auroc_ci(original_scores, paraphrase_scores, n_boot=2000, seed=0)
    print(
        "AUROC", label.ljust(14), round(value, 3), "| 95% CI", round(low, 3), "to", round(high, 3)
    )

print(
    "AUROC token count alone:",
    round(auroc(score_all(len, originals), score_all(len, paraphrases)), 3),
)
```

```
AUROC Min-K% K=20    0.535 | 95% CI 0.477 to 0.594
AUROC mean log-prob  0.624 | 95% CI 0.568 to 0.677
AUROC token count alone: 0.422
```

Đoạn đầu minh hoạ cơ chế trên dữ liệu đồ chơi: hai token cực hiếm kéo Min-K% từ −1.6 xuống −9.0, trong khi log-xác suất trung bình chỉ đổi −1.06 thành −2.55. Đoạn thứ ba cho AUROC trên dữ liệu thật (Qwen2.5-0.5B, 132 cặp bài GSM8K gốc và bản diễn đạt lại): **0.535 [0.477, 0.594]**, khoảng chứa 0.5, nên protocol xếp loại "không phát hiện được hiệu ứng". Log-xác suất trung bình tách tốt hơn (0.624). Đáng chú ý nhất: **chỉ riêng số token** đã cho AUROC 0.422, lệch khỏi 0.5 theo chiều ngược (bản gốc ngắn hơn bản diễn đạt lại; trung vị 57 so với 64 token). README ghi 0.421; tôi tính ra 0.422 và không biết lý do chênh 0.001.

README báo cáo thẳng: trong 4 dự đoán tiền đăng ký, 3 sai. Đây cũng là một demo phương pháp, không phải kiểm toán rò rỉ; protocol ghi rõ điều đó. Hệ quả: cặp gốc và diễn đạt lại khác nhau về độ dài, cách dùng từ và độ hiếm token, nên bất kỳ AUROC nào ở đây đều lẫn các yếu tố gây nhiễu đó, kể cả 0.624 của log-xác suất trung bình (**[INFERENCE]**, căn cứ vào việc số token đơn thuần đã lệch khỏi 0.5).

**Khi nào hỏng.** Không có nhãn "chắc chắn là thành viên" cho các mô hình hiện đại, nên không thể kiểm AUROC theo cách chuẩn; ta chỉ có thể so cặp bản gốc và bản diễn đạt lại, vốn chứa các khác biệt gây nhiễu.

### 10.3 Tập con neo và IRT

**Ý tưởng.** HELM Lite có 10,200 item; chạy một mô hình mới trên toàn bộ tốn nhiều. Polo et al. 2024 (tinyBenchmarks, [arXiv 2402.14992](https://arxiv.org/abs/2402.14992)) chọn khoảng 100 **item neo** (anchor) sao cho điểm trên 100 item đó dự đoán điểm trên toàn bộ. **IRT** (item response theory, lý thuyết đáp ứng item) mô hình hoá xác suất mô hình $j$ đúng item $i$ là $\sigma(a_i\theta_j - c_i)$, với $\theta_j$ là "năng lực", $c_i/a_i$ là độ khó, $a_i$ là độ phân biệt (`irt.py`). Ba bộ chọn neo trong `irt_subset.py`: ngẫu nhiên (`random_anchors`, `:122`), phân tầng theo kịch bản (`stratified_anchors`, `:127`), và "anchor-correct": gom cụm k-means các item theo vector đúng-sai của mô hình huấn luyện, lấy đại diện mỗi cụm. Bộ ước lượng "blend" trộn 0.5 điểm trung bình neo với 0.5 ước lượng IRT (`BLEND = 0.5`, `irt_subset.py:34`). Tôi tái hiện cả bốn con số chính trên dữ liệu thật:

```python
from pathlib import Path

import numpy as np

from evalkit.irt_subset import N_ANCHORS
from evalkit.irt_subset import Problem
from evalkit.irt_subset import load_matrix
from evalkit.irt_subset import reference_draws
from evalkit.irt_subset import _model_order  # hàm nội bộ của evalkit, chưa có bản public

results_path = Path("runs/helm-lite/results.jsonl")
model_names = _model_order(results_path)
problem = Problem.from_matrix(load_matrix(results_path, model_names))
n_models, n_items = problem.values.shape
print("models", n_models, "| items", n_items, "| anchors", N_ANCHORS)

draws = reference_draws(problem, 100, 0)  # 100 lần chọn neo ngẫu nhiên, 100 lần phân tầng
for strategy, metrics_list in draws.items():
    taus = [metric.tau for metric in metrics_list]
    maes = [metric.mae for metric in metrics_list]
    print(
        strategy.ljust(10),
        "mean tau",
        round(np.mean(taus), 3),
        "| mean MAE",
        round(np.mean(maes), 4),
    )
```

```
models 91 | items 10200 | anchors 100
random     mean tau 0.775 | mean MAE 0.0408
stratified mean tau 0.826 | mean MAE 0.0302
```

Đoạn dưới **tiếp nối đoạn trên** (dùng lại `problem` và `n_models`), chạy cross-fit 4 gấp:

```python
from evalkit.irt_subset import estimate_all
from evalkit.irt_subset import metrics

everyone = np.arange(n_models)
truth_all = problem.truth(everyone)
shuffled = np.random.default_rng(np.random.SeedSequence([0, 9999])).permutation(n_models)

out_of_fold = {}  # (cách chọn neo, bộ ước lượng, mô hình IRT) -> điểm dự đoán mỗi mô hình
for fold, held_out in enumerate(np.array_split(shuffled, 4)):
    test = np.sort(held_out)
    train = np.sort(np.setdiff1d(everyone, held_out))  # mô hình kiểm tra không có mặt khi chọn neo
    seed = np.random.SeedSequence([0, 9998, fold])
    for key, estimate in estimate_all(problem, train, test, seed).items():
        out_of_fold.setdefault(key, np.zeros(n_models))[test] = estimate

keys_to_show = [
    ("random", "anchor-mean", "-"),
    ("stratified", "anchor-mean", "-"),
    ("anchor-correct", "blend", "2pl"),
]
for key in keys_to_show:
    result = metrics(out_of_fold[key], truth_all)
    print(key, "tau", round(result.tau, 3), "| MAE", round(result.mae, 4))
```

```
('random', 'anchor-mean', '-') tau 0.717 | MAE 0.0412
('stratified', 'anchor-mean', '-') tau 0.772 | MAE 0.0377
('anchor-correct', 'blend', '2pl') tau 0.847 | MAE 0.0202
```

Đọc kết quả: 100 neo ngẫu nhiên trung bình cho Kendall $\tau$ 0.775 với toàn bộ 91 mô hình (README: 0.775); phân tầng 0.826. Trong **cross-fit 4 gấp** (mô hình kiểm tra không bao giờ có mặt khi chọn neo và khớp IRT), phương pháp neo-đúng + blend + 2PL đạt $\tau$ **0.847**, MAE 0.0202, so với neo ngẫu nhiên 0.717 (MAE 0.0412) và phân tầng 0.772 (MAE 0.0377), khớp số README. Ở cấp mô hình-kiểm-tra (50 lần chia), README ghi lợi thế +0.026 $\tau$ [+0.009, +0.043], +0.0077 MAE so với baseline phân tầng. Đây là lợi thế nhỏ chứ không phải áp đảo. Sau này repo chấm các dự đoán tiền đăng ký của protocol (báo cáo `docs/results/helm-lite-irt-subset.md`, mục "Predictions vs outcome"): **2 trong 7 dự đoán đúng, 5 sai**, trong đó dự đoán 1 (baseline phân tầng $\tau$ 0.814, MAE 0.0304, thấp hơn mức dự đoán $\ge 0.85$ và $<0.03$) và dự đoán 3b ("không phát hiện khác biệt" là kết quả khả dĩ nhất; thực tế là "beats").

**Giới hạn cũ: các lần khớp chưa hội tụ, và phép kiểm tra.** Các lần khớp IRT chạy cố định 60 vòng (sweep) và thay đổi log-likelihood ở vòng cuối còn xa 0 (trung vị 0.172 cho 1PL, 0.033 cho 2PL). Câu hỏi là kết quả chính có phụ thuộc vào việc dừng sớm không. Repo đăng ký trước quy tắc (`|ΔMAE| < 0.002` và `|Δτ| < 0.01` thì giữ kết quả 60 vòng) rồi chạy lại với tối đa 240 vòng (`--sweeps 240 --tol 1e-4`, cờ `IrtFit.converged`). Kết quả: $\tau$ 0.840 và MAE 0.0226 của phương pháp chính **không đổi** (|Δτ| 0.000, |ΔMAE| 0.0000), nên kết quả 60 vòng được giữ. Nhưng 240 vòng cũng chưa đưa các lần khớp về dung sai $10^{-4}$: 48/50 lần khớp 2PL và 50/50 lần khớp 1PL vẫn trượt. Đọc đúng là "ổn định, chưa hội tụ": kết luận không nhạy với số vòng, còn chuyện mô hình IRT đã hội tụ thì chưa được chứng minh. (Các hàng `anchor-irt`, chọn neo từ lần khớp 2PL, mới là phần phụ thuộc vào số vòng, theo README.)

**Khi nào hỏng.** Item neo chọn từ tập mô hình huấn luyện nên dự đoán kém hơn cho các mô hình khác biệt hẳn (kiến trúc mới, huấn luyện khác). Nếu mô hình kiểm tra lọt vào bước chọn neo, kết quả bị rò rỉ ngược: đó là lý do chọn cross-fit chứ không chọn một lần.

**Tự kiểm tra.** Vì sao các con số 0.847 và 0.717 chỉ so sánh công bằng khi cả hai tính trên cùng bốn gấp mô hình giữ lại? Điều gì xảy ra với $\tau$ nếu chọn neo bằng cả 91 mô hình rồi dự đoán chính 91 mô hình đó?

## 11. Tiền đăng ký và nhãn "post-hoc"

**Ý tưởng.** Một phân tích gồm nhiều lựa chọn (chọn phương pháp, chọn ngưỡng, chọn nhóm so sánh) cho phép người phân tích, dù vô tình, dừng ở lựa chọn cho ra kết quả đẹp. Con số kết quả khi đó mang một loại bất định không có trong bất kỳ khoảng tin cậy nào. **Tiền đăng ký** (pre-registration) ghi trước khi chấm điểm: giả thuyết, phương pháp, quy tắc quyết định, và các dự đoán. Lợi ích thực dụng: khi dự đoán sai, bạn không thể âm thầm sửa nó.

**Bằng chứng trong git.** Mỗi nghiên cứu lớn của repo có một commit protocol đứng trước commit kết quả (`git log --format='%h %ad %s'`):

| Nghiên cứu | Commit protocol | Commit kết quả |
|---|---|---|
| stats-check (vòng 1) | `9e6d53f` "no results yet" | `4ef9c97` |
| stats-check (vòng 2) | `ade6f59` "committed before re-scoring" | `4101849` |
| Judge MT-Bench | `628613b` | `a53eed5`, `18e2436` |
| Clustered SE | `987f0d6` | `2aab09f`, `4b69299`, `5e3d57e` |
| Xếp hạng BT và cụm | `f54d9d2` "committed before the scored run" | `36d129c` |
| Hội đồng giám khảo | `01d6620` | `f37b6aa` |
| Contamination | `c52d082` | `451b562` |
| Min-K% | `f5c133d` | `3701906` |
| IRT neo | `783517f`, `76f031d` | `7cdb191` |
| Sửa lệch skew | `be3a82a` | `26c986c` |
| Đường hoà (bootstrap-t trên cặp khác 0) | `664c0e6` | `5fe8aa7`, `46c2623` |
| Hiệu chỉnh cụm nhỏ CR1 | `82407bb` | `ad53e36` |
| IRT: kiểm tra hội tụ 60 so với 240 vòng | `27b92d0` | `9659bcf` |

Lưu ý trung thực: lịch sử git của một repo một tác giả có thể bị viết lại, nên thứ tự commit là bằng chứng yếu hơn một đăng ký công khai bên ngoài (OSF, AsPredicted). Nó vẫn có giá trị như một kỷ luật cá nhân, và đáng kể ở chỗ **người đọc có thể kiểm**.

**Ví dụ cụ thể trong dự án.** Những chi tiết cho thấy sự khác biệt giữa "đăng ký thật" và "đăng ký trang trí":

1. **Dự đoán sai được báo cáo là sai.** BT $\tau$ dự đoán $\ge0.9$, đo 0.866. Min-K%: 3 trên 4 dự đoán sai. IRT: sau khi chấm lại, 5 trên 7 dự đoán sai (chỉ dự đoán 3a và 4 đúng). Vòng 2 stats-check có 2 trên 4 tiêu chí thất bại, và README ghi là thất bại.
2. **Sửa sau-hậu nghiệm được gắn nhãn.** Các điều chỉnh vòng 2b (ngưỡng hoà 0.5, cắt khoảng về dải điểm) được đánh dấu "NOT pre-registered". Việc cắt dải được công bố vì lần chấm điểm đã chạy hai lần.
3. **Chọn trên một seed, báo trên seed khác.** Phương pháp bootstrap-t mặc định được chọn trên dev seed 1; kết quả chấm điểm báo trên seed 0, chạy một lần.
4. **Phân tích hậu nghiệm gắn nhãn.** Cụm theo tập con của HELM được ghi "post-hoc sensitivity analysis" (README: "an upper bound"), làm 41/90 giảm còn 8/90, và không thay thế phân tích đã đăng ký.
5. **Phương pháp "tiêu đề" được đặt tên trước.** Phương pháp IRT anchor-correct, blend, 2PL được ghi trong protocol là phương pháp chính, "không phải chọn sau".
6. **Cảnh báo ngay cả khi quy tắc đạt.** Hội đồng giám khảo "superior" theo quy tắc (+2.9 pp [+0.4, +5.9]) nhưng báo cáo nêu rằng cận dưới sát 0, không có hiệu chỉnh bội, và hội đồng không hơn Opus.
7. **Phạm vi tuyên bố.** Protocol Min-K% ghi "not a contamination audit"; kết quả null ở mục 10.1 không bị diễn giải thành bằng chứng không có rò rỉ.
8. **Quy tắc thất bại thì không nhận, dù kết quả đẹp.** Đường hoà ở Phase N đưa ô tỷ lệ hoà 0.8, $n=115$ từ 0.071 xuống 0.055, nhưng quy tắc đòi cả 36 ô H0 $\le 0.06$ và còn một ô (hoà 0.5, $n=20$) ở 0.083, nên nó chỉ là tuỳ chọn (opt-in), không phải mặc định. Ngược lại CR1 ở Phase O đạt quy tắc trên cả ba seed mới và trở thành mặc định.

**Trích từ chính sách "bug fixed, limitation reported".** Với stats-check, quy tắc quyết định chia rõ: lỗi mã (bug) thì sửa và chạy lại, còn giới hạn của phương pháp thì báo cáo thay vì sửa tới khi đẹp. Vì thế lỗi "The" bằng "A" ở mục 2.1 được sửa (nó là bug), nhưng cổng bất đối xứng không "đạt" 5% ở ô hoà 0.8, $n=115$ (0.075) vẫn ghi là anti-conservative (nó là giới hạn). Phase N thử sửa giới hạn đó bằng một đường riêng cho dữ liệu nhiều hoà (xem cuối mục 4); nó sửa được ô đó nhưng thất bại một ô khác, nên giới hạn vẫn được ghi cho mặc định.

**Khi nào hỏng.** Tiền đăng ký không bảo đảm đúng: nó chỉ làm quá trình phân tích **kiểm toán được**. Dự đoán có thể quá lỏng để sai, protocol có thể bỏ sót lựa chọn quan trọng, và một nhãn "post-hoc" không làm kết quả đáng tin hơn; nó chỉ làm người đọc không bị đánh lừa về mức độ đáng tin.

**Tự kiểm tra.** Trong mục 4, phần phân rã ô 0.075 là một phân tích tiền đăng ký hay hậu nghiệm? Vì sao lời giải thích về cổng "chọn mẫu theo độ lệch quan sát" tôi đánh dấu **[INFERENCE]**?

## Đọc tiếp

1. **Miller 2024, "Adding error bars to evals", [arXiv 2411.00640](https://arxiv.org/abs/2411.00640).** Đọc phần 3 (SE cụm, công thức ở mục 7) và phần về so sánh cặp (mục 4): đây là nền thống kê của toàn bộ phần "tầng 2" trong repo.
2. **Hesterberg 2015, "What teachers should know about the bootstrap", *The American Statistician*.** Đọc phần về độ hẹp của khoảng percentile ($\sqrt{(n-1)/n}$ và $z$ thay vì $t$), nguồn của con số 0.929 ở $n=20$ trong mục 3.
3. **Zheng et al. 2023, "Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena", [arXiv 2306.05685](https://arxiv.org/abs/2306.05685).** Đọc định nghĩa đồng thuận S1 và S2, và các thí nghiệm về thiên vị vị trí và độ dài (mục 9).
4. **Chiang et al. 2024, "Chatbot Arena", [arXiv 2403.04132](https://arxiv.org/abs/2403.04132).** Đọc phần chuyển từ Elo sang Bradley–Terry và khoảng tin cậy cho điểm xếp hạng (mục 8).
5. **Polo et al. 2024, "tinyBenchmarks", [arXiv 2402.14992](https://arxiv.org/abs/2402.14992).** Đọc phần chọn item neo và mô hình IRT (mục 10.3).

## Bài tập mở rộng

1. **Hồi quy cho chuẩn hoá mạo từ (mục 2.1).** Mở `~/Desktop/tue/coding/evalkit/tests/test_evalkit_classical.py`, tìm `test_exact_match_article_only_answers_do_not_collide` (dòng 132), thêm các cặp `"An"`/`"A"` và `"a cat"`/`"cat"`. Chạy:
   `cd ~/Desktop/tue/coding/evalkit && uv run --offline pytest -q tests/test_evalkit_classical.py -k article`
2. **Elo thay đổi theo thứ tự, BT thì không (mục 8).** Trong `~/Desktop/tue/coding/evalkit/tests/test_evalkit_ranking.py`, đọc `test_mle_satisfies_score_equations_and_ignores_game_order` (dòng 41) và viết thêm một test chứng minh rằng `compute_elo_ratings` cho hai kết quả khác nhau trên cùng các trận xáo trộn (dùng đoạn code của mục 8 làm khung). Chạy:
   `cd ~/Desktop/tue/coding/evalkit && uv run --offline pytest -q tests/test_evalkit_ranking.py -k "ignores_game_order"`
3. **Ngưỡng của cổng bất đối xứng (mục 4).** Trong `~/Desktop/tue/coding/evalkit/src/evalkit/aggregate.py:599` ngưỡng là $k < 25g^2$. Đọc `~/Desktop/tue/coding/evalkit/tests/test_evalkit_skew_fix.py` (`test_asymmetry_gate_detects_skew_and_ignores_symmetric_and_binary`, dòng 44), rồi dùng khung mô phỏng của mục 4 để đo tỷ lệ bác bỏ sai ở ô tỷ lệ hoà 0.8, $n=115$ khi đổi hằng số 25 thành 10 hoặc 50, và nhận xét xem đánh đổi nằm ở đâu. Chạy test của cổng trước và sau khi sửa:
   `cd ~/Desktop/tue/coding/evalkit && uv run --offline pytest -q tests/test_evalkit_skew_fix.py -k "asymmetry_gate"`
