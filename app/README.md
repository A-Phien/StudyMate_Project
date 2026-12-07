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
- Chỉ hiện đáp án và giải thích quiz sau khi nộp; lưu câu trả lời sai trong trình duyệt để làm lại.
- Tóm tắt toàn PDF hoặc một mục, chọn bản ngắn/tối đa 8 ý chi tiết, kèm trang nguồn.
- Hiển thị tên tệp nguồn và số trang cho mỗi kết quả.
- Xóa tài liệu khỏi phiên backend hiện tại.

Backend lưu tài liệu và quiz đang làm trong bộ nhớ. Khởi động lại backend sẽ xóa các dữ liệu này; câu sai đã lưu trong localStorage của trình duyệt vẫn còn. Tóm tắt vẫn dùng TextRank; Gemini được dùng cho hỏi đáp, flashcard và quiz. PDF scan chưa hỗ trợ OCR; tài khoản và lưu trữ dữ liệu phía server lâu dài chưa được triển khai. Nhận diện tiêu đề là heuristic; nếu không tìm thấy tiêu đề rõ, PDF được xếp vào mục `Toàn bộ tài liệu`.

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
    main.py                      # route API, kiểm tra tải lên, tài liệu trong bộ nhớ
    studymate/
      pdf_ingest.py              # trích văn bản PDF, trích dẫn trang, chia đoạn
      retrieval.py               # tách token tiếng Việt và tìm kiếm TF-IDF
      answering.py               # gửi đoạn trích ngắn tới Gemini và kiểm tra mã nguồn
      study_content.py           # sinh flashcard/quiz và kiểm tra nguồn
      gemini_client.py           # gọi Gemini REST theo JSON schema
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
- `POST /api/documents/{document_id}/summary` tạo tóm tắt trích xuất toàn tài liệu hoặc một mục.

## Khái niệm backend cần giải thích

- `UploadFile` nhận PDF từ trình duyệt; backend kiểm tra phần mở rộng, chữ ký và kích thước trước khi phân tích.
- `extract_pdf` đọc tệp tải lên trong bộ nhớ và gắn số trang PDF cho từng đoạn văn, giúp kết quả tìm kiếm trích dẫn nguồn.
- `search_chunks` tách token văn bản tiếng Việt và dùng TF-IDF cùng độ tương đồng cosine để xếp hạng đoạn văn theo truy vấn.
- `summarize_chunks` dùng TextRank để chọn câu quan trọng; mỗi câu giữ số trang và mục làm nguồn đối chiếu.
- `DOCUMENTS` là từ điển lưu trong bộ nhớ của MVP này; có thể thay bằng SQLite sau này nếu cần lưu tài liệu và tiến độ học tập lâu dài.
