# Website so sánh giá vé Vietnam Airlines và Vietjet Air – SGN → HAN

Chạy với **Python + Streamlit trong VS Code** trên macOS, Windows hoặc Linux.

## Cách dùng trên máy Mac đã có đồ án

**Nên làm cách này để không mất file có 25 bản ghi trên máy:**

1. Tải riêng `app.py`, `fare_logic.py`, `requirements_web.txt` và copy vào thư mục `~/Desktop/do_an_so_sanh_ve_VNA_Vietjet` đang dùng. Không cần thay `compare_airfares.py` hoặc `collect_real_fares.py`. **Không ghi đè thư mục `real_data` có sẵn.**
2. Mở **VS Code → Terminal → New Terminal**, nhập:

   ```bash
   cd ~/Desktop/do_an_so_sanh_ve_VNA_Vietjet
   python3 -m pip install -r requirements_web.txt
   python3 -m streamlit run app.py
   ```
3. Mở `http://localhost:8501` (khi Terminal vẫn đang chạy).
4. Chọn tab **Dữ liệu thật**. Website sẽ đọc `real_data/official_published_prices.csv` trong thư mục đồ án của bạn, gồm 25 bản ghi nếu đó là file hiện có của bạn.
5. Để dừng website, nhấn `Control + C` trong Terminal.

## Nếu chạy ZIP độc lập

Giải nén và mở cả thư mục `web_gia_ve_thuc_te_VNA_Vietjet` trong VS Code. Chạy:

```bash
python3 -m pip install -r requirements_web.txt
python3 -m streamlit run app.py
```

Bộ ZIP có **23 dòng giá công bố** (snapshot tổng hợp ngày **04/11/2026**, có URL nguồn) để giao diện mở được ngay. Đây là dữ liệu lịch sử, **không phải giá vé thời gian thực**, không phải dữ liệu tổng tiền thanh toán. ZIP cũng có dữ liệu DEMO riêng và hai script cũ.

## Chức năng chính

- **Dữ liệu thật (giá công bố)**: xem dữ liệu từ CSV, số lượng từng hãng, loại vé, biểu đồ phân bố theo ngày bay, bảng lọc, tải CSV hoặc Excel. File 25 dòng có hai giá trùng thì tab này phân biệt 25 dòng lịch sử và 23 tổ hợp giá duy nhất.
- **Giá thanh toán thật**: biểu mẫu ghi giá tại checkout đã tự kiểm tra; giữ URL nguồn, ngày ghi nhận và điều kiện hành lý; lưu vào `real_data/verified_checkout_prices.csv`.
- **DEMO**: nhấn nút để chạy pipeline mô phỏng, tạo 1.344 bản ghi với thiết lập 28 ngày bay. Dữ liệu DEMO không trộn với giá thật.
- **Thu thập thêm**: thử đọc giá công bố bằng `collect_real_fares.py public`. Crawler website động có thể trả 0 giá Vietjet, không cam kết tự động thu thập thành công.
- **Hướng dẫn**: lệnh chạy và giải thích ba loại giá.

## Cấu trúc dự án

```text
web_gia_ve_thuc_te_VNA_Vietjet/
├── app.py                        # Trang web
├── fare_logic.py                 # Xử lý, kiểm tra dữ liệu
├── requirements_web.txt          # Thư viện
├── compare_airfares.py           # DEMO + biểu đồ
├── collect_real_fares.py         # Thu thập giá công bố/ghi thủ công
├── real_data/
│   └── official_published_prices.csv # 23 giá công bố theo nguồn ngày 04/11/2026
└── data/
    └── clean/demo_clean.csv      # DEMO tách biệt
```

## Giới hạn dữ liệu và so sánh

1. `ADVERTISED_FROM`: giá công bố "từ", có thể thiếu thuế/phí/hành lý, chưa phải giá thanh toán.
2. `FINAL_CHECKOUT`: giá thanh toán người dùng tự kiểm tra từ website và nhập lại; vẫn cần so sánh điều kiện vé/hành lý/cùng thời điểm.
3. `DEMO`: số liệu do chương trình mô phỏng, chỉ minh họa cách hoạt động của hệ thống.
4. **Không lấy trung bình của Business và Eco để tuyên bố hãng nào rẻ hơn.** Thậm chí cùng ngày bay nhưng khác gói vé/thuế/phí/hành lý vẫn chưa tương đương.
5. Website ở `localhost:8501` chạy **trên máy người dùng**, chưa phải website triển khai công khai trên Internet.

Nguồn trang giá công bố:
- https://www.vietnamairlines.com/en-vn/flights-from-ho-chi-minh-city-to-hanoi
- https://www.vietjetair.com/vi/ve-may-bay/ve-may-bay-tp-ho-chi-minh-di-ha-noi
