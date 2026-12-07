STUDYMATE - BỘ DỮ LIỆU THỬ NGHIỆM

MỤC ĐÍCH
Bộ dữ liệu này là tập ngữ liệu thử nghiệm cho đề tài StudyMate: trợ lý học tập trả lời câu hỏi và ôn tập dựa trên tài liệu môn học.

NGUỒN ĐÃ XỬ LÝ
- week04: Biểu diễn văn bản (PDF)
- week06: Phân loại văn bản I (PDF)
- week10: Xử lý ngôn ngữ hội thoại I (PDF)

CẤU TRÚC
- document_manifest.csv: thông tin tài liệu, chủ đề, số trang, số ký tự và đường dẫn bản văn bản.
- extracted_text/: văn bản trích xuất theo từng trang; mỗi trang có nhãn TRANG để truy về nguồn.

PHƯƠNG PHÁP
Văn bản được trích bằng pdfplumber, giữ ranh giới trang để sau này có thể hiển thị trích dẫn. Bước thử nghiệm này chỉ kiểm tra khả năng trích văn bản; chưa chia đoạn, tạo embedding, sinh câu hỏi hoặc đánh giá chatbot.

GIỚI HẠN VÀ BƯỚC TIẾP THEO
Cần đối chiếu bản trích xuất với PDF gốc, nhất là bảng, biểu đồ và công thức. Mở rộng tập dữ liệu bằng slide hoặc tài liệu của các tuần còn lại sau khi xác nhận tài liệu thuộc phạm vi dự án. Không đưa dữ liệu bài kiểm tra, đáp án hoặc các thành phần của mô hình vào tập ngữ liệu học tập.
