# BÁO CÁO THỰC HIỆN CHỨC NĂNG ĐỀ XUẤT CHƯƠNG TRÌNH ĐÀO TẠO

## 1. Mục tiêu thực hiện

Chức năng Đề xuất chương trình đào tạo được xây dựng nhằm hỗ trợ các cơ sở giáo dục và đơn vị đào tạo xác định những lĩnh vực, chuyên ngành và chương trình đào tạo mới cần được phát triển để đáp ứng sự thay đổi của thị trường lao động.

Trong bối cảnh công nghệ và nhu cầu nhân lực liên tục thay đổi, các chương trình đào tạo hiện có cần được cập nhật để phù hợp với xu hướng phát triển toàn cầu và yêu cầu tuyển dụng của doanh nghiệp. Vì vậy, hệ thống hướng đến việc khai thác dữ liệu thị trường lao động, xu hướng kỹ năng và thông tin chương trình đào tạo hiện có để đưa ra các đề xuất có cơ sở.

Mục tiêu cụ thể:

- Phân tích xu hướng phát triển ngành nghề và kỹ năng trên thị trường lao động toàn cầu.
- Xác định nhu cầu tuyển dụng và các nhóm kỹ năng được doanh nghiệp Việt Nam quan tâm.
- Đánh giá mức độ đáp ứng của các chương trình đào tạo hiện có.
- Đề xuất các chương trình đào tạo mới phù hợp với nhu cầu nhân lực trong tương lai.
- Xây dựng nội dung chương trình đào tạo gồm mục tiêu, đối tượng, học phần, thời lượng và chuẩn đầu ra.
- Hỗ trợ nhà quản lý xem xét, đánh giá và thẩm định các chương trình được đề xuất.

## 2. Phạm vi và dữ liệu sử dụng

Chức năng tập trung vào việc đề xuất chương trình đào tạo mới ở cấp độ ngành nghề, lĩnh vực chuyên môn hoặc chương trình đào tạo chuyên sâu, không tập trung vào việc gợi ý khóa học riêng lẻ cho từng học viên.

Các nhóm dữ liệu được sử dụng gồm:

**2.1. Dữ liệu xu hướng kỹ năng toàn cầu**

Khai thác dữ liệu từ báo cáo Future of Jobs của World Economic Forum (WEF), nhằm xác định các ngành nghề, công nghệ và kỹ năng được dự báo có tiềm năng phát triển trong tương lai.

Dữ liệu này giúp hệ thống nhận diện những lĩnh vực đào tạo cần được quan tâm và cập nhật.

**2.2. Dữ liệu tuyển dụng tại Việt Nam**

Sử dụng bộ dữ liệu tuyển dụng VietJobs để phân tích:

- Các vị trí công việc có nhu cầu tuyển dụng.
- Những kỹ năng thường xuất hiện trong yêu cầu tuyển dụng.
- Mức độ phổ biến của từng nhóm kỹ năng.
- Xu hướng nhu cầu nhân lực theo lĩnh vực nghề nghiệp.

Đây là cơ sở để xác định những năng lực mà doanh nghiệp trong nước đang cần.

**2.3. Dữ liệu chương trình đào tạo**

Thu thập thông tin về chương trình đào tạo, ngành học, học phần, mô tả môn học và chuẩn đầu ra từ các cơ sở giáo dục hoặc đơn vị đào tạo.

Dữ liệu này được sử dụng để đánh giá mức độ bao phủ các kỹ năng trong những chương trình hiện có, từ đó xác định các nội dung đào tạo cần được bổ sung hoặc phát triển.

**2.4. Dữ liệu tham khảo khóa học trực tuyến**

Có thể khai thác dữ liệu từ Coursera để tham khảo các khóa học, nội dung đào tạo và kỹ năng chuyên môn đang được cung cấp trên các nền tảng học tập trực tuyến.

Nguồn dữ liệu này hỗ trợ xây dựng cấu trúc học phần và tham khảo nội dung đào tạo chuyên sâu.

## 3. Quy trình phân tích và đề xuất chương trình đào tạo

Chức năng được xây dựng theo quy trình gồm các bước sau:

**Bước 1: Thu thập và chuẩn hóa dữ liệu**

Hệ thống tiếp nhận dữ liệu từ các nguồn về xu hướng kỹ năng, nhu cầu tuyển dụng và chương trình đào tạo hiện có.

Thực hiện tiền xử lý dữ liệu:

- Loại bỏ bản ghi trùng lặp.
- Xử lý dữ liệu thiếu và dữ liệu không hợp lệ.
- Chuẩn hóa tên ngành nghề và kỹ năng.
- Phân loại kỹ năng theo nhóm chuyên môn.
- Đồng nhất cách biểu diễn các kỹ năng có tên gọi tương đương.

Kết quả là tập dữ liệu thống nhất phục vụ cho quá trình phân tích.

**Bước 2: Phân tích xu hướng ngành nghề và kỹ năng**

Hệ thống phân tích dữ liệu xu hướng toàn cầu để xác định những lĩnh vực có tiềm năng phát triển, đồng thời khai thác dữ liệu tuyển dụng trong nước để nhận diện nhu cầu thực tế của doanh nghiệp.

Các kỹ năng được thống kê và xếp hạng theo mức độ xuất hiện, xu hướng phát triển và mức độ quan tâm của thị trường.

**Bước 3: Đánh giá nhu cầu xây dựng chương trình đào tạo**

Hệ thống đối chiếu các nhóm kỹ năng có nhu cầu cao với nội dung của các chương trình đào tạo đã khảo sát.

Thông qua quá trình đối chiếu, hệ thống xác định:

- Những kỹ năng đã được đào tạo và có mức độ bao phủ phù hợp.
- Những kỹ năng mới chỉ xuất hiện ở mức độ hạn chế.
- Những kỹ năng có nhu cầu cao nhưng chưa tìm thấy trong phạm vi dữ liệu chương trình đào tạo được khảo sát.

Kết quả giúp nhận diện các lĩnh vực có tiềm năng xây dựng chương trình đào tạo mới.

**Bước 4: Xây dựng đề xuất chương trình đào tạo**

Dựa trên kết quả phân tích, hệ thống hình thành các đề xuất chương trình đào tạo theo từng lĩnh vực chuyên môn.

Mỗi đề xuất cần có các nội dung:

- Tên chương trình đào tạo.
- Lĩnh vực và chuyên ngành.
- Lý do cần xây dựng chương trình.
- Nhu cầu nhân lực và cơ hội nghề nghiệp.
- Nhóm đối tượng phù hợp.
- Các kỹ năng trọng tâm cần trang bị.

AI có thể được sử dụng để hỗ trợ tổng hợp thông tin, xây dựng mô tả chương trình và gợi ý nội dung đào tạo dựa trên kết quả phân tích.

**Bước 5: Xây dựng cấu trúc chương trình đào tạo**

Sau khi xác định chương trình cần đề xuất, hệ thống hỗ trợ xây dựng nội dung đào tạo chi tiết.

Các thành phần chính gồm:

| Thành phần             | Nội dung                                                                        |
| ------------------------ | -------------------------------------------------------------------------------- |
| Mục tiêu đào tạo    | Xác định kiến thức và năng lực người học cần đạt được           |
| Đối tượng đào tạo | Nhóm người học phù hợp với chương trình                                |
| Điều kiện đầu vào  | Kiến thức và kỹ năng nền tảng cần có                                    |
| Thời lượng            | Thời gian dự kiến hoàn thành chương trình                                |
| Học phần               | Các môn học được tổ chức theo trình tự từ cơ bản đến chuyên sâu |
| Chuẩn đầu ra          | Kiến thức, kỹ năng và năng lực sau đào tạo                             |
| Dự án thực hành      | Các bài tập hoặc dự án mô phỏng yêu cầu công việc thực tế          |

Các học phần cần có sự liên kết, bảo đảm người học được trang bị kiến thức nền tảng trước khi tiếp cận nội dung chuyên sâu và thực hành.

**Bước 6: Đánh giá và xếp hạng mức độ ưu tiên**

Các chương trình được đề xuất cần được đánh giá dựa trên những tiêu chí:

- Mức độ phù hợp với xu hướng kỹ năng toàn cầu.
- Nhu cầu tuyển dụng trong nước.
- Mức độ cần thiết của chương trình so với nội dung đào tạo hiện có.
- Tiềm năng phát triển trong tương lai.
- Tính khả thi khi triển khai.

Có thể xây dựng thang điểm ưu tiên với trọng số tham khảo:

| Tiêu chí                                 |     Trọng số |
| ------------------------------------------ | -------------: |
| Xu hướng kỹ năng toàn cầu            |            25% |
| Nhu cầu tuyển dụng trong nước         |            25% |
| Mức độ cần thiết của chương trình |            25% |
| Tiềm năng phát triển                   |            15% |
| Tính khả thi                             |            10% |
| **Tổng cộng**                      | **100%** |

Điểm ưu tiên được sử dụng để phân loại các chương trình thành ba mức: Cao, Trung bình và Thấp.

Các trọng số cần được hiệu chỉnh dựa trên dữ liệu và yêu cầu thực tế của đơn vị đào tạo.

**Bước 7: Thẩm định và hoàn thiện đề xuất**

Các chương trình được tạo ra không mặc nhiên được xem là chương trình chính thức. Nhà quản lý hoặc chuyên gia đào tạo cần xem xét nội dung, đánh giá tính phù hợp và đưa ra quyết định.

Hệ thống hỗ trợ lưu trạng thái thẩm định, ghi nhận ý kiến đánh giá và theo dõi quá trình hoàn thiện chương trình.

## 4. Các chức năng chính của hệ thống

**4.1. Tổng quan đề xuất đào tạo**

Hiển thị các chỉ số tổng hợp:

- Số lượng tin tuyển dụng được phân tích.
- Số lượng kỹ năng được nhận diện.
- Số lượng chương trình đào tạo được khảo sát.
- Số lượng học phần được đối chiếu.
- Số lượng chương trình đào tạo được đề xuất.

Các chỉ số giúp người quản lý nắm bắt tình hình phân tích và kết quả đề xuất.

**4.2. Phân tích xu hướng và nhu cầu đào tạo**

Hiển thị các biểu đồ trực quan về xu hướng kỹ năng toàn cầu, nhu cầu kỹ năng tại Việt Nam và mức độ xuất hiện của các kỹ năng trong chương trình đào tạo hiện có.

Qua đó, người dùng có thể nhận biết những lĩnh vực đang có nhu cầu phát triển và cần được quan tâm trong hoạt động đào tạo.

**4.3. Danh sách chương trình đào tạo đề xuất**

Hiển thị danh sách chương trình được hệ thống đề xuất, kèm theo:

- Tên chương trình.
- Lĩnh vực đào tạo.
- Điểm ưu tiên.
- Mức độ ưu tiên.
- Nhóm kỹ năng trọng tâm.
- Căn cứ đề xuất.

Người dùng có thể tìm kiếm, lọc, sắp xếp và xem thông tin chi tiết của từng chương trình.

**4.4. Chi tiết chương trình đào tạo**

Cung cấp nội dung đầy đủ về chương trình, bao gồm lý do đề xuất, mục tiêu, đối tượng, thời lượng, cấu trúc học phần, chuẩn đầu ra và điều kiện triển khai.

Đây là nội dung quan trọng nhất, giúp chuyển kết quả phân tích thành một phương án đào tạo cụ thể có thể xem xét và triển khai.

**4.5. Quản lý thẩm định chương trình**

Hỗ trợ người quản lý theo dõi trạng thái của từng đề xuất, ghi nhận ý kiến đánh giá và cập nhật kết quả thẩm định.

Các trạng thái có thể gồm: Chờ thẩm định, Đang xem xét, Đã phê duyệt và Cần chỉnh sửa.

## 5. Công nghệ và phương pháp triển khai

Chức năng được xây dựng dựa trên kiến trúc công nghệ chung của hệ thống.

| Thành phần      | Công nghệ / phương pháp    | Vai trò                                                  |
| ----------------- | ------------------------------- | --------------------------------------------------------- |
| Backend           | Django                          | Xử lý nghiệp vụ và cung cấp API                     |
| Cơ sở dữ liệu | PostgreSQL                      | Lưu trữ dữ liệu và thông tin đề xuất             |
| Xử lý dữ liệu | Python, Pandas                  | Làm sạch, chuẩn hóa và phân tích dữ liệu         |
| Phân tích BI    | Apache Superset                 | Trực quan hóa xu hướng và nhu cầu kỹ năng         |
| AI                | Mô hình ngôn ngữ lớn (LLM) | Hỗ trợ xây dựng nội dung chương trình             |
| Giao diện        | HTML, CSS, JavaScript           | Hiển thị thông tin và tương tác với người dùng |

Việc kết hợp các công nghệ trên giúp hệ thống thực hiện quá trình từ thu thập dữ liệu, phân tích nhu cầu đến xây dựng và quản lý đề xuất chương trình đào tạo.

## 6. Kết quả đầu ra

Kết quả của chức năng là danh sách các chương trình đào tạo tiềm năng được xây dựng dựa trên dữ liệu phân tích.

Mỗi chương trình có thể cung cấp:

- Tên và lĩnh vực đào tạo.
- Căn cứ và lý do đề xuất.
- Nhu cầu nhân lực liên quan.
- Các kỹ năng cần trang bị.
- Mục tiêu và đối tượng đào tạo.
- Cấu trúc học phần.
- Chuẩn đầu ra.
- Thời lượng dự kiến.
- Điểm ưu tiên và trạng thái thẩm định.

Ví dụ, khi hệ thống nhận diện nhu cầu ngày càng tăng đối với kỹ năng triển khai, vận hành và giám sát mô hình AI, đồng thời nhận thấy nội dung này chưa được bao phủ đầy đủ trong phạm vi chương trình đào tạo đã khảo sát, hệ thống có thể đề xuất chương trình chuyên sâu về Kỹ thuật vận hành mô hình AI (MLOps Engineering).

Đề xuất này có thể bao gồm các học phần như Python nâng cao, triển khai mô hình học máy, Docker, Kubernetes, MLflow, CI/CD và giám sát mô hình.

Đây là ví dụ minh họa cho cách thức xây dựng đề xuất, không phải kết luận rằng lĩnh vực MLOps hiện chưa có chương trình đào tạo tại Việt Nam.

## 7. Khó khăn và hướng hoàn thiện

Trong quá trình xây dựng chức năng, một số vấn đề cần được quan tâm:

**Thứ nhất, dữ liệu chương trình đào tạo trong nước còn hạn chế.**

Việc thu thập thông tin về chương trình, học phần và chuẩn đầu ra từ các cơ sở giáo dục có thể gặp khó khăn do dữ liệu phân tán và chưa đồng nhất. Cần mở rộng nguồn dữ liệu khảo sát để nâng cao độ chính xác khi đánh giá nhu cầu xây dựng chương trình mới.

**Thứ hai, việc chuẩn hóa kỹ năng cần được thực hiện cẩn thận.**

Một kỹ năng có thể xuất hiện dưới nhiều tên gọi khác nhau trong dữ liệu tuyển dụng và tài liệu đào tạo. Do đó, cần có cơ chế chuẩn hóa và phân loại phù hợp để tránh sai lệch khi đối chiếu.

**Thứ ba, nội dung chương trình do AI hỗ trợ tạo ra cần được kiểm chứng.**

AI có thể hỗ trợ tổng hợp thông tin và gợi ý học phần, nhưng các nội dung về mục tiêu, chuẩn đầu ra và tính phù hợp cần được chuyên gia đánh giá trước khi triển khai thực tế.

**Thứ tư, cần bổ sung dữ liệu và kiểm thử thực nghiệm.**

Cần mở rộng dữ liệu tuyển dụng, dữ liệu chương trình đào tạo và thực hiện kiểm thử kết quả đề xuất để đánh giá tính chính xác, mức độ phù hợp và khả năng ứng dụng của hệ thống.

## 8. Kết luận

Chức năng Đề xuất chương trình đào tạo góp phần chuyển đổi dữ liệu thị trường lao động và xu hướng kỹ năng thành các phương án phát triển chương trình đào tạo có cơ sở.

Thông qua việc kết hợp phân tích dữ liệu, công nghệ BI và AI, hệ thống hỗ trợ nhận diện nhu cầu nhân lực, đánh giá các lĩnh vực cần được quan tâm và xây dựng đề xuất chương trình đào tạo mới với mục tiêu, học phần và chuẩn đầu ra cụ thể.

Chức năng không chỉ cung cấp thông tin thống kê mà còn hướng đến hỗ trợ nhà quản lý đưa ra quyết định trong việc phát triển và cập nhật chương trình đào tạo, góp phần nâng cao khả năng đáp ứng của hoạt động giáo dục đối với nhu cầu của thị trường lao động.
