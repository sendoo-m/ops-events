# Ops Events

نظام تشغيل الفعاليات لفريق On-Ground: التقارير اليومية للحجوزات والحضور (لكل مشروع ولكل عرض)، وتسجيل المشاكل وتكراراتها لكل زائر، ولوحة إحصائيات، وتقارير Excel/PDF، وصلاحيات بالأدوار.

On-ground event operations system: daily booking & check-in reports (per project and per show), issue tracking with per-visitor occurrences, dashboards, Excel/PDF reports, and role-based permissions.

**Stack:** Python 3.12+ · Django 5.2 LTS · HTMX · Alpine.js · Bootstrap 5.3 (RTL) · Apache ECharts · WeasyPrint (optional)

## الوثائق
- [المتطلبات](docs/01-PRD.md)
- [التصميم التقني](docs/02-ARCHITECTURE.md)
- [خطة التنفيذ](docs/03-ROADMAP.md)
- [القرارات](docs/04-DECISIONS.md)

## التشغيل محلياً (Windows)
```powershell
git clone https://github.com/sendoo-m/ops-events.git
cd ops-events
py -3.13 -m venv .venv
.venv\Scripts\activate
pip install -r requirements-dev.txt
copy .env.example .env
python manage.py migrate
python manage.py setup_initial_data
python manage.py seed_demo
python manage.py runserver
```
افتح http://127.0.0.1:8000. على Linux/macOS: `source .venv/bin/activate` و`cp` بدل `copy`.

**حسابات التجربة** (من `seed_demo`، كلمة المرور `Demo@2026!`):

| المستخدم | الدور |
|---|---|
| `admin` | مدير النظام (superuser) |
| `ops` | مدير التشغيل: يشوف كل المشاريع، يعدّل ويعتمد، يصدّر |
| `pm1` / `pm2` | مدير مشروع: يسجل الأرقام والمشاكل لمشاريعه فقط |
| `sup1` | مشرف: يسجل المشاكل |
| `viewer` | مشاهد: لوحة الإحصائيات والتقارير |

> `seed_demo` بيرفض يشتغل لو `DEBUG=False`. متشغلوش على الإنتاج.

### الترجمة
النصوص في الكود بالإنجليزي، والعربي (اللغة الافتراضية) في `locale/ar/LC_MESSAGES/django.po`.
على Windows محتاج gettext ([gettext for Windows](https://mlocati.github.io/articles/gettext-iconv-windows.html)).
```bash
python manage.py makemessages -l ar --ignore=.venv
python manage.py compilemessages --ignore=.venv
```

### الاختبارات والتنسيق
```bash
pytest
ruff format . && ruff check .
```

### PDF
تصدير PDF بيستخدم WeasyPrint لو موجود (`pip install -r requirements-pdf.txt`)، وإلا بيفتح صفحة طباعة جاهزة (Print → Save as PDF).
على Windows، WeasyPrint محتاج GTK؛ صفحة الطباعة كافية للتطوير.

## النشر على PythonAnywhere (الخطة المجانية)
1. **Bash console**:
   ```bash
   git clone https://github.com/sendoo-m/ops-events.git
   cd ops-events
   python3.13 -m venv .venv && source .venv/bin/activate
   pip install -r requirements.txt mysqlclient
   ```
2. **Databases** ← اعمل MySQL database (مثلاً `yourname$opsevents`) وحدد كلمة سر.
3. اعمل ملف `.env` في `~/ops-events` (مش بيترفع على GitHub):
   ```ini
   DJANGO_SETTINGS_MODULE=config.settings.prod
   SECRET_KEY=<مفتاح عشوائي طويل>
   DEBUG=False
   ALLOWED_HOSTS=yourname.pythonanywhere.com
   CSRF_TRUSTED_ORIGINS=https://yourname.pythonanywhere.com
   DATABASE_URL=mysql://yourname:<password>@yourname.mysql.pythonanywhere-services.com/yourname$opsevents
   ```
   لتوليد المفتاح: `python -c "import secrets; print(secrets.token_urlsafe(50))"`
4. ```bash
   python manage.py migrate
   python manage.py collectstatic --noinput
   python manage.py compilemessages --ignore=.venv
   python manage.py setup_initial_data
   python manage.py createsuperuser
   ```
5. **Web** ← Add a new web app ← Manual configuration ← Python 3.13.
   - Virtualenv: `/home/yourname/ops-events/.venv`
   - WSGI file: امسح المحتوى وحط:
     ```python
     import os, sys
     path = "/home/yourname/ops-events"
     if path not in sys.path:
         sys.path.insert(0, path)
     os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.prod")
     from django.core.wsgi import get_wsgi_application
     application = get_wsgi_application()
     ```
   - Static files: URL `/static/` ← `/home/yourname/ops-events/staticfiles`، وURL `/media/` ← `/home/yourname/ops-events/media`
   - فعّل **Force HTTPS** واضغط **Reload**.
6. التحديث بعد كده: `git pull && pip install -r requirements.txt && python manage.py migrate && python manage.py collectstatic --noinput && python manage.py compilemessages --ignore=.venv` ثم Reload.

**قيود الخطة المجانية**: مفيش Celery/WebSockets (الإشعارات بـ polling كل 60 ثانية)، والإيميل الخارجي محدود (SMTP لـ Gmail بس)، والتطبيق محتاج تجديد كل 3 شهور من لوحة PythonAnywhere. الإنترنت الخارجي متقيد بـ allowlist، وده سبب إن كل ملفات CSS/JS والخطوط محفوظة جوه `static/vendor`.
