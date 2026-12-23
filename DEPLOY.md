# نشر Unstuck للناس — Cloudflare + Backend

المشروع جزئين، وكل جزء له مكانه الصح:

| الجزء | فين | ليه |
|---|---|---|
| الواجهة React/Vite | **Cloudflare Pages** | ملفات ثابتة، سريعة ومجانية لعدد كبير |
| الباك إند FastAPI + Scrapy | **Render** (أو أي Docker host) | بايثون وكواشط ما بيشتغلوش على Workers |
| قاعدة البيانات | Supabase/Postgres | زي ما هي، بمتغيرات بيئة |
| n8n (اختياري) | أي host أو محلي | الورك فلو بينادي الباك إند، مش العكس |

الواجهة في الإنتاج بتكلم `/api` على نفس دومين Pages، وملف `public/_worker.js`
بيحوّل الطلبات لعنوان الباك إند اللي في متغير `BACKEND_URL`، فمفيش مشاكل CORS
ومفيش localhost عند المستخدمين.

## الخطوات
1. **الباك إند على Render:** ارفع المشروع على GitHub (من غير `.env`)، وفي Render اختر
   New > Blueprint واشّر على `render.yaml`، أو New > Web Service > Docker.
   املأ متغيرات البيئة (Supabase وSMTP ومفاتيح AI) في لوحة Render نفسها، مش في الكود.
   `ADMIN_API_TOKEN` هيتولد تلقائيًا في الـ Blueprint — انسخه من لوحة Render عشان
   تستخدمه في صفحة Admin وعشان n8n ينادي `/api/scrape` بيه في هيدر `X-Admin-Token`.
2. **الواجهة على Cloudflare Pages:** المشروع `unstuck` على Pages، والبناء `npm run build`
   والمخرجات `dist`. بعد ما الباك إند يطلع، حط في Pages > Settings > Variables:
   `BACKEND_URL=https://unstuck-api.onrender.com` (عنوان خدمتك الفعلي).
3. **n8n:** استورد `UNSTUCK-Workflow-v2.json`، وحط `UNSTUCK_API_BASE_URL` بعنوان الباك إند،
   وضيف هيدر `X-Admin-Token` لنود تشغيل الكواشط. لو n8n نفسه مستضاف، حط `N8N_URL` في Pages كمان.
4. جرّب: افتح رابط Pages، سجّل حساب، ارفع CV، وشوف الوظائف والمطابقة والإيميل.

## ملحوظات مهمة
- خطة Render المجانية بتنام بعد خمول، فأول طلب بعد فترة بياخد وقت. للاستخدام الجاد
  رقّي الخطة أو انقل الباك إند لأي VPS/Docker host، والواجهة على Cloudflare زي ما هي.
- الكشط المجدول محتاج الباك إند صاحي وقت التشغيل؛ n8n أو أي cron خارجي ينادي
  `POST /api/scrape` بهيدر الأدمن كل 6 ساعات.
- ما ترفعش `.env` ولا النسخة الاحتياطية القديمة لأي مكان عام.
