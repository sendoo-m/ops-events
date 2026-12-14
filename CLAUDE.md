# Ops Events — تعليمات المشروع لـ Claude

نظام تشغيل ميداني لفريق On-Ground في webook: تقارير يومية (حجوزات/حضور)، تسجيل المشاكل، إحصائيات وتقارير.

## الوثائق (اقرأها قبل أي مرحلة جديدة)
- `docs/01-PRD.md` المتطلبات
- `docs/02-ARCHITECTURE.md` التصميم التقني ونموذج البيانات والصلاحيات
- `docs/03-ROADMAP.md` المراحل ومعايير "تم"
- `docs/04-DECISIONS.md` القرارات والأسئلة المفتوحة. حدّثه مع كل قرار جديد

## التقنيات
Python 3.12+ (التطوير على 3.13)، Django 5.2 LTS، HTMX، Alpine.js، Bootstrap 5.3 (RTL)، Apache ECharts، SQLite (تطوير) / MySQL (إنتاج على PythonAnywhere المجاني).

## قواعد الكود
- كل نص ظاهر للمستخدم بيمر على الترجمة (`gettext_lazy` / `{% translate %}`). العربية هي اللغة الافتراضية.
- الأسماء القابلة للترجمة في الموديلات بحقلين `name_ar` و`name_en` وخاصية `name` بترجع حسب اللغة الحالية.
- نطاق البيانات (المشاريع اللي المستخدم عضو فيها) بيتطبق من `QuerySet.for_user(user)` فقط، ومحدش يكتب فلترة يدوية في الـ views.
- استخدم خصائص CSS المنطقية (`ms-*`/`me-*`، `margin-inline-start`) عشان RTL/LTR.
- كل لون في CSS من المتغيرات (`--ops-*`) عشان الوضع الغامق.
- ممنوع أسرار في الكود. كل الأسرار في `.env`، و`.env` في `.gitignore`. **المستودع عام.**
- الاختبارات بـ `pytest`، والتنسيق بـ `ruff format` و`ruff check`.
- قيود PythonAnywhere المجاني: مفيش Celery/Redis/WebSockets.

## أوامر مهمة
- `python manage.py setup_initial_data` الأدوار والتصنيفات وأنواع المشاكل (آمن للتكرار)
- `python manage.py seed_demo` بيانات تجريبية (DEBUG فقط)
- `pytest` و`ruff format . && ruff check .`
- `python manage.py makemessages -l ar --ignore=.venv` ثم `compilemessages`. النصوص الأصلية بالإنجليزي والترجمة العربية في `locale/ar`.

## هيكل الكود
- CRUD موحد في `apps/core/crud.py` (`OpsListView` وغيرها): أي شاشة قائمة جديدة تبني عليه.
- الرسائل بتتحول لـ Toast، ومع HTMX بتتبعت في header `HX-Trigger: ops:messages`.
- الإحصائيات في `apps/dashboard/stats.py` (بتتجمع في Python عشان MySQL على PythonAnywhere من غير جداول timezone).

## التواصل
صاحب المشروع بيتكلم عربي (لهجة مصرية). الرد يكون بالعربي، والمصطلحات التقنية بالإنجليزي.
