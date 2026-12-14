# Hướng dẫn sử dụng LEO Bot

> Đối tượng: người dùng PropTech/bất động sản
>
> Vai trò minh họa: **CEO / Executive**
>
> Môi trường demo: `https://leobot.example.com`

Tài liệu này hướng dẫn cách sử dụng LEO Bot để quản lý danh mục dự án, tồn kho
căn, cơ hội đầu tư, hồ sơ khách hàng, khảo sát, KPI, tài liệu tri thức, trợ lý
AI và hành động điều hành.

Ảnh màn hình được chụp bằng Playwright ở kích thước viewport, không chụp toàn
chiều cao trang.

## Cách đọc hướng dẫn

Mỗi chức năng trong tài liệu được trình bày theo ba câu hỏi:

| Câu hỏi | Mục đích |
|---|---|
| **What — Là gì?** | Hiểu đối tượng nghiệp vụ, dữ liệu và nút điều khiển. |
| **Why — Vì sao?** | Hiểu giá trị vận hành, thương mại và kiểm soát. |
| **How — Bằng cách nào?** | Thực hiện đúng quy trình, vai trò và yêu cầu bằng chứng. |

LEO Bot là nền tảng hỗ trợ quyết định, không thay thế hợp đồng đã duyệt,
tư vấn pháp lý, thẩm định giá hoặc phê duyệt của người có thẩm quyền.

Người dùng cần phân biệt:

* **Dữ liệu hệ thống** — giá trị được lưu hoặc quản lý trong bản ghi có kiểm soát;
* **Tóm tắt AI** — nội dung do AI tạo ra, phải được đối chiếu bằng bằng chứng;
* **Quyết định** — hành động của người có vai trò và thẩm quyền phù hợp.

Cách sử dụng tài liệu:

1. Dùng **What** để xác định đúng màn hình.
2. Dùng **Why** để hiểu giá trị và mục tiêu kiểm soát.
3. Dùng **How** để thao tác đúng quy trình và để lại dấu vết kiểm toán.

## Vai trò và phạm vi

| Vai trò | Mục đích sử dụng chính |
|---|---|
| CEO / Executive | Tổng quan chiến lược, báo cáo, cơ hội đầu tư và hành động điều hành |
| Business Director | Dự án, unit, KPI, pipeline bán hàng và hiệu suất đội ngũ |
| Sales | Khách hàng, lead, dự án, tồn kho căn và cơ hội bán hàng |
| Finance / Accounting | KPI tài chính, công nợ, ngân sách, kế toán và rà soát |
| Legal / Compliance | Pháp nhân, nghĩa vụ pháp lý, tài liệu và kiểm tra tuân thủ |
| Knowledge Manager / Reviewer | Nguồn tri thức, duyệt tài liệu, ingestion và public publishing |
| Administrator | Danh tính, phân quyền, người dùng, nhật ký và vận hành hệ thống |

Một màn hình có thể xuất hiện nhưng nút hành động không hiển thị nếu vai trò
không có quyền `manage` hoặc dữ liệu ngoài phạm vi tenant.

## Bản đồ chức năng: What / Why / How

| Chức năng | What — cung cấp gì | Why — vì sao cần dùng | How — cách sử dụng |
|---|---|---|---|
| LEO AI Chatbot | Câu trả lời có trích dẫn từ tri thức và dữ liệu được duyệt | Giảm thời gian tra cứu và giữ câu trả lời trong phạm vi tenant | Chọn source, đặt câu hỏi cụ thể và kiểm tra evidence |
| Bảng điều khiển | Chỉ số tổng quan danh mục và tình trạng vận hành | Tạo góc nhìn điều hành nhanh | Đọc thẻ, mở module liên quan và kiểm tra thời điểm dữ liệu |
| Tổng quan điều hành | Bản tin, rủi ro, quyết định và hành động | Chuyển thông tin thành việc có owner và hạn hoàn tất | Rà soát, tạo, phân công, chặn, hoàn tất hoặc hủy hành động |
| Danh sách cơ hội đầu tư | Giai đoạn cơ hội, xác minh, kịch bản và báo cáo | Hỗ trợ thẩm định đầu tư có đối chiếu | Mở cơ hội, so sánh Base/Downside/Upside và xem báo cáo |
| Hiệu suất dự án & bán hàng | Tồn kho, phễu bán hàng và KPI dự án | Cải thiện tiêu thụ và follow-up bán hàng | Chọn dự án, kiểm tra unit và mở hành động ưu tiên |
| Dự án & tồn kho căn | Hồ sơ project/unit có kiểm soát | Giữ dữ liệu danh mục và bán hàng nhất quán | Tìm, mở, tạo hoặc sửa trong quyền được cấp |
| Hồ sơ khách hàng | Persona, lead, giao dịch và hoạt động | Hỗ trợ quản lý quan hệ khách hàng | Tìm, lọc và mở hồ sơ phù hợp |
| Khảo sát | Thu thập nhu cầu, phản hồi và đánh giá có cấu trúc | Tạo bằng chứng khách hàng và thị trường | Chọn khảo sát, thu thập response và đối chiếu lead/profile |
| Business KPIs | Actual, target, variance và chất lượng dữ liệu | Kết nối số liệu với kết quả kinh doanh | Chọn KPI, kiểm tra source/timestamp và xử lý KPI bất thường |
| Knowledge Sources | Upload, duyệt, chia chunk, embed và truy xuất tài liệu | Xây ranh giới bằng chứng cho AI và public chat | Tải, duyệt, xử lý, kiểm tra Ready for search |
| Trang tri thức công khai | Chat dựa trên tài liệu công khai đã duyệt | Cung cấp trải nghiệm 5W1H không cần tài khoản nội bộ | Chọn ngôn ngữ, đặt câu hỏi và kiểm tra Evidence Sources |

## Mục lục

1. [Đăng nhập](#1-đăng-nhập)
2. [Thanh menu](#2-thanh-menu)
3. [LEO AI Chatbot](#3-leo-ai-chatbot)
4. [Bảng điều khiển](#4-bảng-điều-khiển)
5. [Tổng quan điều hành](#5-tổng-quan-điều-hành)
6. [Danh sách cơ hội đầu tư](#6-danh-sách-cơ-hội-đầu-tư)
7. [Hiệu suất dự án và bán hàng](#7-hiệu-suất-dự-án-và-bán-hàng)
8. [Dự án và tồn kho căn](#8-dự-án-và-tồn-kho-căn)
9. [Cơ hội đầu tư và quỹ đất](#9-cơ-hội-đầu-tư-và-quỹ-đất)
10. [Hồ sơ khách hàng](#10-hồ-sơ-khách-hàng)
11. [Khảo sát](#11-khảo-sát)
12. [Business KPIs](#12-business-kpis)
13. [Legal Entities](#13-legal-entities)
14. [Knowledge Sources](#14-knowledge-sources)
15. [Processing & Indexing Jobs](#15-processing--indexing-jobs)
16. [Activity & Audit](#16-activity--audit)
17. [Role Permissions](#17-role-permissions)
18. [User Management](#18-user-management)
19. [Trang tri thức công khai](#19-trang-tri-thức-công-khai)
20. [Hành động quản lý](#20-hành-động-quản-lý)
21. [Checklist cho CEO](#21-checklist-cho-ceo)
22. [Xử lý sự cố](#22-xử-lý-sự-cố)

---

## 1. Đăng nhập

Mở:

```text
https://leobot.example.com/admin
```

Nhập **Username** và **Password**, sau đó chọn **Sign in**.

Tài khoản demo CEO:

```text
Username: ceo
Password: Leo@2026
```

![Màn hình đăng nhập](./images-vi/01-login.png)

Sau đăng nhập, góc trên bên phải hiển thị tổ chức, vai trò và trạng thái
Online.

### 1.1. Đổi vai trò

Nếu tài khoản được gán nhiều vai trò:

1. Mở menu vai trò/tài khoản.
2. Chọn vai trò mong muốn.
3. Kiểm tra lại thanh menu và các nút thao tác.
4. Refresh trang nếu giao diện chưa cập nhật quyền.

### 1.2. Ngôn ngữ

Dùng bộ chọn **dashboard-language** ở thanh trên cùng để chuyển giữa:

- English
- Tiếng Việt

Ngôn ngữ được lưu trong trình duyệt.

### 1.3. Phân quyền

LEO Bot có thể ẩn:

- module;
- nút Create;
- nút Edit;
- nút Approve;
- dữ liệu ngoài scope.

Không có quyền không tự động tạo quyền truy cập.

---

## 2. Thanh menu

Thanh menu được tổ chức theo quy trình làm việc của doanh nghiệp bất động sản.

### 2.1. PLATFORM

- LEO AI Chatbot

### 2.2. EXECUTIVE WORKSPACE

- Bảng điều khiển
- Tổng quan điều hành
- Danh sách cơ hội đầu tư
- Hiệu suất dự án & bán hàng

### 2.3. PORTFOLIO & SALES

- Dự án & tồn kho
- Tồn kho căn
- Cơ hội đầu tư/quỹ đất
- Khách hàng & đối tác
- Khảo sát

### 2.4. INSIGHTS & OPERATIONS

- Business KPIs
- Legal Entities
- Knowledge Sources
- Processing & Indexing Jobs

### 2.5. ADMINISTRATION

- Activity & Audit
- Role Permissions
- User Management

Luồng đề xuất:

```text
LEO AI Chatbot
→ Bảng điều khiển
→ Tổng quan điều hành
→ Danh sách cơ hội đầu tư
→ Hiệu suất dự án & bán hàng
→ Dự án, tồn kho, khách hàng
→ KPI và tri thức
→ Audit và quản trị
```

Trên desktop có thể thu gọn sidebar thành icon-only.

---

## 3. LEO AI Chatbot

Chọn **LEO AI Chatbot** trong nhóm PLATFORM.

![Màn hình LEO AI Chatbot](./images-vi/02-leo-ai-chatbot.png)

Màn hình gồm:

- trạng thái trợ lý;
- lịch sử hội thoại;
- Knowledge Sources;
- Executive Questions;
- ô tìm kiếm nguồn;
- ô nhập câu hỏi;
- nút gửi;
- trích dẫn bằng chứng.

### 3.1. Đặt câu hỏi

Nhập câu hỏi tự nhiên và nhấn Enter hoặc nút gửi.

Ví dụ:

- “Tóm tắt tình hình tồn kho và công nợ quá hạn của ENTERPRISE River Park.”
- “Dự án nào có tỷ lệ tiêu thụ thấp?”
- “Cơ hội đầu tư nào đang chờ rà soát?”
- “Nghĩa vụ pháp lý nào đến hạn trong 14 ngày?”
- “Hành động nào có thể cải thiện hiệu suất bán hàng?”

### 3.2. Chọn Knowledge Sources

Phạm vi source có thể gồm:

- Tất cả source;
- Projects;
- Units;
- Land and investments;
- Business KPIs;
- Các nguồn được cấu hình khác.

Chọn ít source liên quan hơn thường cho câu trả lời tập trung hơn.

### 3.3. Executive Questions

Mẫu câu hỏi có thể theo:

- Executive Overview;
- Business KPIs;
- Sales & Project Performance;
- Land & Investment;
- Organization;
- Legal & Compliance.

Chọn câu hỏi mẫu để điền nhanh vào ô chat.

### 3.4. Kiểm tra câu trả lời

Luôn kiểm tra:

- kết luận;
- số liệu;
- evidence reference;
- tên tài liệu;
- thời điểm dữ liệu;
- giả định;
- cảnh báo.

Không dùng câu trả lời AI thay định giá chuyên nghiệp, ý kiến pháp lý hoặc quyết
định đầu tư cuối cùng.

---

## 4. Bảng điều khiển

Chọn **Bảng điều khiển** trong EXECUTIVE WORKSPACE.

![Bảng điều khiển tổng quan](./images-vi/03-dashboard-overview.png)

Bảng điều khiển hiển thị:

- Legal Entities;
- Projects;
- Active Units;
- Land & Investment Deals;
- Knowledge Sources;
- Total profiles;
- Total surveys.

### 4.1. Portfolio Data

Các thẻ dẫn đến:

- Legal Entities;
- Projects & Inventory;
- Unit Inventory;
- Land & Investment Deals;
- Business KPIs.

### 4.2. Knowledge Base Health

Knowledge Base Health cho biết:

- search index health;
- Ready for search;
- Processing;
- Pending;
- Failed;
- searchable sections;
- audience;
- content approval;
- version;
- effective date.

Nếu có Processing hoặc Failed, mở Processing & Indexing Jobs.

### 4.3. Thời điểm cập nhật

Kiểm tra “Live portfolio summary” và thời gian cập nhật trước khi dùng số liệu
trong họp điều hành.

Nếu số liệu bất thường:

1. Mở module liên quan.
2. Kiểm tra bộ lọc.
3. Mở bản ghi nguồn.
4. Kiểm tra freshness và quality status.

---

## 5. Tổng quan điều hành

Chọn **Tổng quan điều hành**.

![Tổng quan điều hành](./images-vi/04-executive-overview.png)

Bản tin điều hành có:

- tiêu đề;
- As of date;
- trạng thái Published;
- headline;
- Key changes;
- Key risks;
- Decisions needed;
- Actions to take.

### 5.1. Key changes

Hiển thị actual, target và variance.

Ví dụ:

- tiền thu vượt kế hoạch;
- công nợ quá hạn vượt ngưỡng;
- chi phí dự án vượt kế hoạch.

### 5.2. Key risks

Hiển thị:

- mô tả rủi ro;
- mức High/Medium/Low;
- responsible team.

Người có quyền có thể chọn **Create risk review**.

### 5.3. Decisions needed

Liệt kê quyết định cần phê duyệt hoặc xác nhận.

Người có quyền có thể chọn **Create decision action**.

### 5.4. Actions to take

Mỗi action hiển thị:

- title;
- status;
- description;
- owner;
- priority;
- due date;
- resolution summary khi đã hoàn tất.

Bộ lọc trạng thái:

- All;
- Open;
- In progress;
- Blocked;
- Resolved;
- Cancelled.

---

## 6. Danh sách cơ hội đầu tư

Chọn **Danh sách cơ hội đầu tư**.

![Danh sách cơ hội đầu tư](./images-vi/05-investment-pipeline.png)

Bảng có:

- Opportunity;
- Legal Entity;
- Project Status;
- Verification;
- Asking Price;
- Responsible Team;
- số Investment scenarios;
- số Investment reports.

Nhấn tên cơ hội hoặc nút mắt để xem chi tiết.

### 6.1. Opportunity Analysis

![Modal Opportunity Analysis](./images-vi/19-opportunity-analysis-modal.png)

Modal hiển thị:

- tên và mã cơ hội;
- trạng thái;
- verification;
- address;
- asking price;
- land area;
- legal entity;
- responsible team.

Các tab:

- Investment scenarios;
- Investment reports;
- Map.

### 6.2. Investment scenarios

Màu scenario:

- **Base:** xanh dương;
- **Downside:** đỏ;
- **Upside:** xanh lá.

Scenario có thể chứa:

- Exit Value;
- Asking Price;
- Finance Rate;
- Holding Years;
- Development Cost;
- Estimated Margin Pct;
- Estimated Total Cost;
- Estimated Nominal Margin;
- Indicative Price Ceiling.

Các kết quả chỉ là mô phỏng, không thay định giá chuyên nghiệp hoặc quyết định
đầu tư cuối cùng.

### 6.3. Investment reports

Report có thể gồm:

- quality summary;
- source snapshot;
- citations;
- reviewer;
- generated date;
- status;
- version.

Kiểm tra citation và source snapshot trước khi dùng.

### 6.4. Map

Tab Map hiển thị vị trí cơ hội bằng bản đồ.
Nếu không tải, kiểm tra address/coordinates và mạng.

---

## 7. Hiệu suất dự án và bán hàng

Chọn **Hiệu suất dự án & bán hàng**.

![Hiệu suất dự án và bán hàng](./images-vi/06-project-sales-performance.png)

Trang có:

- Active projects;
- Total units;
- Available units;
- Units in sales pipeline;
- Sell-through rate;
- Unit sales funnel;
- Portfolio sales ranking;
- Priority actions.

### 7.1. Chọn dự án

Chọn project trong dropdown để cập nhật snapshot, tồn kho và KPI.

### 7.2. Unit sales position

Trạng thái gồm:

- Available;
- Reserved;
- Contracted;
- Sold;
- On hold;
- Failed.

Nếu tổng trạng thái không khớp Unit Inventory, mở trang tồn kho để kiểm tra từng căn.

### 7.3. Sales actions

Priority actions có thể gồm:

- Activate a focused sales campaign;
- Review units on hold;
- Follow up reserved units;
- Coordinate handover;
- Review sold units;
- Resolve KPI quality issues;
- View customer profiles;
- Compare with land/investment opportunities.

### 7.4. Portfolio sales ranking

Bảng xếp hạng so sánh:

- total units;
- available;
- units in sales pipeline;
- sell-through rate;
- inventory status.

Không đánh giá dự án chỉ bằng một KPI.

---

## 8. Dự án và tồn kho căn

### 8.1. Projects & Inventory

Chọn **Dự án & tồn kho**.

![Dự án và tồn kho](./images-vi/07-projects-inventory.png)

Quản lý:

- project code;
- project name;
- location;
- project status;
- sales approval status;
- legal entity;
- unit summary.

### 8.2. Unit Inventory

Chọn **Tồn kho căn**.

![Tồn kho căn](./images-vi/08-unit-inventory.png)

Mỗi căn có thể có:

- project;
- unit code;
- unit type;
- bedrooms;
- net/gross area;
- list price;
- inventory status;
- price version;
- sales/hold history.

Khi cập nhật:

1. Kiểm tra project.
2. Kiểm tra unit code.
3. Kiểm tra type và bedrooms.
4. Kiểm tra giá và price version.
5. Chọn inventory status hợp lệ.
6. Lưu và refresh.

---

## 9. Cơ hội đầu tư và quỹ đất

Chọn **Cơ hội đầu tư/quỹ đất**.

![Cơ hội đầu tư và quỹ đất](./images-vi/09-land-investment-deals.png)

Hồ sơ cơ hội có thể gồm:

- opportunity code;
- name;
- address;
- land area;
- asking price;
- legal entity;
- responsible team;
- status;
- verification;
- scenarios;
- reports.

Nhấn tên hoặc nút mở để xem Opportunity Analysis.

---

## 10. Hồ sơ khách hàng

Chọn **Hồ sơ khách hàng**.

![Hồ sơ khách hàng](./images-vi/10-customer-profiles.png)

Trang hiển thị:

- All profiles;
- Prospective customers;
- Customers;
- Other profiles.

### 10.1. Lọc hồ sơ

Tìm theo:

- name;
- email;
- phone;
- profile ID.

Lọc theo:

- profile type;
- profile status;
- project.

Profile type gồm:

- Lead;
- Customer;
- Partner;
- Employee;
- Anonymous.

### 10.2. Chi tiết hồ sơ

Mở hồ sơ để xem:

- budget;
- bedroom preference;
- linked project;
- transaction/lead stage;
- recent activity.

Không chia sẻ PII ngoài phạm vi được cấp.

---

## 11. Khảo sát

Chọn **Khảo sát**.

![Màn hình khảo sát](./images-vi/11-surveys.png)

Khảo sát có thể thu thập:

- nhu cầu nhà ở;
- ngân sách;
- loại căn;
- phản hồi sau tham quan;
- phản hồi đối tác;
- đánh giá dịch vụ nội bộ.

Quy trình:

1. Chọn khảo sát.
2. Kiểm tra status và version.
3. Kiểm tra Markdown/schema.
4. Public/QR nếu được phép.
5. Theo dõi response.
6. Đối chiếu với profile hoặc lead.

Không sửa response đã gửi.

---

## 12. Business KPIs

Chọn **Business KPIs**.

![Business KPIs](./images-vi/12-business-kpis.png)

Mỗi KPI có thể có:

- metric code;
- metric name;
- actual;
- target;
- variance;
- unit;
- currency;
- as-of date;
- snapshot version;
- data status;
- quality status.

Trạng thái:

- Fresh;
- Stale;
- Partial;
- Conflict;
- Failed.

Kiểm tra source snapshot trước khi ra quyết định.

---

## 13. Legal Entities

Chọn **Legal Entities**.

![Legal Entities](./images-vi/13-legal-entities.png)

Trang quản lý:

- legal entity code;
- legal name;
- status;
- parent/subsidiary;
- projects;
- opportunities;
- responsibility scope.

Không thay đổi quan hệ pháp nhân khi chưa có tài liệu xác nhận.

---

## 14. Knowledge Sources

Chọn **Knowledge Sources**.

![Knowledge Sources](./images-vi/14-knowledge-sources.png)

Knowledge Sources cung cấp tài liệu cho LEO AI và public knowledge.

Các tác vụ:

- Upload document;
- Add source;
- Extract content;
- Create search vectors;
- Ready for search;
- Ask LEO;
- View processing jobs.

Quy trình:

1. Tạo hoặc upload source.
2. Kiểm tra audience và approval.
3. Submit for review nếu cần.
4. Chờ extraction/indexing.
5. Kiểm tra Ready for search.
6. Thử hỏi bằng LEO.

Không công khai tài liệu PII, bí mật thương mại hoặc chưa duyệt.

---

## 15. Processing & Indexing Jobs

Chọn **Processing & Indexing Jobs**.

![Processing & Indexing Jobs](./images-vi/15-processing-indexing-jobs.png)

Trang hiển thị:

- work type;
- resource type;
- resource ID;
- external run ID;
- status;
- progress;
- start/completion time.

Nếu job Pending/Processing/Failed:

1. Refresh.
2. Kiểm tra external run ID.
3. Kiểm tra source.
4. Kiểm tra Dagster/system log.

Không upload trùng source khi job cũ đang chạy.

---

## 16. Activity & Audit

Chọn **Activity & Audit**.

![Activity & Audit](./images-vi/16-activity-audit.png)

Trang ghi:

- actor;
- action;
- entity type;
- entity ID;
- request ID;
- work run;
- before/after hashes;
- detail;
- occurred-at time.

Sử dụng để truy vết:

- governance transition;
- management action;
- knowledge source;
- user/permission;
- work run.

---

## 17. Role Permissions

Chọn **Role Permissions** nếu được cấp quyền.

![Role Permissions](./images-vi/17-role-permissions.png)

Trang hiển thị role và permission:

- view;
- manage;
- tenant scope;
- scoped role access.

Chỉ người có thẩm quyền mới thay đổi role permissions.

---

## 18. User Management

Chọn **User Management**.

![User Management](./images-vi/18-user-management.png)

Trang quản lý:

- username;
- display name;
- role;
- status;
- tenant;
- custom permissions.

Tạo user:

1. Chọn Add user.
2. Nhập tenant, username, display name.
3. Nhập password.
4. Chọn role.
5. Lưu.
6. Kiểm tra đăng nhập và menu.

Không gửi password qua kênh không bảo mật.

---

## 19. Trang tri thức công khai

URL:

```text
https://leobot.example.com/knowledge/{public_slug}?tenant={tenant}
```

Ví dụ:

```text
https://leobot.example.com/knowledge/public-project-01?tenant=enterprise_demo
```

### 19.1. Màn hình desktop

![Trang tri thức công khai desktop](./images-vi/21-public-knowledge-desktop.png)

Trang gồm:

- tên tài liệu;
- verified-document status;
- 5W1H prompt chips;
- chat history;
- Evidence Sources;
- composer;
- language selector;
- New conversation.

### 19.2. Chat và evidence

![Chat công khai và evidence](./images-vi/22-public-knowledge-chat.png)

Cách dùng:

1. Nhập câu hỏi.
2. Chọn gửi.
3. Đọc câu trả lời.
4. Mở Evidence Sources.

Prompt 5W1H:

- What/Là gì;
- Who/Liên quan ai;
- When/Khi nào;
- Where/Ở đâu;
- Why/Tại sao;
- How/Bằng cách nào.

### 19.3. Mobile

![Trang công khai trên mobile](./images-vi/23-public-knowledge-mobile.png)

Trên mobile:

- chat là nội dung chính;
- chỉ vùng tin nhắn cuộn;
- composer ở dưới;
- prompt dễ chạm;
- nút refresh nổi bật;
- nhấn logo LEO để reload trang hiện tại.

Trang công khai chỉ dùng tài liệu Public/Approved/Effective.

---

## 20. Hành động quản lý

Hành động quản lý liên kết rủi ro hoặc quyết định điều hành với công việc cần làm.

![Modal tạo management action](./images-vi/20-management-action-modal.png)

### 20.1. Tạo action

Trong Executive Overview:

1. Chọn Create risk review hoặc Create decision action.
2. Nhập title và description.
3. Chọn owner và owner unit.
4. Chọn priority.
5. Chọn due date.
6. Chọn Create management action.

### 20.2. Trạng thái

- Open;
- Assigned;
- In progress;
- Blocked;
- Resolved;
- Cancelled.

Luồng chuẩn:

```text
Open → Assigned → In progress → Resolved
                         ↘
                          Blocked → In progress
                         ↘
                          Cancelled
```

### 20.3. Chỉnh sửa

Nút **Edit** cho phép sửa:

- title;
- description;
- owner;
- owner unit;
- priority;
- due date.

### 20.4. Resolve

Chọn Resolve, nhập Resolution summary và xác nhận.
Hệ thống lưu resolved_at và resolution.

### 20.5. Cancel

Chọn Cancel chỉ khi action không còn hiệu lực.
Cancel vẫn được giữ cho mục đích audit.

### 20.6. Bộ lọc

- All;
- Open;
- In progress;
- Blocked;
- Resolved;
- Cancelled.

---

## 21. Checklist cho CEO

Trước cuộc họp điều hành:

- [ ] Mở Dashboard.
- [ ] Kiểm tra tổng quan.
- [ ] Mở Executive Overview.
- [ ] Rà soát Key changes.
- [ ] Rà soát Key risks.
- [ ] Rà soát Decisions needed.
- [ ] Gán owner và due date.
- [ ] Mở Investment Pipeline.
- [ ] So sánh Base/Downside/Upside.
- [ ] Mở Project & Sales Performance.
- [ ] Kiểm tra tồn kho và sell-through.
- [ ] Kiểm tra Knowledge Sources.
- [ ] Kiểm tra source/evidence.
- [ ] Kiểm tra Activity & Audit.

---

## 22. Xử lý sự cố

| Tình huống | Cách xử lý |
|---|---|
| Không thấy menu | Kiểm tra role, view/manage permission và đăng nhập lại |
| Không mở modal | Đóng modal hiện tại, refresh và kiểm tra quyền |
| Không tạo action | Kiểm tra title và quyền executive-brief/manage |
| Resolve bị từ chối | Nhập Resolution summary |
| Không đổi trạng thái | Kiểm tra luồng trạng thái hợp lệ |
| Không thấy public source | Kiểm tra slug, tenant, approval và effective date |
| KPI sai | Kiểm tra source snapshot, quality status và snapshot version |
| Job không hoàn tất | Kiểm tra work run và external run ID |
| Không có profile | Kiểm tra filter profile type/status |
| Phiên đăng nhập hết hạn | Đăng nhập lại, không chia sẻ session ID |
| AI thiếu evidence | Thu hẹp source và nêu tên dự án/thời gian |
| Map không tải | Kiểm tra coordinates/address và mạng |
| Câu trả lời công khai sai | Kiểm tra source approved/effective và embedding |
