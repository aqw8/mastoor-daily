# mastoor-daily

مقطع يومي لتطبيق **مسطور: القرآن الكريم** ([App Store](https://apps.apple.com/app/id6831230256)).

- `scripts/make_video.py` يبني مقطع اليوم (1080×1920، 30 إطار) من `config.json`: مقطع آيات من قائمة مختارة، وقارئ مختلف كل يوم، ونوع يتناوب بين تلاوة / تلاوة مع التفسير الميسر / تلاوة مع ميزة من التطبيق.
- `.github/workflows/daily-clip.yml` يشغّله كل يوم 15:15 بتوقيت الرياض وينشر الناتج على فرع `media`
  (`videos/today.json` فيه الرابط والوصف).
- النشر عبر Zernio من نفس سير العمل: تيك توك 16:45 (`scripts/post_tiktok.py`)، وإنستغرام (`scripts/post_instagram.py`):
  منشور الصورة 11:00 وبعده الستوري بدقيقة، والريل 17:00 (يظهر في الفيد). نتيجة كل نشر في سجل على فرع `media`
  أول سطر فيه `result: <الحالة>`: `tiktok-<التاريخ>.log` و `instagram-<التاريخ>.log` و `instagram-post-<التاريخ>.log`.
- لإعادة نشر إنستغرام لليوم فقط دون إعادة البناء: شغّل `daily-clip` يدوياً مع `instagram_catchup` = `reel` أو `post` أو `all`
  (ما سبق نشره بنجاح حسب السجلات لا يُنشر مرة ثانية).

تجربة محلية دون إنترنت: `python scripts/make_video.py out --date 2026-12-08 --offline-test`

## المصادر والتراخيص

- نص القرآن: [Tanzil](https://tanzil.net) — Uthmani، منقول حرفياً دون تعديل (CC BY 3.0)، عبر
  [quran-json](https://github.com/risan/quran-json).
- التلاوات: [EveryAyah](https://everyayah.com) (تُجلب وقت البناء ولا تُحفظ في المستودع).
- التفسير الميسر: [alquran.cloud](https://alquran.cloud) (`ar.muyassar`).
- الخطوط: Amiri Quran و Tajawal (SIL Open Font License، ملفاتها في `fonts/`).
