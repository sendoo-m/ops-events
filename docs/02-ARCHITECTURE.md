# التصميم التقني — Ops Events

## 1. التقنيات المختارة
| الطبقة | الاختيار | السبب |
|---|---|---|
| اللغة/الإطار | **Python 3.12 + Django 5.2 LTS** | نسخة دعم طويل (لحد 2028)، والمكتبات كلها متوافقة معاها |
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
```mermaid
erDiagram
    Season ||--o{ Project : contains
    Category ||--o{ Project : classifies
    Project ||--o{ ProjectMember : has
    User ||--o{ ProjectMember : assigned
    Project ||--o{ DailyReport : has
    Project ||--o{ Issue : has
    IssueType ||--o{ IssueCategory : groups
    IssueCategory ||--o{ Issue : classifies
    User ||--o{ Issue : reports
    User ||--o{ Notification : receives
```

### الجداول الأساسية
**Season (الموسم)**: `name_ar, name_en, slug, start_date, end_date, is_active, logo`

**Category (القسم)**: `name_ar, name_en, code (zones/popup/concerts/plays/experiences), icon, color, order, is_active`

**Project (المشروع)**: `season, category, name_ar, name_en, location, start_date, end_date, status`
+ القيم الافتراضية: `default_scanners, default_supervisors, default_organizers, default_gates_open, default_gates_close, default_staff_in, default_staff_out`

**ProjectMember (فريق المشروع)**: `project, user, role (manager/supervisor/organizer)` ← بيحدد مين يشوف أنهي مشروع

**DailyReport (التقرير اليومي)**: `project, date (unique مع المشروع), bookings_total, checked_in_total,
scanners_count, supervisors_count, organizers_count, gates_open_at, gates_close_at, staff_in_at, staff_out_at,
notes, status (draft/submitted/approved), submitted_by, submitted_at, approved_by, approved_at`
+ خصائص محسوبة: `attendance_rate`, `no_show`

**IssueType (نوع المشكلة)**: `app_user` (التطبيق والمستخدمين) / `event` (الفعالية) — قابل للإضافة

**IssueCategory (تصنيف المشكلة)**: `issue_type, parent (اختياري), name_ar, name_en, suggested_solution_ar/en, default_severity, is_active`

**Issue (المشكلة)**: `project, category, title, description, severity, status, occurred_at, affected_count,
attachment, reported_by, assigned_to, resolution, resolved_at, resolved_by`

**Notification**: `recipient, verb, target (generic), level, is_read, created_at`

**SiteSettings (صف واحد)**: `site_name_ar/en, logo_light, logo_dark, favicon, default_language, timezone, primary_color`

**User**: موديل مخصص (`AbstractUser`) + `phone, avatar, preferred_language, preferred_theme`

## 5. نظام الصلاحيات
طبقتين:
1. **ماذا يستطيع أن يفعل** ← صلاحيات Django + Groups (الأدوار). كل موديل ليه `view/add/change/delete`،
   وصلاحيات مخصصة: `approve_dailyreport`, `export_reports`, `view_dashboard`, `manage_settings`, `hijack_user`, `view_all_projects`.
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
