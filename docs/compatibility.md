# سازگاری محیط و بودجهٔ context

این گزارش نتیجهٔ بررسی محلی کیت در Windows را ثبت می‌کند. آزمون‌های `apply` و `rollback` اجرا نشدند؛ بررسی macOS و Linux هم روی این دستگاه ممکن نبود.

## ماتریس محیط

| OS | Python | Git | doctor | plan | apply | rollback | status |
|---|---|---|---|---|---|---|---|
| Windows 10 (this machine; `Microsoft Windows NT 10.0.28000.0`) | 3.13.18 | 2.56.1.windows.1 | pass (exit 0; `claude_cli` warning) | pass (exit 0; دو مقصد `create`، مسیر هدف ایجاد نشد) | not-run (ممنوع در محدودهٔ این فاز) | not-run (ممنوع در محدودهٔ این فاز) | partial؛ فقط `doctor` و `plan` بررسی شدند |
| macOS | not-run | not-run | not-run | not-run | not-run | not-run | not-run (دستگاه در دسترس نبود) |
| Linux | not-run | not-run | not-run | not-run | not-run | not-run | not-run (دستگاه در دسترس نبود) |

فرمان `python --version` به alias فروشگاه Microsoft رسید و Python را پیدا نکرد. برای اجرای `doctor` و `plan` از Python محلی 3.13.18 استفاده شد و `PYTHONDONTWRITEBYTECODE=1` تنظیم بود. مقدار گزارش‌شدهٔ سیستم‌عامل `Microsoft Windows NT 10.0.28000.0` است.

## اندازه‌گیری بودجهٔ context

- `scripts/bootstrap.py`: 412 خط.
- `skills/project-kickoff/SKILL.md`: 3,191 بایت و 51 خط.
- تخمین اندازهٔ context برای مهارت با قاعدهٔ بایت تقسیم بر ۴: 797.75، حدود 798 توکن. این تخمین جایگزین tokenizer واقعی نیست.

## ثبت R8

نسخهٔ Git در این اجرا `2.56.1.windows.1` بود (`git --version`). مورد R8 با ثبت این نسخه در این سند حل شد.
آزمون P: `pass`؛ `doctor` در کپی با کد 1 و خطای mismatch، `apply` در کپی با کد 1 و مقصد خالی، `doctor` واقعی با کد 0 و هش مهارت واقعی برابر مقدار مرجع بود.
Final review: 27/27 defined checks passed (T01-T14, T20-T32; T15-T19 were never defined); leftovers: C:\Users\amirhosein\AppData\Local\Temp\agent-workspace-kit-final-review-T22; C:\Users\amirhosein\AppData\Local\Temp\agent-workspace-kit-final-review-T23; C:\Users\amirhosein\AppData\Local\Temp\agent-workspace-kit-final-review-T24; C:\Users\amirhosein\AppData\Local\Temp\agent-workspace-kit-final-review-T26; C:\Users\amirhosein\AppData\Local\Temp\agent-workspace-kit-final-review-T29; C:\Users\amirhosein\AppData\Local\Temp\agent-workspace-kit-final-review-T30; C:\Users\amirhosein\AppData\Local\Temp\agent-workspace-kit-final-review-T31; C:\Users\amirhosein\AppData\Local\Temp\agent-workspace-kit-final-review-T32.
