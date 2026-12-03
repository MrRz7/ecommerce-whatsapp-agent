# وكيل متجر واتساب | CodeMZ

متجر تجريبي يستقبل رسالة عربية أو إنجليزية، ويستخدم Gemini لاختيار أدوات المتجر، ثم يرسل ردًا واحدًا. يبحث عن المنتجات في FastAPI، ويكتب السلة والطلب وعنوان الشحن في SQLite. عند تأكيد الشراء يخصم الكميات، وعند إلغاء طلب مؤهل يعيدها.

## تشغيل المشروع على Windows

تحتاج Python 3.11، ومفتاح Gemini، وحساب واتساب للتجربة. الخطوات التالية من مجلد المشروع في PowerShell. لتشغيل المحاكي تكفي الخطوات من 1 إلى 3.

### 1. التثبيت

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

افتح `.env` في محرر نصوص وضع مفتاحك في `GEMINI_API_KEY`. إذا كانت لديك نسخة محلية مجهزة بالفعل، احتفظ بملف إعداداتك. مثال الملف العام يحتوي على `GEMINI_MODEL=gemini-2.5-flash` كما ورد في التكليف. رفضت Google هذا الإصدار للمستخدم الجديد أثناء الاختبار برسالة 404. نجحت التجربة الحية باستخدام `GEMINI_MODEL=gemini-3.5-flash-lite` ونفس واجهة `v1beta`. توافر النموذج يعتمد على مشروع Google. [مفاتيح Google AI Studio](https://aistudio.google.com/api-keys)

### 2. قاعدة البيانات والخادم

```powershell
.\.venv\Scripts\python.exe backend/seed_data.py
.\.venv\Scripts\python.exe -m uvicorn main:app --app-dir backend --host 127.0.0.1 --port 8000
```

اترك النافذة مفتوحة. افتح [واجهة المتجر المحلية](http://127.0.0.1:8000/docs) وجرّب `GET /products`. سكربت التدريب ينشئ 3 أقسام و7 منتجات عند أول تشغيل. قاعدة البيانات المحلية في `backend/ecommerce.db`. يحتفظ التشغيل التالي بالطلبات والمخزون. المتجر التدريبي الأصلي بلا مصادقة، لذا أمر التشغيل يربطه بالكمبيوتر المحلي.

### 3. تجربة Gemini من غير هاتف

في نافذة ثانية من نفس المجلد:

```powershell
.\.venv\Scripts\python.exe simulate_chat.py --customer demo-a
```

أرسل الرسالة التالية مرة واحدة:

> شوفلي الكيبورد الميكانيكال والماوس الجيمينج متاحين؟ ضيف واحد من كل نوع للسلة واعمل تشيك أوت لعنوان القاهرة - المعادي.

شاهد استدعاءات البحث والإضافة وإتمام الطلب في الطرفية. اقرأ رقم الطلب من الرد. اسأل عن حالته، ثم جرّب «الغي الطلب رقم …». اختبر اللغة الإنجليزية بجملة `Is the waterproof Bluetooth speaker in stock?`. استخدم `/exit` للخروج. لفتح سلة تجريبية مستقلة، شغّل المحاكي بهوية `--customer demo-b`.

### 4. الربط بواتساب

```powershell
.\.venv\Scripts\python.exe bot.py --demo --pairing-page 18765
```

افتح [صفحة الربط المحلية](http://127.0.0.1:18765/) على الكمبيوتر. من حساب واتساب التجريبي افتح «الأجهزة المرتبطة» ثم «ربط جهاز» وامسح الرمز. عند تعذر المسح استخدم حقل رقم الهاتف في الصفحة بمفتاح البلد، ثم أكمل إدخال كود الربط في واتساب على الموبايل. إذا انتهت مهلة الربط أوقف البوت بـ Ctrl+C وشغّله من جديد. عند نجاح الربط تظهر «تم ربط واتساب». يحفظ Neonize الجلسة محليًا في `whatsapp.sqlite3`.

من **رقم آخر**، ابعت رسالة خاصة للرقم المرتبط. في وضع العرض ابدأها بـ `#demo ` ثم نص الطلب. المجموعات ورسائل الحساب لنفسه مستبعدة. للتشغيل العام على حساب خدمة عملاء مخصص استخدم `.\.venv\Scripts\python.exe bot.py`. يعرض هذا الأمر QR في الطرفية عند أول ربط. يفصل الوكيل ذاكرة المحادثة والسلة حسب هوية المرسل. اترك نافذتي المتجر والبوت مفتوحتين طوال التجربة، وأوقفهما بـ Ctrl+C عند الانتهاء.

## أين تنفذ كل خطوة؟

| الملف | دوره |
| --- | --- |
| `bot.py` | استقبال الرسائل الخاصة من Neonize واختيار جلسة العميل وإرسال الرد |
| `agent.py` | محادثة Gemini لكل رقم، وتنفيذ نتائج استدعاء الأدوات بالترتيب حتى اكتمال الرد |
| `tools.py` | عشر دوال موثقة ومكتوبة بأنواع واضحة تتصل بـ FastAPI عبر HTTP |
| `backend/` | كود المتجر الرسمي، بذر الكتالوج، نماذج SQLAlchemy ونقاط النهاية |
| `simulate_chat.py` | نفس الوكيل في الطرفية بدون ربط واتساب |

| الأداة | نقطة النهاية |
| --- | --- |
| list_categories | GET /categories |
| search_products | GET /products |
| get_product_details | GET /products/{id} |
| get_customer_cart | GET /cart/{name} |
| add_item_to_cart | POST /cart/items |
| remove_cart_item | DELETE /cart/items/{id} |
| clear_customer_cart | DELETE /cart/{name} |
| checkout_cart | POST /orders/checkout |
| track_order | GET /orders/{id} |
| cancel_order | PUT /orders/{id}/cancel |

يحدّد التطبيق صاحب السلة من الجلسة، ويقيّد حذف البنود وتتبع الطلب وإلغاءه بهذه الهوية. أضيف حفظ `shipping_address` إلى نسخة التدريب وإرجاعه في إيصال الطلب. انتظار دور الكتابة في SQLite يمنع عمليتي شراء متزامنتين من خصم نفس القطعة. [باك إند المحاضرة 14](https://drive.google.com/file/d/1skKVcIeQBV9izv9IkNTa1QYHQmhRI2gW/view) · [Google Gen AI SDK](https://github.com/googleapis/python-genai) · [Neonize](https://github.com/krypton-byte/neonize)

## الاختبار

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

يشغّل الاختبار خادمًا وقاعدة بيانات مؤقتين. يغطي الأدوات العشر، نفاد المخزون، السلة الفارغة، عزل عميلين، حفظ العنوان، خصم المخزون واستعادته مرة واحدة عند تكرار الإلغاء. يحتاج اختبار اختيار الأدوات بواسطة Gemini إلى مفتاح صالح، ويحتاج اختبار إرسال واستقبال واتساب إلى الهاتفين.

## فحص قاعدة البيانات

لإظهار نتائج الاستعلامات في PowerShell افتح واجهة SQLite على بايثون 3.12 أو أحدث باستخدام `python -m sqlite3 backend/ecommerce.db`، أو افتح الملف في أي عارض SQLite.

```sql
SELECT id, name, stock FROM products WHERE id IN (1, 2);
SELECT id, status, total_price, shipping_address FROM orders ORDER BY id DESC LIMIT 1;
SELECT order_id, product_name, quantity, unit_price FROM order_items ORDER BY id DESC LIMIT 2;
```

المستودع يستبعد مفاتيح API وقواعد المتجر وجلسات واتساب. يولّد سكربت البذر قاعدة المتجر عند التثبيت.
