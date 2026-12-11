# StudyMate

StudyMate là trợ lý học tập chạy local với giao diện Vue và backend API Python. Người học có thể tải PDF, đặt câu hỏi, nhận câu trả lời dựa trên các đoạn tìm được và đối chiếu nguồn theo trang.

## Tính năng hiện tại

- Tải lên một hoặc nhiều tệp PDF.
- Kiểm tra từng tệp riêng; báo lỗi theo tệp và vẫn nhận các tệp hợp lệ khác.
- Trích xuất văn bản theo từng trang và chia trang dài thành các đoạn chồng lấn.
- Nhận diện một số tiêu đề tiếng Việt/tiếng Anh và giữ phạm vi trang cho từng mục.
- Cho tìm trong toàn bộ PDF hoặc giới hạn tìm kiếm trong một mục đã nhận diện.
- Tìm kiếm trong tài liệu đã chọn bằng bộ xếp hạng TF-IDF nhẹ.
- Tạo câu trả lời tiếng Việt bằng Gemini 3.5 Flash-Lite từ tối đa 3 đoạn đã truy xuất; câu ngoài tài liệu không gọi Gemini.
- Hiển thị câu hỏi, câu trả lời và các nguồn/trang mà Gemini chọn; backend chỉ chấp nhận mã nguồn thuộc những đoạn đã gửi.
- Tạo 6 flashcard hoặc 5 câu quiz cho chủ đề được chọn; mỗi nội dung có trang nguồn.
- Chỉ hiện đáp án và giải thích quiz sau khi nộp; lưu kết quả quiz, lịch sử điểm và câu sai trong SQLite để làm lại.
- Tóm tắt toàn PDF hoặc một mục, chọn bản ngắn/tối đa 8 ý chi tiết, kèm trang nguồn.
- Hiển thị tên tệp nguồn và số trang cho mỗi kết quả.
- Xóa tài liệu, PDF gốc và toàn bộ tiến độ liên quan khỏi dữ liệu local.

Backend lưu metadata, sections, chunks, lịch sử hỏi đáp và quiz trong SQLite; PDF gốc nằm riêng trên đĩa. Dữ liệu còn sau khi khởi động lại backend. Tóm tắt vẫn dùng TextRank; Gemini được dùng cho hỏi đáp, flashcard và quiz. PDF scan chưa hỗ trợ OCR; tài khoản và đồng bộ đa thiết bị chưa được triển khai. Nhận diện tiêu đề là heuristic; nếu không tìm thấy tiêu đề rõ, PDF được xếp vào mục `Toàn bộ tài liệu`.

Hỏi đáp gửi tối đa 3 đoạn trích, mỗi đoạn tối đa 1.200 ký tự. Sinh flashcard/quiz chỉ gửi nội dung của chủ đề đã chọn, tối đa 6 đoạn, mỗi đoạn tối đa 900 ký tự; không gửi toàn bộ PDF. API key được đọc từ `.env`, tệp này nằm trong `.gitignore`. Bản dùng thử chọn `gemini-3.5-flash-lite`, không bật Google Search grounding; đầu ra tạo nội dung được giới hạn theo từng bộ. Free tier có giới hạn theo model/tài khoản và nội dung gửi qua free tier có thể được Google dùng để cải thiện sản phẩm theo [bảng giá Gemini API](https://ai.google.dev/gemini-api/docs/pricing).

## Chạy trên Windows

Sử dụng hai cửa sổ terminal PowerShell.

### Terminal 1: API Python

```powershell
cd D:\Xu_Ly_Ngon_Ngu_TN\StudyMate_Project\app
python -m pip install -r requirements.txt
python app.py
```

Ở lần cài đặt đầu tiên, sao chép `.env.example` thành `.env` và điền `GEMINI_API_KEY`. Không đưa khóa này vào frontend hoặc commit lên Git.

API chạy tại `http://127.0.0.1:8000`; tài liệu API tương tác tại `http://127.0.0.1:8000/docs`.

### Terminal 2: Giao diện Vue

```powershell
cd D:\Xu_Ly_Ngon_Ngu_TN\StudyMate_Project\app\frontend
npm install
npm run dev
```

Mở `http://127.0.0.1:5173`. Vite chuyển các yêu cầu `/api` tới backend Python trên cổng 8000. Vite 8 cần Node.js 20.19+ hoặc 22.12+; phiên bản Node.js 22.17 đang có trong workspace đáp ứng yêu cầu này.

## Cấu trúc dự án

```text
app/
  app.py                         # khởi động API Python
  requirements.txt               # các gói Python
  backend/
    main.py                      # route API, kiểm tra tải lên, nghiệp vụ
    studymate/
      database.py                # SQLite, transaction và lưu PDF local
      pdf_ingest.py              # trích văn bản PDF, trích dẫn trang, chia đoạn
      retrieval.py               # tách token tiếng Việt và tìm kiếm TF-IDF
      answering.py               # gửi đoạn trích ngắn tới Gemini và kiểm tra mã nguồn
      study_content.py           # sinh flashcard/quiz và kiểm tra nguồn
      gemini_client.py           # gọi Gemini REST theo JSON schema
  data/                          # tạo tự động; không commit
    studymate.sqlite3
    pdfs/                        # PDF gốc, tên UUID
  tests/test_persistence.py      # kiểm thử tích hợp backend
  frontend/
    index.html
    vite.config.js               # proxy API chạy local
    src/
      App.vue                    # trạng thái ứng dụng và bố cục màn hình
      components/                 # giao diện tải lên, danh sách tài liệu, tìm kiếm và nguồn
        StudyPanel.vue           # flashcard, quiz và danh sách câu sai cần ôn
      services/api.js            # gọi API Python
      style.css
```

## Các endpoint của backend

- `GET /api/health` báo cáo trạng thái hoạt động của API.
- `GET /api/documents` liệt kê các PDF đang được tải lên.
- `POST /api/documents` nhận tối đa 10 PDF dạng multipart và trả thành công/lỗi riêng cho từng tệp.
- `DELETE /api/documents/{document_id}` xóa một tài liệu.
- `POST /api/documents/{document_id}/search` xếp hạng đoạn theo truy vấn; có thể truyền `section_id` để giới hạn trong một mục.
- `POST /api/documents/{document_id}/answer` tìm nguồn trước, rồi tạo câu trả lời có căn cứ bằng Gemini; nếu không có nguồn đủ liên quan thì không gọi Gemini.
- `POST /api/documents/{document_id}/study/flashcards` tạo flashcard theo chủ đề/toàn file.
- `POST /api/documents/{document_id}/study/quizzes` tạo quiz; đáp án chưa được gửi xuống trình duyệt.
- `POST /api/documents/{document_id}/study/quizzes/{quiz_id}/submit` chấm quiz và trả lời giải, giải thích, trang nguồn sau khi nộp.
- `GET /api/documents/{document_id}/qa-history` đọc lịch sử hỏi đáp.
- `GET /api/documents/{document_id}/study/history` đọc lịch sử nộp quiz và chi tiết đáp án.
- `GET /api/documents/{document_id}/study/wrong-answers` lấy câu sai chưa ôn đúng (không trả đáp án trong danh sách).
- `POST /api/documents/{document_id}/study/attempts/{attempt_id}/review/{question_id}` chấm câu ôn lại; body gồm `selected_option_id`.
- `POST /api/documents/{document_id}/summary` tạo tóm tắt trích xuất toàn tài liệu hoặc một mục.

## Khái niệm backend cần giải thích

- `UploadFile` nhận PDF từ trình duyệt; backend kiểm tra phần mở rộng, chữ ký và kích thước trước khi phân tích.
- `extract_pdf` đọc tệp tải lên trong bộ nhớ và gắn số trang PDF cho từng đoạn văn, giúp kết quả tìm kiếm trích dẫn nguồn.
- `search_chunks` tách token văn bản tiếng Việt và dùng TF-IDF cùng độ tương đồng cosine để xếp hạng đoạn văn theo truy vấn.
- `summarize_chunks` dùng TextRank để chọn câu quan trọng; mỗi câu giữ số trang và mục làm nguồn đối chiếu.
- `database.py` là lớp truy cập SQLite; các route không viết SQL. Foreign keys và giao dịch SQLite bảo đảm xóa liên đới và chống nộp quiz trùng.


## Lưu trữ và sao lưu

- Mặc định, backend tự tạo `app/data/studymate.sqlite3` và `app/data/pdfs/` ngay khi khởi động. Có thể đặt biến môi trường `STUDYMATE_DATA_DIR` trước khi chạy backend để chuyển cả thư mục dữ liệu sang nơi khác.
- Tên PDF trên đĩa là UUID; SQLite chỉ giữ đường dẫn tương đối `pdfs/<uuid>.pdf`, tên gốc, kích thước byte, số trang và thời điểm tải lên (UTC). Không lưu PDF dạng BLOB.
- 8 bảng: `documents`, `sections`, `chunks`, `qa_history`, `quiz_sets`, `quiz_questions`, `quiz_attempts`, `quiz_answers`. Mỗi lần truy cập database bật khóa ngoại. Một bộ quiz được nộp một lần như phiên bản cũ; tạo quiz mới để làm thêm lần khác. Ôn đúng câu sai chỉ cập nhật `reviewed_at`, không làm thay đổi điểm đã nộp.
- Mỗi PDF hợp lệ được ghi riêng trong transaction. Nội dung được kiểm tra/trích xuất trước khi lưu lâu dài. File tạm `.uploading` hoặc `.deleting` được dọn hoặc phục hồi lúc khởi động nếu tiến trình bị gián đoạn. Không đặt file cá nhân trực tiếp trong thư mục `pdfs/` do thư mục này chỉ dành cho ứng dụng quản lý.
- Bản này không nhập dữ liệu `localStorage` cũ vì phiên bản trước không có ID tài liệu/quiz bền vững để ghép chính xác; cần tải lại PDF và tạo quiz mới. Flashcard và tóm tắt đang hiển thị không được lưu (ngoài phạm vi issue). Quiz đã tạo nhưng chưa nộp tồn tại trên DB, tuy nhiên giao diện chưa hỗ trợ mở lại quiz đang làm dở.
- Để sao lưu: dừng backend (Ctrl+C), sao chép **toàn bộ** thư mục `app/data/` hoặc thư mục tùy chỉnh tới vị trí an toàn. Không chỉ sao chép riêng database vì sẽ thiếu PDF gốc. Để phục hồi, dừng backend, lưu một bản dữ liệu hiện có, thay toàn bộ thư mục dữ liệu bằng bản sao lưu tương ứng, rồi khởi động lại. Không ghép hai database bằng cách sao chép file PDF rời.
- Không commit `.env`, API key, database, thư mục dữ liệu hoặc PDF cá nhân. Nếu đặt `STUDYMATE_DATA_DIR` trong repo ở đường dẫn khác, bổ sung đường dẫn đó vào `.gitignore`. Nếu từng commit bí mật trước đây, `.gitignore` không loại bỏ bí mật khỏi lịch sử Git; cần thu hồi/đổi key và xử lý lịch sử riêng.
- Ứng dụng thiết kế cho một người dùng local, không có xác thực đa người dùng. Không công khai API trên Internet.

## Kiểm thử lưu trữ

Tại thư mục `app/`:

```powershell
python -m pip install -r requirements.txt
python -m pip install httpx
python -m unittest discover -s tests -v
```

Bộ test sử dụng thư mục tạm, PDF được tạo trong test, dữ liệu Gemini mô phỏng (không cần API key). Kiểm tra upload hỗn hợp, rollback, khôi phục lúc startup, lịch sử qua nhiều vòng đời ứng dụng, phân biệt tài liệu trùng tên, chấm/ôn quiz, chống nộp đồng thời và xóa liên đới. Không sử dụng dữ liệu cá nhân.

Kiểm tra giao diện thủ công: tải PDF, tạo quiz, nộp sai ít nhất một câu, đóng/mở lại backend và tải lại trang, chọn tab Lịch sử/Câu sai, ôn lại đúng, rồi tải lại trang để xác nhận số câu cần ôn giảm nhưng điểm lịch sử không thay đổi. Xóa tài liệu và xác nhận toàn bộ tiến độ gắn với tài liệu bị xóa.
