# Agent Workspace Kit

این مخزن یک کیت قابل‌حمل برای آماده‌سازی دستورالعمل‌ها، مهارت‌ها و قالب‌های عامل‌های توسعهٔ هوش مصنوعی در پروژه‌های جدید یا موجود است.

**وضعیت:** MVP: phases 1-6b complete; see docs/maintenance.md

## پوشه‌ها

- `catalog/` — فهرست مهارت‌ها و منابع کیت.
- `profiles/` — ترکیب‌های مهارتی برای انواع پروژه.
- `skills/` — مهارت‌های قابل استفادهٔ مجدد.
- `adapters/` — سازگاری با ابزارها و harnessهای مختلف.
- `templates/` — قالب فایل‌های پروژه.
- `scripts/` — ابزارهای محلی کیت.
- `docs/` — مستندات تکمیلی.

این کیت یک مخزن Git مستقل است و به بستهٔ ثالث نیاز ندارد؛ فقط Python نسخهٔ ۳٫۱۰ یا بالاتر لازم است.

## استفاده

برای آماده‌کردن یک پروژه (جدید یا موجود) ابتدا فقط‌خواندنی بررسی کن، سپس با `--confirm` اعمال کن:

    python scripts/bootstrap.py doctor
    python scripts/bootstrap.py plan --target <project-path> --profile core --agent all
    python scripts/bootstrap.py apply --target <project-path> --profile core --agent all --confirm
    python scripts/bootstrap.py rollback --target <project-path> --confirm

مقدار `--agent` می‌تواند `claude-code`، `codex`، `vscode-copilot`، فهرستی از آن‌ها با کاما، یا `all` باشد. فایل‌های موجود کاربر هرگز بازنویسی نمی‌شوند؛ در تعارض، خروجی با کد `2` تمام می‌شود. مسیرهای کشف در هر harness هنوز با نشست زنده تأیید نشده‌اند.
