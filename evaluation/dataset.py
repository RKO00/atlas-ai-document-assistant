"""Twenty fictional facts, forty answerable questions, and ten unanswerable questions."""

# Every fact gets an independent document to test retrieval across a corpus.
# The questions deliberately change the wording between the document and the query.
FACTS = [
    ("travel", "Daily business travel reimbursement is capped at SAR 500.", "الحد اليومي لتعويض السفر الرسمي 500 ريال سعودي.", "What's the maximum daily travel allowance?", "كم الحد الأعلى لتعويض السفر الرسمي يومياً؟", "500", ("sar", "riyal", "ريال")),
    ("receipts", "Expense receipts must be submitted within 14 days.", "يجب تسليم إيصالات المصروفات خلال 14 يوماً.", "How long do I have to submit expense receipts?", "خلال كم يوم أسلم إيصالات المصروفات؟", "14", ("day", "يوم", "أيام", "ايام")),
    ("annual_leave", "Employees receive 25 days of annual vacation.", "يحصل الموظفون على إجازة سنوية قدرها 25 يوماً.", "What is the annual leave entitlement?", "كم مدة الإجازة السنوية للموظف؟", "25", ("day", "يوم", "أيام", "ايام")),
    ("it_priority", "Urgent IT tickets receive an initial reply within 4 hours.", "يأتي الرد الأولي لبلاغ تقنية المعلومات العاجل خلال 4 ساعات.", "What's the initial response time for a critical IT ticket?", "كم تستغرق الاستجابة الأولية لبلاغ تقني عاجل؟", "4", ("hour", "ساعة", "ساعات")),
    ("training", "Staff have an annual professional development budget of SAR 2500.", "ميزانية التطوير المهني السنوية لكل موظف 2500 ريال سعودي.", "How much may each employee spend on professional development annually?", "كم ميزانية التطوير المهني للموظف في السنة؟", "2500", ("sar", "riyal", "ريال")),
    ("password", "Employee system passwords must be at least 12 characters long.", "يجب أن تكون كلمة مرور أنظمة الموظفين بطول 12 حرفاً على الأقل.", "What is the minimum password length?", "وش الحد الأدنى لطول كلمة المرور؟", "12", ("character", "حرف", "أحرف", "احرف", "رمز")),
    ("visitor", "Visitor access requests must be filed 48 hours before arrival.", "يجب تقديم طلب دخول الزائر قبل وصوله بـ48 ساعة.", "How far in advance should a visitor request access?", "كم ساعة قبل وصول الزائر أقدم طلب دخوله؟", "48", ("hour", "ساعة", "ساعات")),
    ("backup", "The system keeps daily backups for 35 days.", "يحتفظ النظام بالنسخ الاحتياطية اليومية لمدة 35 يوماً.", "How long are daily backups retained?", "ما مدة الاحتفاظ بالنسخ الاحتياطية اليومية؟", "35", ("day", "يوم", "أيام", "ايام")),
    ("equipment", "A replacement headset may cost at most SAR 180.", "الحد الأعلى لتكلفة استبدال سماعة الرأس 180 ريالاً.", "What is the spending limit for a new headset?", "كم الحد الأقصى لشراء سماعة بديلة؟", "180", ("sar", "riyal", "ريال")),
    ("meeting", "The maximum capacity of the main training room is 18 people.", "السعة القصوى لقاعة التدريب الرئيسية 18 شخصاً.", "How many attendees fit in the main training room?", "كم شخص تتسع له قاعة التدريب الرئيسية؟", "18", ("person", "people", "attendee", "شخص", "فرد", "متدرب")),
    ("parking", "A temporary office parking permit is valid for 7 days.", "تصريح مواقف المكتب المؤقت صالح لمدة 7 أيام.", "How long is a temporary parking pass valid?", "كم يوم مدة صلاحية تصريح المواقف المؤقت؟", "7", ("day", "يوم", "أيام", "ايام")),
    ("procurement", "Purchases above SAR 7500 require a second approver.", "المشتريات التي تتجاوز 7500 ريال تستلزم موافقاً ثانياً.", "Above what value is a second purchasing approval needed?", "بعد أي مبلغ تجب موافقة ثانية على عملية الشراء؟", "7500", ("sar", "riyal", "ريال")),
    ("warranty", "Loaner laptops have a hardware warranty of 24 months.", "ضمان أجهزة الحاسب المحمول المعارة 24 شهراً.", "How long does the loaner laptop warranty last?", "كم مدة ضمان أجهزة اللابتوب المعارة بالشهور؟", "24", ("month", "شهر", "أشهر", "اشهر")),
    ("remote", "Eligible staff may work remotely up to 2 days each week.", "يجوز للموظفين المؤهلين العمل عن بعد حتى يومين (2 يوم) أسبوعياً.", "What is the weekly remote-work allowance in days?", "كم يوم يسمح بالعمل عن بعد في الأسبوع؟", "2", ("day", "يوم", "أيام", "ايام")),
    ("onboarding", "New staff complete orientation within 10 working days.", "يكمل الموظف الجديد برنامج التعريف خلال 10 أيام عمل.", "How many business days are allowed for onboarding orientation?", "كم يوم عمل لإكمال البرنامج التعريفي للموظف الجديد؟", "10", ("day", "يوم", "أيام", "ايام")),
    ("file_limit", "The internal ticket attachment limit is 20 MB per file.", "حد مرفقات البلاغات الداخلية 20 ميجابايت لكل ملف.", "What's the maximum size of a ticket attachment?", "كم أكبر حجم مسموح لمرفق البلاغ؟", "20", ("mb", "megabyte", "ميجابايت", "ميغا")),
    ("lunch", "The scheduled lunch break lasts 45 minutes.", "مدة استراحة الغداء المقررة 45 دقيقة.", "How long is the lunch break?", "كم تستمر استراحة الغداء بالدقائق؟", "45", ("minute", "دقيقة", "دقائق")),
    ("survey", "The internal engagement survey is open for 9 days.", "استبيان رضا الموظفين الداخلي مفتوح لمدة 9 أيام.", "How long can staff respond to the engagement survey?", "كم يوماً يبقى استبيان رضا الموظفين مفتوحاً؟", "9", ("day", "يوم", "أيام", "ايام")),
    ("delivery", "Internal mail parcels are delivered within 3 business days.", "تصل طرود البريد الداخلي خلال 3 أيام عمل.", "What is the internal mail delivery timeframe?", "كم يوم عمل يستغرق توصيل البريد الداخلي؟", "3", ("day", "يوم", "أيام", "ايام")),
    ("escalation", "A non-urgent support request can be escalated after 72 hours without a response.", "يمكن تصعيد بلاغ الدعم غير العاجل بعد 72 ساعة دون رد.", "When can I escalate a standard support ticket that has no response?", "بعد كم ساعة أقدر أصعد بلاغ دعم عادي بدون رد؟", "72", ("hour", "ساعة", "ساعات")),
]

UNKNOWN = [
    ("What is the CEO's monthly salary?", "كم راتب المدير التنفيذي الشهري؟"),
    ("Which airline is approved for international travel?", "وش شركة الطيران المعتمدة للسفر الدولي؟"),
    ("What is the company's dental insurance coverage?", "وش تغطية تأمين الأسنان للشركة؟"),
    ("Which city is the warehouse in?", "في أي مدينة يقع المستودع؟"),
    ("What is the cafeteria's breakfast price?", "كم سعر فطور الكافتيريا؟"),
]


def build_dataset():
    documents, cases = {}, []
    for key, en, ar, en_q, ar_q, number, units in FACTS:
        filename = f"{key}.txt"
        documents[filename] = f"FICTIONAL evaluation policy.\n{en}\n{ar}\n"
        for lang, question in (("en", en_q), ("ar", ar_q)):
            cases.append({"id": f"{key}_{lang}", "language": lang, "question": question,
                          "source": filename, "number": number, "units": list(units)})
    for index, (en, ar) in enumerate(UNKNOWN, 1):
        for lang, question in (("en", en), ("ar", ar)):
            cases.append({"id": f"unknown_{index}_{lang}", "language": lang,
                          "question": question, "source": None})
    return documents, cases
