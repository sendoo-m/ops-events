# التصميم التقني — Ops Events

## 1. التقنيات المختارة
| الطبقة | الاختيار | السبب |
|---|---|---|
| اللغة/الإطار | **Python 3.12+ + Django 5.2 LTS** | نسخة دعم طويل (لحد 2028)، والمكتبات كلها متوافقة معاها |
| الواجهة | **Django Templates + HTMX + Bootstrap 5.3 (RTL)** | Bootstrap 5.3 فيه RTL جاهز ووضع غامق مدمج (`data-bs-theme`) |
| تفاعلات صغيرة | **Alpine.js** (اقتراح) | لحاجات زي القوائم والمودال بدون JavaScript كتير، وبيشتغل كويس مع HTMX |
| الرسوم البيانية | **Apache ECharts** (اقتراح بدل Chart.js) | أشكال أكتر (خريطة حرارية، gauge)، دعم RTL، وثيمات فاتح/غامق جاهزة |
| الخطوط | **IBM Plex Sans Arabic** | بيدعم العربي والإنجليزي بشكل متناسق |
| الأيقونات | **Bootstrap Icons** | |
| قاعدة البيانات | SQLite للتطوير ← **MySQL** على PythonAnywhere | MySQL متاح مجاناً هناك |
| Excel | **openpyxl** | دعم RTL وتنسيق كامل |
| PDF | **WeasyPrint** (والبديل xhtml2pdf) | أفضل دعم لتشكيل الحروف العربية. لازم نتأكد إنه شغال على PythonAnywhere في المرحلة 0 |
| الاستضافة | **PythonAnywhere (مجاني في البداية)** | |

### مكتبات Django
| المكتبة | الاستخدام |
|---|---|
| `django-hijack` | الدخول بحساب مستخدم آخر (Login as) |
| `django-filter` | الفلاتر في القوائم والتقارير |
| `django-htmx` | تسهيل التعامل مع HTMX |
| `django-auditlog` | سجل العمليات |
| `django-axes` | قفل الحساب بعد محاولات دخول فاشلة |
| `django-environ` | قراءة الإعدادات السرية من `.env` |
| `whitenoise` | تقديم الملفات الثابتة |
| `pytest-django` + `factory-boy` | الاختبارات |
| `ruff` | تنسيق وفحص الكود |

## 2. قيود الاستضافة المجانية على PythonAnywhere (لازم نصمم حواليها)
- **مفيش WebSockets ولا Celery/Redis** ← الإشعارات بتتحدث بـ HTMX polling كل 60 ثانية.
- مساحة تخزين محدودة ← الصور المرفقة بتتصغر قبل الحفظ.
- الاتصال بالإنترنت الخارجي مقيّد بقائمة مواقع مسموحة ← إرسال الإيميل ممكن ميشتغلش، فالإشعارات داخل النظام أساساً.
- التطبيق المجاني محتاج تجديد يدوي من لوحة PythonAnywhere كل فترة.
- نطاق `username.pythonanywhere.com`. النطاق الخاص محتاج خطة مدفوعة.

> الكود هيتكتب بحيث النقل لخطة مدفوعة أو لسيرفر تاني ميحتاجش تعديل، بس تغيير الإعدادات.

## 3. هيكل المشروع
```
ops-events/
├── config/                 # إعدادات Django (base / dev / prod)
├── apps/
│   ├── core/               # الإعدادات العامة، الثيم، الـ layout، الـ pagination، الرسائل
│   ├── accounts/           # المستخدمين، المجموعات، مصفوفة الصلاحيات، Login as
│   ├── catalog/            # المواسم، الأقسام، المشاريع، فرق العمل
│   ├── operations/         # التقارير اليومية
│   ├── issues/             # المشاكل وتصنيفاتها والقوالب
│   ├── dashboard/          # الإحصائيات والرسوم البيانية
│   ├── reports/            # التقارير والتصدير Excel/PDF
│   └── notifications/      # الإشعارات
├── templates/              # القوالب العامة + partials
├── static/                 # CSS / JS / صور
├── locale/                 # ملفات الترجمة (ar / en)
├── docs/                   # الوثائق
└── tests/
```

## 4. نموذج البيانات (ERD)
> محدّث حسب القرارات في `04-DECISIONS.md` (الأعداد والأوقات ثابتة على المشروع، تقرير لكل عرض، كل زائر متأثر = تكرار).

```mermaid
erDiagram
    Season ||--o{ Project : contains
    Category ||--o{ Project : classifies
    Project ||--o{ ProjectMember : has
    User ||--o{ ProjectMember : assigned
    Project ||--o{ Venue : has
    Venue ||--o{ Show : hosts
    Project ||--o{ Show : schedules
    Project ||--o{ AttendanceReport : has
    Show |o--o| AttendanceReport : "one per show"
    Project ||--o{ Issue : has
    Show |o--o{ Issue : "optional"
    IssueType ||--o{ IssueCategory : groups
    IssueCategory ||--o{ Issue : classifies
    Issue ||--o{ IssueOccurrence : "each affected visitor"
    User ||--o{ Notification : receives
```

### الجداول الأساسية
**Season (الموسم)**: `name_ar, name_en, start_date, end_date, is_active`

**Category (التصنيف)**: `name_ar, name_en, code (zones/popup/concerts/plays/experiences), icon, color, has_shows, order, is_active`
← `has_shows` معناه إن المشروع ده بيتسجل حضوره لكل عرض لوحده (حفلات/مسرحيات).

**Project (المشروع)**: `season, category, name_ar/en, location_ar/en, start_date, end_date, status, notes`
+ **أعداد ثابتة طول مدة المشروع** (قرار Q1): `managers_count, supervisors_count, organizers_count, scanners_count`
+ **أوقات ثابتة**: `gates_open_time, gates_close_time, staff_in_time, staff_out_time`
+ صلاحية مخصصة: `view_all_projects`

**ProjectMember (فريق المشروع)**: `project, user, role (manager/supervisor/organizer/viewer)` ← بيحدد مين يشوف أنهي مشروع

**Venue (المسرح)**: `project, name_ar/en, capacity` ← مثال: مسرح محمد عبده داخل بوليفارد سيتي

**Show (العرض)**: `project, venue, category, title_ar/en, date, start_time, end_time, is_cancelled`

**AttendanceReport (تقرير الحضور)**: `project, show (اختياري), date, bookings_total, checked_in_total, notes,
status (submitted/approved), submitted_by, approved_by, approved_at`
- قيد في قاعدة البيانات: `checked_in_total <= bookings_total` (قرار Q2: الحجز أونلاين فقط).
- تقرير واحد لكل (مشروع، يوم) لو مفيش عرض، وتقرير واحد لكل عرض (قرار Q4).
- لو المشروع عنده عروض في اليوم ده، الفورم بيجبر اختيار العرض.
- مدير المشروع يقدر **يضيف بس**؛ التعديل لصلاحية `change_attendancereport` (مدير التشغيل) فقط (قرار Q3). صلاحية `approve_attendancereport` للاعتماد.
- خصائص محسوبة: `attendance_rate`, `no_show`

**IssueType (نوع المشكلة)**: `app_user` (التطبيق والمستخدمين) / `event` (الفعالية) — قابل للإضافة

**IssueCategory (تصنيف المشكلة)**: `issue_type, name_ar/en, suggested_solution_ar/en, default_severity, is_active`

**Issue (المشكلة)**: `project, show (اختياري), category, title, description, severity, status, occurred_at,
attachment (صورة), reported_by, assigned_to, resolution, resolved_at, resolved_by` + صلاحية `view_visitor_pii`

**IssueOccurrence (تكرار المشكلة)**: `issue, occurred_at, visitor_name, visitor_email, visitor_phone, booking_reference, notes, recorded_by`
← كل زائر متأثر صف لوحده (قرار Q5). "40 زائر عندهم مشكلة Apple ID" = مشكلة واحدة + 40 تكرار.
بيانات الزائر بتظهر بس لصاحب `view_visitor_pii`، ومتخفية في سجل التدقيق.

**Notification**: `recipient, title, body, url, level, is_read, created_at` (بيتعرض بـ HTMX polling كل 60 ثانية)

**SiteSettings (صف واحد)**: `site_name_ar/en, organization, logo_light, logo_dark, favicon, primary_color, report_footer`

**User**: موديل مخصص (`AbstractUser`) + `phone, job_title, avatar, preferred_language, preferred_theme`

**RoleProfile**: بيانات إضافية للـ Group (اسم عربي/إنجليزي، وصف، لون)

## 5. نظام الصلاحيات
طبقتين:
1. **ماذا يستطيع أن يفعل** ← صلاحيات Django + Groups (الأدوار). كل موديل ليه `view/add/change/delete`،
   وصلاحيات مخصصة: `approve_attendancereport`, `export_reports`, `view_visitor_pii`, `change_sitesettings`, `hijack_user`, `view_all_projects`.
2. **على أي بيانات** ← نطاق المشروع: اللي عنده `view_all_projects` يشوف كل حاجة، وغيره يشوف المشاريع
   اللي هو عضو فيها في `ProjectMember` فقط. النطاق ده متطبق مركزياً في `QuerySet` (مش في كل view لوحده) عشان ميحصلش تسريب بيانات.

**شاشة مصفوفة الصلاحيات**: الصفوف = الصلاحيات مجمعة حسب الوحدة، والأعمدة = المجموعات، والخلايا = checkbox
بيتحفظ فوراً بـ HTMX.

## 6. الواجهة والتصميم
- **Mobile-first**: قائمة سفلية على الموبايل، وقائمة جانبية قابلة للطي على الكمبيوتر.
- **الثيم**: متغيرات CSS فوق Bootstrap. الوضع الغامق بخلفيات رمادية مزرقة (مش أسود صريح) وتباين AA.
  الاختيار بيتحفظ للمستخدم ويتطبق قبل تحميل الصفحة (من غير وميض).
- **RTL/LTR**: تحميل `bootstrap.rtl.min.css` حسب اللغة، واستخدام خصائص CSS المنطقية (`margin-inline-start`).
- **مكونات موحدة**: Toast للرسائل، Pagination، جداول متجاوبة، حالات فاضية (Empty states)، Skeleton loaders، مودال تأكيد الحذف.

## 7. الأمان
- الأسرار في `.env` فقط، ومش بتترفع على GitHub (**المستودع عام!**).
- `DEBUG=False` في الإنتاج، و`ALLOWED_HOSTS` محدد، وكوكيز آمنة، وHSTS.
- django-axes ضد تخمين كلمة المرور.
- Login as متاح لصلاحية محددة فقط ومُسجل في سجل العمليات، ومينفعش تدخل بحساب Super Admin.
- رفع الملفات: صور فقط، حجم أقصى، وأسماء عشوائية.
