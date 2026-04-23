# Báo Cáo Lab 16 - Phương Án CPU Local Với LightGBM

## 1. Mục tiêu thực hiện

Bài lab yêu cầu triển khai một môi trường AI/ML có khả năng:

- chuẩn bị dữ liệu
- huấn luyện mô hình
- đo benchmark
- cung cấp API để inference
- thu thập kết quả phục vụ nộp bài

Theo yêu cầu gốc trong `README_aws.md`, phương án ưu tiên là triển khai trên AWS. Tuy nhiên trong quá trình thực hiện, tài khoản AWS không thể sử dụng hợp lệ, nên em chuyển sang phương án thay thế là chạy **CPU local** với **LightGBM** trên bộ dữ liệu Kaggle.

## 2. Phương án thực hiện

Thay vì triển khai hạ tầng cloud, em sử dụng máy local để:

- tải dataset `mlg-ulb/creditcardfraud` từ Kaggle
- chạy script `terraform/benchmark.py` để train và đánh giá mô hình
- sinh file `benchmark_result.json`
- chạy API local từ `terraform/app.py`
- kiểm tra các endpoint `/health`, `/metrics`, `/predict`

Phương án này vẫn đáp ứng được phần cốt lõi của bài toán:

- benchmark mô hình trên CPU
- sinh kết quả định lượng
- phục vụ inference thông qua API

## 3. Công nghệ sử dụng

- Python
- LightGBM
- scikit-learn
- pandas
- numpy
- FastAPI
- Uvicorn
- Kaggle API Token

## 4. Dataset sử dụng

- Tên dataset: `Credit Card Fraud Detection`
- Nguồn: Kaggle
- Slug: `mlg-ulb/creditcardfraud`
- Số dòng dữ liệu: `284,807`
- Số đặc trưng đầu vào: `30`
- Nhãn dự đoán: `Class`

## 5. Quy trình thực hiện

### Bước 1: Chuẩn bị môi trường Python local

Tạo virtual environment và cài các thư viện:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install lightgbm scikit-learn pandas numpy fastapi "uvicorn[standard]" kagglehub
```

### Bước 2: Tải dữ liệu từ Kaggle

Sử dụng `KAGGLE_API_TOKEN` để tải dataset về thư mục `data/`.

### Bước 3: Chạy benchmark mô hình

Thực hiện huấn luyện bằng script:

```powershell
python .\terraform\benchmark.py --input-csv .\data\creditcard.csv --output-dir .\artifacts
```

### Bước 4: Chạy API local

Sử dụng `FastAPI` và `Uvicorn` để mở API local:

```powershell
$env:MODEL_ARTIFACT_DIR = (Resolve-Path .\artifacts).Path
cd .\terraform
python -m uvicorn app:app --host 127.0.0.1 --port 8000
```

### Bước 5: Kiểm tra API

Đã kiểm tra thành công các endpoint:

- `GET /health`
- `GET /metrics`
- `POST /predict`

## 6. Kết quả benchmark

Kết quả đọc từ `artifacts/benchmark_result.json`:

| Metric | Value |
|---|---:|
| Rows | 284,807 |
| Feature count | 30 |
| Data load time | 4.64 s |
| Training time | 8.09 s |
| Best iteration | 5 |
| AUC-ROC | 0.8783 |
| Accuracy | 0.9951 |
| F1-score | 0.3775 |
| Precision | 0.2421 |
| Recall | 0.8571 |
| Inference latency (1 row) | 8.28 ms |
| Throughput (batch 1000) | 121,456.95 rows/s |

## 7. Kết quả kiểm tra API

### `/health`

API phản hồi thành công với trạng thái:

- `status = ok`
- `model_loaded = True`
- `feature_count = 30`

![Kết quả endpoint health](./health.png)

### `/metrics`

API trả về đầy đủ các thông số benchmark:

- thông tin dataset
- kích thước các tập train/validation/test
- thời gian load data và training
- các chỉ số đánh giá mô hình
- độ trễ và thông lượng inference

![Kết quả endpoint metrics](./metrics.png)

### `/predict`

API nhận dữ liệu đầu vào từ `sample_request.json` và trả về kết quả dự đoán gồm:

- `label`
- `probability`

Điều này xác nhận mô hình đã được load thành công và có thể inference thực tế.

![Kết quả endpoint predict](./predict.png)

## 8. File kết quả và minh chứng

Các file đầu ra:

- `artifacts/benchmark_result.json`
- `artifacts/model.txt`
- `artifacts/model_meta.json`
- `artifacts/sample_request.json`

Các ảnh chụp màn hình đã chuẩn bị:

- ảnh kết quả `/health`
- ảnh kết quả `/metrics`
- ảnh kết quả `/predict`

## 9. Phụ lục hình ảnh minh chứng

### Hình 1 - Kiểm tra sức khỏe dịch vụ

Ảnh chụp này thể hiện API local phản hồi thành công ở endpoint `/health`, xác nhận service đang chạy ổn định và mô hình đã được load.

![Hình 1 - Health](./health.png)

### Hình 2 - Kết quả benchmark

Ảnh chụp này thể hiện endpoint `/metrics` trả về đầy đủ thông tin dataset, thời gian train, chỉ số đánh giá mô hình và tốc độ inference.

![Hình 2 - Metrics](./metrics.png)

### Hình 3 - Kết quả dự đoán

Ảnh chụp này thể hiện endpoint `/predict` đã nhận request hợp lệ và trả về xác suất dự đoán cùng nhãn đầu ra.

![Hình 3 - Predict](./predict.png)

## 10. Đánh giá

### Ưu điểm

- không phụ thuộc GPU
- có thể chạy hoàn toàn trên CPU local
- thời gian huấn luyện nhanh
- API inference hoạt động ổn định
- dễ kiểm thử và trình bày kết quả

### Hạn chế

- không triển khai được trên AWS do tài khoản bị chặn
- không có phần billing screenshot trên cloud
- không có phần hạ tầng thật như EC2, ALB, NAT Gateway trong lúc chạy local

## 11. Kết luận

Em đã hoàn thành phương án **CPU local với LightGBM** cho bài lab. Hệ thống đã:

- tải thành công dữ liệu từ Kaggle
- train thành công mô hình phân loại gian lận giao dịch
- sinh đầy đủ file benchmark
- mở API local và kiểm tra thành công các endpoint `/health`, `/metrics`, `/predict`

Mặc dù không thể triển khai trên AWS do vấn đề tài khoản, phần thực hiện local vẫn chứng minh được đầy đủ quy trình xử lý dữ liệu, huấn luyện mô hình, đánh giá hiệu năng và inference qua API.
