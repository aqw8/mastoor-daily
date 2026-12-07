# mastoor-daily

مقطع يومي لتطبيق **مسطور: القرآن الكريم** ([App Store](https://apps.apple.com/app/id6831230256)).

- `scripts/make_video.py` يبني مقطع اليوم (1080×1920، 30 إطار) من `config.json`: مقطع آيات من قائمة مختارة، وقارئ مختلف كل يوم، ونوع يتناوب بين تلاوة / تلاوة مع التفسير الميسر / تلاوة مع ميزة من التطبيق.
- `.github/workflows/daily-clip.yml` يشغّله كل يوم 15:15 بتوقيت الرياض وينشر الناتج على فرع `media`
  (`videos/today.json` فيه الرابط والوصف).
- النشر على انستقرام وتيك توك يتم عبر Windsor.ai بمهمة مجدولة في Claude الساعة 17:00.

تجربة محلية دون إنترنت: `python scripts/make_video.py out --date 2026-12-08 --offline-test`

## المصادر والتراخيص

- نص القرآن: [Tanzil](https://tanzil.net) — Uthmani، منقول حرفياً دون تعديل (CC BY 3.0)، عبر
  [quran-json](https://github.com/risan/quran-json).
- التلاوات: [EveryAyah](https://everyayah.com) (تُجلب وقت البناء ولا تُحفظ في المستودع).
- التفسير الميسر: [alquran.cloud](https://alquran.cloud) (`ar.muyassar`).
- الخطوط: Amiri Quran و Tajawal (SIL Open Font License، ملفاتها في `fonts/`).
