# Đánh giá tra cứu StudyMate

Ngày đánh giá: 03/12/2026  
Tài liệu: `DCCT. Xu ly ngon ngu tu nhien.pdf` (7 trang)  
Phạm vi: đánh giá ban đầu bộ trích xuất PDF và `search_chunks`. Phần Gemini đã được tích hợp trong `answering.py`, nhưng chưa gửi đoạn trích từ PDF lên API để đánh giá trực tiếp.

## Tiêu chí

- **Đạt:** đoạn trả về có căn cứ trực tiếp cho câu hỏi; câu lạc chủ đề trả danh sách rỗng.
- **Một phần:** có đoạn đúng nhưng kết quả còn lẫn đoạn không trả lời trực tiếp hoặc mốc trang/section trình bày chưa rõ.
- **Không đạt:** có kết quả nhưng không chứa căn cứ cần để trả lời.

## Kết quả

| Câu hỏi | Căn cứ mong đợi trong PDF | Kết quả quan sát | Đánh giá |
|---|---|---|---|
| Học phần xử lý ngôn ngữ tự nhiên có bao nhiêu tín chỉ? | Trang 1, dòng thông tin học phần có `3 TC` và `Số tín chỉ` | Truy vấn nguyên câu trả về mô tả học phần và mục tiêu chung, không có đoạn chứa `3 TC`. Truy vấn rút gọn `Số tín chỉ` tìm đúng đoạn trang 1. | Không đạt với câu hỏi tự nhiên dài |
| Mục tiêu của học phần xử lý ngôn ngữ tự nhiên là gì? | Trang 1, mục `3.1. Mục tiêu chung` | Có đoạn đúng về mục tiêu ở trang 1, nhưng kết quả đầu cũng chứa phần mô tả học phần. | Một phần |
| Phương pháp tóm tắt văn bản được dạy trong tuần nào? | Trang 4, lịch học nêu `Phương pháp Tóm tắt văn bản` ở tuần 9; trang 6 là bài thực hành ứng dụng cho tóm tắt ở tuần 10 | Kết quả đầu trang 6 chỉ đúng nếu ý hỏi tuần thực hành; kết quả trang 4 ghi phương pháp ở tuần 9 nhưng bị xếp sau. Câu hỏi chưa phân biệt lý thuyết với thực hành. | Một phần |
| Xử lý chuỗi trong Shell như thế nào? | Không có nội dung Shell trong PDF đề cương này | Không trả kết quả. | Đạt: không bịa nguồn |
| Thời tiết ngày mai tại Hà Nội ra sao? | Không có căn cứ trong PDF | Không trả kết quả. | Đạt: từ chối câu hỏi ngoài tài liệu |

## Tổng kết

- Đạt: 2/5.
- Một phần: 2/5.
- Không đạt: 1/5.

Ngưỡng ở phần 4 giúp chặn câu hỏi ngoài tài liệu, nhưng chưa đủ để đảm bảo một câu hỏi có nhiều từ khớp sẽ đưa đúng đoạn chứa câu trả lời lên đầu. Trường hợp số tín chỉ cho thấy cần ưu tiên cụm từ mang ý định trả lời như `bao nhiêu tín chỉ`; lịch học cho thấy cần phân biệt nội dung lý thuyết và bài thực hành.

PDF bài tập Shell được nhắc trong ví dụ trước không có trong thư mục dữ liệu hiện tại, nên không thể dùng nó để xác nhận kết quả cho câu hỏi Shell. Câu kiểm tra Shell ở đây chỉ xác nhận app không trả nguồn bịa từ tài liệu đề cương.

## Trạng thái đánh giá Gemini

Mã đã giới hạn mỗi lượt ở tối đa 3 đoạn, 1.200 ký tự mỗi đoạn và 220 token đầu ra. Sau khi người dùng đồng ý gửi đoạn trích, đã chạy một lượt Gemini thật và một lượt kiểm tra câu ngoài tài liệu:

| Câu hỏi | Kết quả Gemini/luồng hỏi đáp | Nguồn | Đánh giá |
|---|---|---|---|
| Mục tiêu chung của học phần xử lý ngôn ngữ tự nhiên là gì? | Gemini diễn đạt đúng mục tiêu trong PDF: kiến thức kỹ thuật NLP để giải quyết phân loại, tóm tắt, trợ lý ảo; câu trả lời ngắn gọn. | Trang 1, mục `3.1. Mục tiêu chung` | Đạt |
| Học phần xử lý ngôn ngữ tự nhiên có bao nhiêu tín chỉ? | Chỉ gửi một đoạn truy xuất không chứa `3 TC`; Gemini từ chối trả số và không gắn nguồn. | Không có | Đạt về chống bịa; truy xuất nguồn vẫn không đạt |
| Thời tiết ngày mai tại Hà Nội ra sao? | Không có đoạn vượt ngưỡng; trả lời chưa tìm thấy căn cứ và không gọi Gemini. | Không có | Đạt: không gửi nội dung PDF và không bịa |

Trường hợp `bao nhiêu tín chỉ` cho thấy hai kết quả riêng: Gemini đã biết từ chối khi nguồn không có đáp án, nhưng bộ truy xuất chưa tìm đúng đoạn chứa `3 TC`. Cần cải thiện xếp hạng để trả lời được câu này, thay vì chỉ dựa vào khả năng từ chối của mô hình.
