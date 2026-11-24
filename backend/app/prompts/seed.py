"""Prompt chuẩn nạp sẵn khi bảng còn trống. Biến viết dạng {{ten_bien}}: người dùng thay trước khi gửi."""
# ruff: noqa: E501  (văn bản prompt dài là dữ liệu, không ngắt dòng được)

SYSTEM_AUTHOR = "Hệ thống"
SYSTEM_EMAIL = "system@prompt-library.local"

# (category, title, description, body)
SEED: list[tuple[str, str, str, str]] = [
    (
        "viet-email",
        "Soạn email công việc",
        "Email ngắn gọn, lịch sự, có đề nghị hành động rõ ràng.",
        "Hãy soạn một email công việc bằng tiếng Việt, giọng lịch sự và ngắn gọn.\n"
        "- Người nhận: {{nguoi_nhan}}\n- Mục đích: {{muc_dich}}\n- Ý chính cần nêu: {{y_chinh}}\n"
        "- Hạn chót / việc mong đợi (nếu có): {{han_chot}}\n\n"
        "Trả về: dòng tiêu đề, nội dung email (tối đa 150 từ), và lời chào kết.",
    ),
    (
        "viet-email",
        "Trả lời email khó / phàn nàn",
        "Phản hồi khách hàng hoặc đồng nghiệp đang bức xúc.",
        'Dưới đây là email tôi nhận được:\n"""\n{{noi_dung_email}}\n"""\n\n'
        "Hãy soạn bản trả lời: ghi nhận cảm xúc của người gửi, xin lỗi nếu có lỗi từ phía chúng tôi, "
        "nêu cách xử lý và mốc thời gian cụ thể. Không hứa điều tôi chưa xác nhận. Giọng bình tĩnh, chuyên nghiệp.",
    ),
    (
        "hop-hanh-chinh",
        "Biên bản cuộc họp",
        "Biến ghi chú hoặc bản chép lời thành biên bản có cấu trúc.",
        "Từ nội dung cuộc họp dưới đây, hãy lập biên bản gồm: (1) Thời gian, thành phần tham dự; "
        "(2) Các nội dung đã thảo luận; (3) Quyết định đã chốt; "
        "(4) Bảng việc cần làm: Việc | Người phụ trách | Hạn.\n"
        'Chỉ dùng thông tin có trong nội dung, chỗ nào thiếu ghi "chưa rõ".\n\n'
        'Nội dung:\n"""\n{{noi_dung_hop}}\n"""',
    ),
    (
        "hop-hanh-chinh",
        "Tóm tắt tài liệu dài",
        "Tóm tắt cho người bận: kết luận trước, chi tiết sau.",
        "Tóm tắt tài liệu sau cho {{doi_tuong_doc}}. Bắt đầu bằng 2-3 câu kết luận chính, "
        "sau đó liệt kê tối đa 7 ý quan trọng, rồi nêu các rủi ro hoặc điểm cần quyết định nếu có. "
        'Giữ nguyên số liệu và tên riêng.\n\nTài liệu:\n"""\n{{tai_lieu}}\n"""',
    ),
    (
        "hop-hanh-chinh",
        "Thông báo nội bộ",
        "Thông báo ngắn tới toàn công ty hoặc một phòng ban.",
        "Soạn thông báo nội bộ gửi {{doi_tuong}} về: {{chu_de}}.\n"
        "Gồm: tiêu đề, bối cảnh một câu, nội dung thay đổi / yêu cầu, thời điểm áp dụng ({{thoi_diem}}), "
        "đầu mối liên hệ ({{dau_moi}}). Dưới 120 từ, giọng trung tính.",
    ),
    (
        "phan-tich",
        "Phân tích số liệu từ bảng",
        "Rút nhận xét và điểm bất thường từ dữ liệu dán vào.",
        'Dưới đây là dữ liệu (dạng bảng/CSV):\n"""\n{{du_lieu}}\n"""\n\n'
        "Hãy: (1) mô tả ngắn dữ liệu gồm những gì; (2) nêu 3-5 nhận xét nổi bật có kèm con số; "
        "(3) chỉ ra điểm bất thường hoặc thiếu sót của dữ liệu; (4) đề xuất việc nên kiểm tra tiếp. "
        "Không suy đoán ngoài dữ liệu.",
    ),
    (
        "phan-tich",
        "So sánh các phương án",
        "Bảng ưu nhược điểm và khuyến nghị có lý do.",
        "Tôi cần chọn giữa các phương án: {{cac_phuong_an}}. Bối cảnh và ràng buộc: {{boi_canh}}.\n"
        "Hãy so sánh theo bảng (tiêu chí: chi phí, thời gian, rủi ro, khả năng mở rộng, công sức vận hành), "
        "sau đó đưa ra khuyến nghị một phương án kèm lý do và điều kiện khiến khuyến nghị đổi.",
    ),
    (
        "lap-trinh",
        "Rà soát đoạn mã",
        "Tìm lỗi, rủi ro bảo mật và gợi ý cải thiện.",
        "Hãy rà soát đoạn mã {{ngon_ngu}} sau. Liệt kê theo mức độ nghiêm trọng: lỗi logic, "
        "rủi ro bảo mật, vấn đề hiệu năng, điểm khó bảo trì. Mỗi mục nêu dòng liên quan và cách sửa ngắn gọn.\n\n"
        "```\n{{doan_ma}}\n```",
    ),
    (
        "lap-trinh",
        "Giải thích lỗi / stack trace",
        "Hiểu nguyên nhân và hướng khắc phục.",
        "Tôi gặp lỗi sau khi {{hanh_dong}}:\n```\n{{thong_bao_loi}}\n```\n"
        "Môi trường: {{moi_truong}}.\nHãy giải thích bằng ngôn ngữ dễ hiểu lỗi này nghĩa là gì, "
        "liệt kê 3 nguyên nhân khả dĩ theo thứ tự khả năng, và cách kiểm tra từng nguyên nhân.",
    ),
    (
        "dich-thuat",
        "Dịch Việt - Anh chuyên nghiệp",
        "Dịch giữ đúng giọng văn và thuật ngữ.",
        "Dịch đoạn sau sang {{ngon_ngu_dich}}, giữ giọng {{giong_van}} và dùng thuật ngữ chuyên ngành {{linh_vuc}} "
        "cho chuẩn. Nếu có cụm khó dịch sát nghĩa, thêm chú thích ngắn trong ngoặc vuông.\n\n"
        '"""\n{{van_ban}}\n"""',
    ),
    (
        "nhan-su",
        "Mô tả công việc (JD)",
        "Bản nháp JD rõ ràng, tránh yêu cầu thừa.",
        "Soạn mô tả công việc cho vị trí {{vi_tri}} thuộc {{phong_ban}}. Gồm: mục đích vị trí, "
        "5-7 trách nhiệm chính, yêu cầu bắt buộc, yêu cầu ưu tiên, quyền lợi. "
        "Dùng ngôn ngữ trung lập về giới tính và độ tuổi; không đưa yêu cầu không liên quan tới công việc.",
    ),
    (
        "nhan-su",
        "Câu hỏi phỏng vấn theo năng lực",
        "Bộ câu hỏi hành vi kèm tiêu chí chấm.",
        "Đề xuất {{so_cau}} câu hỏi phỏng vấn theo hành vi (dạng STAR) cho vị trí {{vi_tri}}, "
        "kiểm tra các năng lực: {{nang_luc}}. Với mỗi câu, nêu dấu hiệu của câu trả lời tốt và dấu hiệu cảnh báo.",
    ),
    (
        "khac",
        "Viết lại cho rõ và ngắn hơn",
        "Chỉnh một đoạn văn dài dòng thành súc tích.",
        "Viết lại đoạn sau cho rõ ràng, ngắn hơn khoảng một nửa, giữ nguyên ý và số liệu. "
        'Giọng {{giong_van}}. Trả về bản mới, rồi liệt kê ngắn những gì đã lược bỏ.\n\n"""\n{{doan_van}}\n"""',
    ),
    (
        "viet-email",
        "Email nhắc việc / đòi tiến độ",
        "Nhắc nhẹ nhàng nhưng rõ hạn, không gây căng thẳng.",
        "Soạn email nhắc {{nguoi_nhan}} về việc {{cong_viec}}, đã hứa xong từ {{ngay_hen}}. Giọng lịch sự, không trách móc; "
        "hỏi có vướng gì cần hỗ trợ không và đề nghị mốc mới cụ thể. Dưới 100 từ.",
    ),
    (
        "viet-email",
        "Email từ chối khéo",
        "Từ chối yêu cầu mà vẫn giữ quan hệ, có phương án thay thế.",
        "Soạn email từ chối yêu cầu sau của {{nguoi_nhan}}: {{yeu_cau}}. Lý do (nói vừa đủ, không lộ thông tin nội bộ): {{ly_do}}. "
        "Cảm ơn họ, từ chối rõ ràng không vòng vo, đề xuất một phương án thay thế hoặc thời điểm khác nếu có. Giọng ấm áp, chuyên nghiệp.",
    ),
    (
        "viet-email",
        "Email cảm ơn / chúc mừng",
        "Lời cảm ơn cụ thể, không sáo rỗng.",
        "Viết email ngắn gửi {{nguoi_nhan}} để cảm ơn/chúc mừng về {{su_viec}}. Nêu một đóng góp hoặc chi tiết cụ thể: {{chi_tiet}}, "
        "và tác động tích cực của nó. Tránh câu sáo rỗng, tối đa 80 từ.",
    ),
    (
        "hop-hanh-chinh",
        "Chương trình họp (agenda)",
        "Chuẩn bị cuộc họp có mục tiêu, thời lượng từng phần.",
        "Lập chương trình họp {{thoi_luong}} phút về {{chu_de}} cho {{thanh_phan}}. Gồm: mục tiêu cuộc họp (1-2 câu), "
        "các mục thảo luận kèm thời lượng và người dẫn, việc cần chuẩn bị trước, kết quả mong đợi khi kết thúc.",
    ),
    (
        "hop-hanh-chinh",
        "Báo cáo tiến độ tuần",
        "Báo cáo gọn cho quản lý: đã làm, sắp làm, vướng mắc.",
        "Từ ghi chú công việc dưới đây, viết báo cáo tuần gồm 4 phần: Đã hoàn thành; Đang làm (kèm % hoặc mốc dự kiến); "
        "Kế hoạch tuần tới; Vướng mắc cần hỗ trợ. Mỗi ý một dòng, có số liệu nếu có, không thêm việc không có trong ghi chú.\n\n"
        '"""\n{{ghi_chu}}\n"""',
    ),
    (
        "hop-hanh-chinh",
        "Đề xuất / tờ trình ngắn",
        "Trình bày đề xuất để lãnh đạo ra quyết định.",
        "Soạn tờ trình ngắn đề xuất {{de_xuat}}. Cấu trúc: vấn đề hiện tại; đề xuất; lợi ích (nên định lượng); chi phí và nguồn lực; "
        "rủi ro và cách giảm; đề nghị quyết định cụ thể kèm hạn. Giữ dưới một trang, văn phong hành chính rõ ràng.",
    ),
    (
        "phan-tich",
        "Phân tích nguyên nhân gốc (5 Whys)",
        "Đi từ sự cố tới nguyên nhân gốc và hành động khắc phục.",
        "Sự cố / vấn đề: {{su_co}}. Bối cảnh đã biết: {{boi_canh}}.\nHãy áp dụng 5 Whys: nêu chuỗi \"tại sao\" với giả thuyết ở mỗi bước và "
        "cách kiểm chứng, chỉ ra nguyên nhân gốc khả dĩ nhất, rồi đề xuất hành động khắc phục (ngay) và phòng ngừa (lâu dài), kèm người phụ trách gợi ý.",
    ),
    (
        "phan-tich",
        "SWOT cho một ý tưởng / dự án",
        "Đánh giá nhanh điểm mạnh, yếu, cơ hội, thách thức.",
        "Phân tích SWOT cho: {{y_tuong}} trong bối cảnh {{boi_canh}}. Mỗi mục 3-5 ý cụ thể (tránh chung chung), "
        "sau đó rút ra 3 hành động ưu tiên và 1 giả định rủi ro nhất cần kiểm chứng trước.",
    ),
    (
        "phan-tich",
        "Rút ý chính từ phản hồi khách hàng",
        "Nhóm và đếm chủ đề trong nhiều phản hồi.",
        "Dưới đây là các phản hồi của khách hàng:\n\"\"\"\n{{phan_hoi}}\n\"\"\"\n"
        "Nhóm theo chủ đề, mỗi chủ đề nêu số lượng phản hồi, mức độ (khen/chê/trung tính), một trích dẫn tiêu biểu. "
        "Kết thúc bằng 3 đề xuất cải thiện xếp theo tác động. Không bịa phản hồi không có trong dữ liệu.",
    ),
    (
        "lap-trinh",
        "Viết unit test",
        "Sinh test cho một hàm, gồm ca biên và ca lỗi.",
        "Viết unit test bằng {{framework}} cho hàm sau. Bao gồm: ca bình thường, ca biên, đầu vào không hợp lệ, và ca lỗi mong đợi. "
        "Đặt tên test mô tả hành vi. Chỉ ra ca nào code hiện tại có thể sai.\n\n```\n{{ma_nguon}}\n```",
    ),
    (
        "lap-trinh",
        "Viết truy vấn SQL",
        "Từ mô tả bằng lời sang SQL, kèm giải thích.",
        "Cấu trúc bảng ({{he_csdl}}):\n```\n{{schema}}\n```\nYêu cầu: {{yeu_cau}}.\n"
        "Viết truy vấn SQL tối ưu, giải thích ngắn từng phần, lưu ý chỉ mục nên có và trường hợp NULL hoặc trùng lặp có thể làm sai kết quả.",
    ),
    (
        "dich-thuat",
        "Chỉnh văn bản tiếng Anh cho tự nhiên",
        "Sửa ngữ pháp và giọng văn, giải thích thay đổi.",
        "Chỉnh đoạn tiếng Anh sau cho tự nhiên và đúng ngữ pháp, giọng {{giong_van}}. Trả về bản đã chỉnh, "
        "rồi liệt kê tối đa 5 thay đổi quan trọng kèm lý do ngắn để tôi học.\n\n\"\"\"\n{{van_ban}}\n\"\"\"",
    ),
    (
        "nhan-su",
        "Phản hồi đánh giá nhân viên",
        "Góp ý cụ thể, công bằng, dựa trên sự kiện.",
        "Giúp tôi viết phản hồi đánh giá cho nhân viên làm vị trí {{vi_tri}} dựa trên các ghi nhận: {{ghi_nhan}}. "
        "Cấu trúc: điểm mạnh (có ví dụ), điểm cần cải thiện (mô tả hành vi, không nhận xét tính cách), mục tiêu kỳ tới, hỗ trợ tôi sẽ cung cấp. "
        "Giọng tôn trọng, cụ thể, tránh từ đánh giá chung chung.",
    ),
    (
        "nhan-su",
        "Kế hoạch đào tạo nhân viên mới",
        "Lộ trình 30-60-90 ngày cho người mới.",
        "Lập kế hoạch hội nhập 30-60-90 ngày cho vị trí {{vi_tri}} tại {{phong_ban}}. Mỗi mốc gồm: mục tiêu, việc cần học, "
        "người cần gặp, tiêu chí để biết đã đạt, và cuộc trao đổi với quản lý. Ưu tiên thực hành hơn đọc tài liệu.",
    ),
    (
        "khac",
        "Giải thích khái niệm cho người mới",
        "Giải thích dễ hiểu, có ví dụ đời thường.",
        "Giải thích {{khai_niem}} cho người {{trinh_do}}. Bắt đầu bằng một câu định nghĩa, sau đó dùng một ví dụ đời thường, "
        "nêu 2 hiểu lầm phổ biến, và kết thúc bằng 3 câu hỏi để tôi tự kiểm tra đã hiểu chưa.",
    ),
    (
        "khac",
        "Kiểm tra lại câu trả lời của AI",
        "Dùng sau khi nhận kết quả để rà lỗi và chỗ bịa.",
        "Dưới đây là một câu trả lời cần kiểm tra:\n\"\"\"\n{{cau_tra_loi}}\n\"\"\"\n"
        "Hãy rà soát: (1) các khẳng định có thể sai hoặc không có nguồn; (2) số liệu/tên riêng cần xác minh; "
        "(3) chỗ lập luận nhảy bước; (4) thông tin quan trọng còn thiếu. Với mỗi điểm nêu cách xác minh. Không viết lại câu trả lời.",
    ),
]
