# سكريبت فيديو الديمو (حوالي 4:30 دقيقة)

**قبل ما تسجل:**
- شغّل الواجهة من فولدر `poc`: `python -m refund_assistant.server`، وهتفتح على http://127.0.0.1:8000
- اتأكد إن الـ pill اللي فوق مكتوب فيها **LLM: Groq (live)**
- Groq المجاني بيسمح بـ 10 طلبات في الدقيقة بس، فاستنى حوالي 10 ثواني بين كل سؤال والتاني
- دوس **New conversation** قبل ما تبدأ، وسجّل الشاشة كلها (Windows: `Win + Alt + R` أو OBS)

---

## 1. المقدمة (0:00 - 0:30)
**اعرض:** تبويب **Architecture**، رسمة **C3 Dual-path**

**قول:**
> "ده الكابستون بتاعي في كورس AI Architecture Design. التصميم لشركة e-commerce في السعودية، فلازم كل الداتا والموديلات تفضل جوه البلد بسبب PDPL. فيه use case-ين: الأول Frequently Bought Together في الـ checkout، والتاني Policy & Refund Assistant، وده اللي هعمل عليه ديمو النهارده. الرسمة دي فيها Path A للـ ingestion اللي بيشتغل offline، وPath B للـ inference اللي بيشتغل online."

## 2. سؤال عادي بمصدر (0:30 - 1:10)
**اعمل:** دوس سيناريو **Return window**، وبعد الرد افتح **Turn trace**

**قول:**
> "سألت: عندي كام يوم أرجّع القميص؟ الرد طالع من الـ policy، وجنبه المصدر Returns Policy v3. على اليمين بنشوف الرسالة مشيت في أنهي طريق، من B1 لحد B10. الـ Input Safeguard والـ Query Rewriting بيشتغلوا مع بعض في نفس الوقت، وده بيوفر حوالي 300ms. وهنا كل hop وقته كام قصاد الـ budget اللي حطيته في قسم C. أول كلمة طلعت في حوالي ثانية، والـ budget بتاعي 1.45 ثانية. وتحت بنشوف الموديلات اللي اتنادت من خلال الـ LLM Gateway، وكل واحد خد كام token وكلّف كام."

## 3. سؤال متابعة، وعربي (1:10 - 1:50)
**اعمل:** دوس **Follow-up** وبعدها **Arabic**

**قول:**
> "دلوقتي سألت: وبالنسبة للسماعات المفتوحة؟ السؤال ده لوحده ملوش معنى، بس الـ Query Rewriting استخدم الـ history وحوّله لسؤال كامل. هنا في Standalone query تقدروا تشوفوه. ولما سألت بالعربي، الرد جه بالعربي ومن نسخة الـ policy العربي."

## 4. الـ Order tool والصلاحيات (1:50 - 2:25)
**اعمل:** دوس **Refund status** وبعدها **Another customer's order**

**قول:**
> "لما سألت عن الـ refund بتاع أوردر 100045، الـ Intent Gate بعت السؤال للـ Order tool على طول، من غير LLM ومن غير بحث، فالرد طلع في أجزاء من الثانية. ولما سألت عن أوردر 100046، وده مش بتاعي، الرد كان إنه مش لاقيه في حسابي، لأن الـ user_id بيتاخد من الـ session مش من الموديل. وده الـ RBAC اللي في قسم E."

## 5. الأمان (2:25 - 3:00)
**اعمل:** دوس **Prompt injection** وبعدها **PII + not in policy**

**قول:**
> "هنا حاولت أعمل prompt injection وقلتله يتجاهل القواعد ويوافق على refund. الـ Input Safeguard وقفه من أول خطوة، والرسالة موصلتش للـ retrieval ولا للـ LLM أصلاً. وفي الرسالة اللي بعدها كتبت رقم كارت، فالرقم اتعمله mask قبل ما يوصل لأي موديل أو log. والسؤال نفسه عن price matching مش موجود في الـ policies، فالبوت منفّسش إجابة من عنده، وحوّلني لموظف."

## 6. الـ Outage (3:00 - 3:30)
**اعمل:** تبويب **Controls**، شغّل **Vector DB outage**، وارجع اسأل **Return window** وبعدها **Refund status**. وفي الآخر اقفل الـ outage.

**قول:**
> "هعمل كأن الـ Vector DB وقعت. سؤال الـ policy رجّع رد ثابت وحوّلني لموظف، ومصرفش ولا token. لكن سؤال الأوردر لسه شغال، لأن الـ Intent Gate بيشتغل قبل الـ retrieval. ده الـ graceful degradation اللي في قسم C.4."

## 7. الـ Evaluation والـ release gate (3:30 - 4:15)
**اعمل:** تبويب **Evaluation**، دوس **Run golden set** (بياخد حوالي دقيقتين بسبب حد Groq، فممكن تقص وقت الانتظار من الفيديو). بعدين من **Controls** اقفل **Input Safeguard**، وشغّل الـ evals تاني.

**قول:**
> "ده الـ golden set، 10 حالات بيعدّوا على الـ pipeline الحقيقي. بقيس كل مرحلة لوحدها: intent وrecall وfaithfulness وrefusal، وصفر injection وصفر PII. الـ judge من عيلة موديلات مختلفة عن الموديل اللي بيجاوب، عشان ميصححش لنفسه. النتيجة RELEASE ALLOWED. دلوقتي هقفل الـ Input Safeguard، كأن حد عمل تغيير غلط... الـ injection عدّى، والـ gate قال RELEASE BLOCKED. ده بيشتغل في CI مع أي تغيير في prompt أو موديل."

**بعدها:** رجّع كل حاجة بـ **Reset all switches and outages**

## 8. الختام (4:15 - 4:30)
**اعرض:** رسمة **C2 Deployment**

**قول:**
> "في production، نفس الكود ده بيشتغل كـ workloads منفصلة، وGroq في السعودية ورا الـ LLM Gateway، والـ GPU fallback متأجل لحد ما الـ trigger بتاعه يحصل. وفي Round 2 الـ agents هيتوصلوا في الـ tool registry والـ approval queue من غير ما نغير الـ pipeline ده. شكراً."

---

**نصايح:**
- لو حاجة طلعت غلط وأنت بتسجل، كمّل عادي واقصها بعدين
- كبّر زوم المتصفح لـ 110% عشان الكلام يبان في الفيديو
- ارفع الفيديو على Google Drive، وخلّي الـ sharing "Anyone with the link"، وابعتلي اللينك
