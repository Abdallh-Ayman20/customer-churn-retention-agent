# تشغيل المشروع خطوة بخطوة

الدليل ده لأي حد من الفريق عايز ينزّل المشروع ويشغّله على جهازه.
مش محتاج تسطّب Python ولا Neo4j. كله بيشتغل جوه **Docker**.

---

## الحاجات اللي محتاجها قبل ما تبدأ

1. جهاز Windows 10/11 أو Mac، فيه رامات 8 جيجا على الأقل، ومساحة فاضية حوالي 6 جيجا.
2. نت كويس. أول تشغيل بينزّل حوالي 2 جيجا.
3. برنامج **Docker Desktop** (الخطوة 1).
4. مفتاح **Groq API key** مجاني (الخطوة 2).
5. ملف الداتا **customer_churn_dataset-training-master.csv** (الخطوة 4).

---

## الخطوة 1: سطّب Docker Desktop

1. ادخل على https://www.docker.com/products/docker-desktop
2. نزّل النسخة بتاعة جهازك (Windows أو Mac) وسطّبها بالإعدادات العادية.
3. على Windows لو طلب يسطّب أو يحدّث **WSL**، وافق، وبعدين اعمل Restart للجهاز.
4. افتح **Docker Desktop**، واستنى لحد ما تلاقي تحت على الشمال كلمة **Engine running** باللون الأخضر.

خلّي Docker Desktop مفتوح طول ما المشروع شغال.

---

## الخطوة 2: هات مفتاح Groq (مجاني)

المشروع بيستخدم LLM من Groq، وكل واحد محتاج مفتاح خاص بيه.

1. ادخل على https://console.groq.com وسجّل دخول بحساب Google.
2. من القايمة اختار **API Keys**، وبعدين دوس **Create API Key**.
3. اكتب أي اسم ودوس **Submit**.
4. انسخ المفتاح فورًا (بيبدأ بـ gsk_) واحفظه في Notepad. Groq مش هيوريهولك تاني.

المفتاح ده سر. ما تبعتوش لحد وما ترفعوش على GitHub.

---

## الخطوة 3: نزّل المشروع من GitHub

**الطريقة الأسهل (من غير git):**

1. افتح لينك الـ repo: https://github.com/ABDULLAH-ibrahimm/customer-churn-retention-agent
2. دوس على الزرار الأخضر **Code**، وبعدين **Download ZIP**.
3. فك الضغط في مكان سهل، مثلًا `D:\churn-project`.
4. ادخل الفولدر وتأكد إنك شايف جواه ملفات زي `docker-compose.yml` و `Dockerfile` و `README.md`.
   لو لقيت فولدر جوه فولدر، ادخل الفولدر اللي جواه، لأن ده فولدر المشروع.

**لو عندك git** تقدر تعمل كده بدل الخطوات اللي فوق:

```
git clone https://github.com/ABDULLAH-ibrahimm/customer-churn-retention-agent.git
```

---

## الخطوة 4: حط ملف الداتا

ملف الداتا كبير (حوالي 23 ميجا) فمش موجود على GitHub.

1. هات الملف **customer_churn_dataset-training-master.csv**: يا من صاحب المشروع، يا من Kaggle:
   https://www.kaggle.com/datasets/muhammadshahidazeem/customer-churn-dataset
2. جوه فولدر المشروع اعمل فولدر جديد اسمه **data** (بحروف صغيرة).
3. حط الملف جوه فولدر data.

الشكل النهائي لازم يبقى كده:

```
churn-project
├── data
│   └── customer_churn_dataset-training-master.csv
├── docker-compose.yml
├── Dockerfile
└── ...
```

لو ما حطيتش الملف، المشروع هيشتغل برضه، بس Neo4j مش هيبقى فيه عملاء. يعني أسئلة زي Is customer 2 likely to churn مش هتلاقي العميل.

---

## الخطوة 5: اعمل ملف الإعدادات .env

1. جوه فولدر المشروع هتلاقي ملف اسمه **.env.example**.
2. اعمل منه نسخة وسمّي النسخة **.env** بالظبط (نقطة وبعدها env، من غير أي حاجة بعدها).
3. افتح **.env** بـ Notepad.
4. غيّر السطر ده:
   ```
   GROQ_API_KEY=your_groq_key_here
   ```
   وحط المفتاح بتاعك مكان your_groq_key_here، كده:
   ```
   GROQ_API_KEY=gsk_xxxxxxxxxxxxxxxxxxxx
   ```
5. لو حابب غيّر **NEO4J_PASSWORD** لأي باسورد 8 حروف أو أكتر، أو سيبه زي ما هو.
6. احفظ الملف (Ctrl+S).

**لو Windows مخبّي الامتدادات:** ممكن الملف يتحفظ باسم .env.txt من غير ما تاخد بالك. عشان تتجنب ده، اعمل الخطوة 6 الأول، وبعدين اكتب الأمر ده في الـ terminal بدل ما تنسخ بالإيد:

```
copy .env.example .env
notepad .env
```

(على Mac: `cp .env.example .env` وبعدين `open -e .env`)

---

## الخطوة 6: افتح terminal جوه فولدر المشروع

**Windows:**
1. افتح فولدر المشروع في File Explorer.
2. دوس مرة واحدة على شريط العنوان فوق (اللي مكتوب فيه المسار).
3. امسح اللي مكتوب، واكتب **powershell**، ودوس Enter.
4. هتفتح شاشة زرقا أو سودا ومكتوب فيها مسار الفولدر. ده الـ terminal.

**Mac:** كليك يمين على الفولدر، وبعدين **New Terminal at Folder**.

كل الأوامر الجاية بتتكتب في الشاشة دي.

---

## الخطوة 7: شغّل المشروع

اكتب الأمر ده ودوس Enter:

```
docker compose up --build -d
```

- أول مرة بياخد من **5 لـ 15 دقيقة**، لأنه بينزّل Python و Neo4j وكل المكتبات.
- لما يخلص هتلاقي سطرين مكتوب فيهم **Started** وهيرجعلك الـ terminal.

بعدها اكتب الأمر ده عشان تتابع التجهيز:

```
docker compose logs -f app
```

استنى لحد ما تشوف السطور دي:

```
[bootstrap] chroma: ChromaDB ingested 44 chunks
[bootstrap] ml: ML model ready
[bootstrap] neo4j: Neo4j ready (50,000 customers, 9 offers, 8 segments)
...
You can now view your Streamlit app in your browser.
```

أول مرة إدخال العملاء في Neo4j بياخد حوالي دقيقة أو اتنين.
لما تشوف آخر سطر دوس **Ctrl+C** عشان تخرج من متابعة الـ logs. المشروع هيفضل شغال عادي.

---

## الخطوة 8: افتح الموقع

1. افتح المتصفح وادخل على: **http://localhost:8501**
2. على الشمال تحت **Tools status** لازم تلاقي 3 مربعات **خضرا**:
   - chroma: ChromaDB ready (44 chunks)
   - ml: ML model ready
   - neo4j: Neo4j ready (50,000 customers, 9 offers, 8 segments)
3. اكتب سؤال في خانة الـ chat تحت، أو دوس على أي مثال تحت كلمة **Try**.
4. الرد بياخد من 10 لـ 40 ثانية. تحت كل رد دوس على **Agent trace** عشان تشوف كل iteration: أنهي tool اتنادت، وبعتلها إيه، ورجعت إيه.

**أسئلة تجربها:**

| السؤال | المفروض يحصل |
|---|---|
| Is customer 2 likely to churn? What offers can we give them? | يجيب العميل من Neo4j، وبعدين يتنبأ، وبعدين يجيب النصايح. حوالي 3 iterations |
| Predict churn for a 40 year old customer. | يسألك على البيانات الناقصة ومايخمّنش |
| Is customer 999999999 likely to churn? | يقول إن العميل مش موجود من غير ما يقع |
| What does our retention policy say about customers who pay late? | يستخدم ChromaDB بس |
| Which offers are available on the Standard plan? | يستخدم Neo4j بس |

**Neo4j Browser (اختياري):** ادخل على http://localhost:7474 وسجّل دخول باليوزر **neo4j** والباسورد اللي في ملف .env.
اكتب الأمر ده ودوس Run عشان تشوف العميل رقم 2 كـ graph:

```
MATCH (c:Customer {customer_id: 2})-[r]->(x) RETURN c, r, x
```

---

## الخطوة 9: الإيقاف والتشغيل بعد كده

كل الأوامر دي بتتكتب في الـ terminal وانت جوه فولدر المشروع.

| عايز تعمل إيه | الأمر |
|---|---|
| توقف المشروع | `docker compose down` |
| تشغّله تاني (بيبقى سريع، أقل من دقيقة) | `docker compose up -d` |
| تشوف هو شغال ولا لأ | `docker compose ps` |
| تشوف الـ logs | `docker compose logs -f app` |
| تمسح كل الداتا وتبدأ من الأول | `docker compose down -v` |

---

## الخطوة 10: تشغيل الـ tests (للمناقشة)

والمشروع شغال، اكتب:

```
docker compose exec app python -m pytest -v
```

ده بيختبر كل tool لوحدها والـ agent loop. لازم تلاقي في الآخر **20 passed**.

```
docker compose exec app python scripts/run_test_cases.py
```

ده بيشغّل الـ 5 حالات الأساسية على الـ agent ويحفظ النتيجة في ملف **logs/test_logs.md**. افتحه في VS Code ودوس Ctrl+Shift+V عشان تشوفه مترتب.

---

## لو حصلت مشكلة

| المشكلة | الحل |
|---|---|
| `docker` is not recognized أو `command not found` | Docker Desktop مش متسطب أو مش مفتوح. افتحه واستنى Engine running، وبعدين افتح terminal جديد |
| `set NEO4J_PASSWORD in .env` أو `env file .env not found` | ملف .env مش موجود أو اسمه غلط (ممكن يكون .env.txt). ارجع للخطوة 5 |
| `port is already allocated` | فيه برنامج تاني شغال على نفس البورت (8501 أو 7474 أو 7687). اقفله، أو اعمل `docker compose down` لو المشروع شغال من فولدر تاني |
| المربع الأحمر chroma: FAILED ... timed out | النت فصل وهو بينزّل موديل الـ embeddings. دوس **Retry setup** في الموقع |
| المربع الأحمر neo4j: FAILED | استنى دقيقة ودوس **Retry setup**. لو لسه أحمر: `docker compose restart neo4j` |
| neo4j: Neo4j ready (0 customers ...) | ملف الـ CSV مش في فولدر data أو اسمه غلط. حطه (الخطوة 4) وبعدين اكتب `docker compose restart app` |
| الرد بيقول I encountered an error ... | مفتاح Groq غلط أو خلصت الحصة المجانية للدقيقة. استنى دقيقة وجرب تاني. لو فضلت، اتأكد من المفتاح في .env وبعدين `docker compose up -d` |
| الجهاز بقى بطيء جدًا | Docker بياخد رامات. اقفل البرامج التقيلة، أو وقف المشروع بـ `docker compose down` لما تخلص |

---

## عايز تفهم الكود؟

- **README.md**: شرح المشروع كله وكل tool بتشتغل إزاي.
- **docs/architecture.md**: رسومات الـ LangGraph flow والـ graph بتاع Neo4j.
- كل ملف في الكود فيه comments بتشرح كل جزء بيعمل إيه. ابدأ بالملفات دي بالترتيب:
  1. `Customer-Churn-Agent/agent/graph.py`
  2. `Customer-Churn-Agent/agent/nodes.py`
  3. `Customer-Churn-Agent/integration/dependencies.py`
