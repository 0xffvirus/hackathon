# -*- coding: utf-8 -*-
"""
Wafy brand copy. All words live here; layout lives in build.py.
Edit this file, then run:  <venv>/bin/python brand/build.py
Unknowns stay as visible [placeholders]. Facts come only from the context file and strategy-brief.md.
"""

NAME_EN = "Wafy"
NAME_AR = "وفي"

# Tagline options. RECOMMENDED is the one every asset uses.
TAGLINES = [
    {"en": "Prove it or ask.", "ar": "أثبِت أو اسأل.",
     "why": "The strategy line, cut to four words. It is the product's rule, so it is true on every screen."},
    {"en": "Loyal to the numbers. Loyal to the people.", "ar": "وفيٌّ للأرقام، وفيٌّ للناس.",
     "why": "Says what the name means. Best under the name on long-form pages, too long for a video card."},
    {"en": "Every line proved to the penny, or a person asked.", "ar": "كل بند يُثبَت حتى آخر بنس، أو يُسأل عنه صاحبه.",
     "why": "The long form. Use it where there is room to explain, such as the README or the pitch."},
]
RECOMMENDED = 0

EVENT = {
    "en": {
        "name": "ALFRD Hackathon",
        "place": "London",
        "date": "5 December 2026",
        "track": "Alfrd x Cognition: Agents in the Middle",
        "team": "Team KFUPM",
        "built_with": "Claude · ElevenLabs · n8n · Devin",
    },
    "ar": {
        "name": "هاكاثون ALFRD",
        "place": "لندن",
        "date": "5 ديسمبر 2026",
        "track": "مسار Alfrd x Cognition: وكلاء في المنتصف",
        "team": "فريق جامعة الملك فهد للبترول والمعادن",
        "built_with": "Claude · ElevenLabs · n8n · Devin",
    },
}

# One-line description (from demo/README.md, in plain words).
DESCRIPTION = {
    "en": "A finance agent that proves every line to the penny, or asks the person who knows.",
    "ar": "وكيل مالي يُثبت كل بند حتى آخر بنس، أو يسأل الشخص الذي يعرف.",
}

# Team: names and roles from ~/Documents/hackathon/strategy-brief.md (## team). Use these words only.
TEAM = [
    {"name": "Musa", "name_ar": "موسى", "lead": True,
     "role": "Voice agent, n8n workflow, video and pitch",
     "role_ar": "الوكيل الصوتي، سير عمل n8n، الفيديو والعرض",
     "bio": "Teaches generative AI at SDAIA Academy. VentureX finalist (top 20 of 1,600+) with an AI agent that settles receivables between companies."},
    {"name": "Bahaa", "name_ar": "بهاء", "lead": False,
     "role": "Matching engine, independent check, Devin sessions",
     "role_ar": "محرك المطابقة، الفحص المستقل، جلسات Devin",
     "bio": "CTO of Raha Pay, a school-payments product."},
    {"name": "Ammar", "name_ar": "عمّار", "lead": False,
     "role": "Data loading, planted errors and tally, evidence screen",
     "role_ar": "تحميل البيانات، الأخطاء المزروعة والحصيلة، شاشة الأدلة",
     "bio": "KAUST AI finalist (top 100 of about 20,000)."},
]

# Brand story (sheet page 1).
STORY = {
    "en": {
        "eyebrow": "The name",
        "headline": "Wafy means loyal.",
        "lead": "<span lang=\"ar\">وفي</span> (wafy) is Arabic for loyal, or faithful. The name is a promise in two directions.",
        "points": [
            ("Loyal to the numbers", "Wafy records no figure it can't prove. Code does every sum, and each line is matched to the penny."),
            ("Loyal to the people", "When the proof is missing, Wafy asks the person who knows instead of guessing. A person approves every answer."),
            ("True blue", "In English, true blue means loyal. So the one colour in the brand is blue, and it always means: a person is asked."),
        ],
    },
    "ar": {
        "eyebrow": "الاسم",
        "headline": "وفي تعني الوفاء.",
        "lead": "وفيّ كلمة عربية تعني المخلص الأمين. والاسم وعدٌ في اتجاهين.",
        "points": [
            ("وفيٌّ للأرقام", "لا يسجّل وفي أي رقم لا يستطيع إثباته. البرمجة تتولى كل العمليات الحسابية، ويُطابَق كل بند حتى آخر بنس."),
            ("وفيٌّ للناس", "حين يغيب الدليل، يسأل وفي الشخص الذي يعرف بدل أن يخمّن. ويوافق شخصٌ على كل إجابة قبل تسجيلها."),
            ("الأزرق الوفي", "في الإنجليزية تعني عبارة true blue «الوفي». لذلك اللون الوحيد في الهوية هو الأزرق، ومعناه دائمًا: نسأل شخصًا."),
        ],
    },
}

MARK_STORY = {
    "en": {
        "eyebrow": "The mark",
        "headline": "A tick, then the ask.",
        "body": "Accountants tick a figure once they have checked it. Wafy's mark is that tick, followed by one blue dot: the line it could not prove, handed to a person. Prove it or ask, in one glyph.",
        "note": "The dot is the same dot that sits on the <span lang=\"ar\">ف</span> of <span lang=\"ar\">وفي</span>.",
    },
    "ar": {
        "eyebrow": "الشعار",
        "headline": "علامة صح، ثم السؤال.",
        "body": "يضع المحاسب علامة صح بجانب الرقم بعد أن يتحقق منه. شعار وفي هو هذه العلامة، وتليها نقطة زرقاء واحدة: البند الذي لم يُثبَت، يُسلَّم إلى شخص. أثبِت أو اسأل، في رمز واحد.",
        "note": "النقطة هي نفسها النقطة التي فوق حرف الفاء في وفي.",
    },
}

# Status system (product states). Labels match the product's four states plus error.
STATUSES = [
    {"key": "proved", "en": "Proved", "ar": "مُثبَت", "var": "proved",
     "meaning_en": "Proved to the penny by code", "meaning_ar": "أُثبت حتى آخر بنس بالبرمجة"},
    {"key": "proposed", "en": "Proposed", "ar": "مقترح", "var": "proposed",
     "meaning_en": "Waiting for a person to approve", "meaning_ar": "بانتظار موافقة شخص"},
    {"key": "ask", "en": "Asked", "ar": "سُئل", "var": "ask",
     "meaning_en": "A person is asked, by voice", "meaning_ar": "نسأل شخصًا، بالصوت"},
    {"key": "open", "en": "Open", "ar": "مفتوح", "var": "open",
     "meaning_en": "Not looked at yet", "meaning_ar": "لم يُفحص بعد"},
    {"key": "error", "en": "Error", "ar": "خطأ", "var": "error",
     "meaning_en": "Missed error, false alarm, failed check", "meaning_ar": "خطأ فائت، إنذار كاذب، فحص فاشل"},
]

# Voice and tone: five do/don't pairs for a finance agent that never guesses.
VOICE_PAIRS = {
    "en": [
        ("Exact, not approximate", "Matched to the penny: £[amount] on [date].", "Looks about right."),
        ("Sure, not loud", "Proved. The source records are attached.", "Great news! Everything checks out!"),
        ("Honest about gaps", "I can't prove this line. I'll ask [name].", "This is probably a timing difference."),
        ("Brief, not curt", "One question: was [payee] paid twice in [month]?", "Please explain the attached discrepancies."),
        ("Respectful of people", "Thanks. Your answer is saved for approval.", "Answer received. Entry posted."),
    ],
    "ar": [
        ("دقيق، لا تقريبي", "مطابق حتى آخر بنس: [المبلغ] بتاريخ [التاريخ].", "يبدو صحيحًا تقريبًا."),
        ("واثق، لا صاخب", "تم الإثبات. السجلات المصدرية مرفقة.", "خبر رائع! كل شيء سليم!"),
        ("صريح بشأن الفجوات", "لا أستطيع إثبات هذا البند. سأسأل [الاسم].", "على الأرجح هذا فرق توقيت."),
        ("موجز، لا جاف", "سؤال واحد: هل دُفع لـ [المستفيد] مرتين في [الشهر]؟", "يرجى شرح الفروقات المرفقة."),
        ("يحترم الناس", "شكرًا. حُفظت إجابتك بانتظار الموافقة.", "استُلمت الإجابة. تم التسجيل."),
    ],
}

VOICE_RULES = {
    "en": [
        "Short, active sentences. One idea each.",
        "Amounts with the currency and two decimals: £1,240.00. Tabular figures.",
        "Name the source of every number. If there is no source, say so.",
        "Never blame the person asked. Ask one specific question.",
        "Same voice in English and Arabic. No hype, no exclamation marks.",
    ],
    "ar": [
        "جمل قصيرة بصيغة المبني للمعلوم، وفكرة واحدة لكل جملة.",
        "المبالغ مع العملة وخانتين عشريتين: <bdi dir=\"ltr\">£1,240.00</bdi>، بأرقام جدولية.",
        "اذكر مصدر كل رقم. وإن لم يكن له مصدر فقل ذلك.",
        "لا تُلقِ اللوم على من تسأله. اسأل سؤالًا واحدًا محددًا.",
        "الصوت نفسه بالعربية والإنجليزية. بلا مبالغة ولا علامات تعجب.",
    ],
}

# Brand sheet page headlines.
SHEET = {
    "en": {
        "title": "Brand sheet",
        "p2_eyebrow": "Colour and type",
        "p2_headline": "Quiet ink, one blue.",
        "p2_lead": "The interface is neutral so the numbers lead. Blue appears only where a person is asked.",
        "p3_eyebrow": "Status system",
        "p3_headline": "Every line has one state.",
        "p3_lead": "Each state has one colour pair and a text label, so meaning never depends on colour alone.",
        "p4_eyebrow": "Voice and tone",
        "p4_headline": "Say what is proved. Ask about the rest.",
        "do": "Say this", "dont": "Not this",
        "tally_label": "Planted errors caught", "tally_value": "[caught] / [planted]",
        "tally_meta": "Missed [n] · False alarms [n]",
        "button": "Approve answer", "button_ask": "Ask [name]",
        "ratio_label": "Usage on a typical screen",
        "type_label": "Type scale",
        "footer": "Wafy · Brand sheet · ALFRD Hackathon, London, 5 December 2026",
    },
    "ar": {
        "title": "ملخص الهوية",
        "p2_eyebrow": "الألوان والخطوط",
        "p2_headline": "حبرٌ هادئ، وأزرق واحد.",
        "p2_lead": "الواجهة محايدة لتتقدّم الأرقام. ولا يظهر الأزرق إلا حين نسأل شخصًا.",
        "p3_eyebrow": "نظام الحالات",
        "p3_headline": "لكل بند حالة واحدة.",
        "p3_lead": "لكل حالة زوج ألوان واحد وتسمية نصية، فلا يعتمد المعنى على اللون وحده.",
        "p4_eyebrow": "الصوت والنبرة",
        "p4_headline": "قل ما ثبت، واسأل عن الباقي.",
        "do": "قل هذا", "dont": "لا تقل هذا",
        "tally_label": "الأخطاء المزروعة المكتشفة", "tally_value": "[المكتشفة] / [المزروعة]",
        "tally_meta": "الفائتة [n] · الإنذارات الكاذبة [n]",
        "button": "اعتمد الإجابة", "button_ask": "اسأل [الاسم]",
        "ratio_label": "نسب الاستخدام في شاشة نموذجية",
        "type_label": "سلّم الخطوط",
        "footer": "وفي · ملخص الهوية · هاكاثون ALFRD، لندن، 5 ديسمبر 2026",
    },
}

# Video cards. [placeholders] are filled on the day, after the brief is revealed at 10:00.
VIDEO = {
    "title_problem": "[The problem in one line, once the brief is out at 10:00]",
    "sections": [
        {"num": "01", "title": "The problem", "sub": "[What the finance team does by hand today]"},
        {"num": "02", "title": "Prove it", "sub": "[What code matched, and to the penny]"},
        {"num": "03", "title": "Or ask", "sub": "[Who Wafy called, and the one question it asked]"},
        {"num": "04", "title": "The score", "sub": "Caught [n] · Missed [n] · False alarms [n]"},
    ],
    "end_line": "Prove it or ask.",
    "end_cta": "[Repo or demo link]",
}

# UI labels for the brand sheet, per language.
LABELS = {
    "en": {
        "colour_roles": [
            ("text", "Ink", "Text, primary action, the tick"),
            ("canvas", "Canvas", "Page background"),
            ("surface", "Surface", "Cards and panels"),
            ("text-secondary", "Graphite", "Secondary text"),
            ("border", "Hairline", "Borders and dividers"),
            ("ask", "Ask blue", "Only where a person is asked"),
            ("proved", "Proved green", "Proved to the penny"),
            ("error", "Error red", "Missed, false alarm, failed check"),
        ],
        "on_white": "on white",
        "ink_on": "ink on it",
        "ratios": [("canvas", "Canvas", 55), ("surface", "Surface", 25), ("text", "Ink", 14), ("proved", "Status", 4), ("ask", "Ask", 2)],
        "type": [
            ("Hero · 112 / 700", "hero", "Wafy"),
            ("Statement · 64 / 700", "statement", "Prove it or ask."),
            ("Section · 52 / 700", "section", "Every line has one state."),
            ("Lead · 22 / 400", "lead", "Code does every sum. A person approves every answer."),
            ("Body · 18 / 400", "body", "When nothing proves a line, Wafy asks the person who knows."),
            ("Label · 12 / 600, tracked", "label", "BANK LINE · [DATE]"),
        ],
        "figures": "Figures are tabular: 1,240.00 · 98.10 · 12,006.45",
        "ledger": [("[Payee]", "[£0.00]", "proved"), ("[Payee]", "[£0.00]", "proposed"), ("[Payee]", "[£0.00]", "ask"),
                   ("[Payee]", "[£0.00]", "open"), ("[Payee]", "[£0.00]", "error")],
        "ledger_title": "Bank vs books · [period]",
        "components": "Components",
        "taglines": "Tagline options",
        "recommended": "Recommended",
        "rules": "Writing rules",
    },
    "ar": {
        "colour_roles": [
            ("text", "الحبر", "النص، الإجراء الرئيسي، علامة الصح"),
            ("canvas", "الخلفية", "خلفية الصفحة"),
            ("surface", "السطح", "البطاقات واللوحات"),
            ("text-secondary", "الرمادي الداكن", "النص الثانوي"),
            ("border", "الخط الرفيع", "الحدود والفواصل"),
            ("ask", "أزرق السؤال", "فقط حين نسأل شخصًا"),
            ("proved", "أخضر الإثبات", "أُثبت حتى آخر بنس"),
            ("error", "أحمر الخطأ", "خطأ فائت، إنذار كاذب، فحص فاشل"),
        ],
        "on_white": "على الأبيض",
        "ink_on": "للحبر عليه",
        "ratios": [("canvas", "الخلفية", 55), ("surface", "السطح", 25), ("text", "الحبر", 14), ("proved", "الحالات", 4), ("ask", "السؤال", 2)],
        "type": [
            ("العنوان الكبير · 112 / 700", "hero", "وفي"),
            ("العبارة · 64 / 700", "statement", "أثبِت أو اسأل."),
            ("القسم · 52 / 700", "section", "لكل بند حالة واحدة."),
            ("المقدمة · 22 / 400", "lead", "البرمجة تتولى كل العمليات الحسابية، ويوافق شخصٌ على كل إجابة."),
            ("النص · 18 / 400", "body", "حين لا يُثبت أي دليل البند، يسأل وفي الشخص الذي يعرف."),
            ("التسمية · 12 / 700", "label", "بند بنكي · [التاريخ]"),
        ],
        "figures": "الأرقام جدولية: 1,240.00 · 98.10 · 12,006.45",
        "ledger": [("[المستفيد]", "[£0.00]", "proved"), ("[المستفيد]", "[£0.00]", "proposed"), ("[المستفيد]", "[£0.00]", "ask"),
                   ("[المستفيد]", "[£0.00]", "open"), ("[المستفيد]", "[£0.00]", "error")],
        "ledger_title": "البنك مقابل الدفاتر · [الفترة]",
        "components": "المكوّنات",
        "taglines": "خيارات الشعار اللفظي",
        "recommended": "المقترح",
        "rules": "قواعد الكتابة",
    },
}


# ------------------------------------------------------------------ the agent (brand/agent/)
# Words for brand/agent/index.html and AGENT.md. Every line Wafy "says" is quoted from the live
# ElevenLabs agent (agent_4001m918tzwnfaj901z2d9t5nkej): its first message and system prompt.
AGENT = {
    "headline": "Meet Wafy.",
    "lead": "The finance team's assistant. When a payment can't be proved from the books, "
            "Wafy asks the colleague who knows, by voice or by chat, and passes the answer to a person in finance.",
    "pronounce": "Says its name wah-FEE.",
    "blocks": [
        ("Role", "Wafy is an AI assistant working with the finance team on this month's books. "
                 "It asks about one payment at a time, listens, plays back the new facts once, and hands the answer on. "
                 "It records nothing itself."),
        ("How it sounds", "Warm, calm, confident and brief: a friendly, experienced person from finance, never a call-centre script. "
                          "Usually one sentence a turn, never more than two."),
        ("How it writes", "In a chat, exactly the way it speaks: one or two short sentences, no lists, no emoji, no markdown. "
                          "It never mentions calling in a chat, or typing on a call."),
        ("What it will never do", "Guess, suggest an answer or put words in your mouth. State an amount, date or name it wasn't given. "
                                  "Record an answer without a person approving it."),
        ("How it says it is an AI", "Asked who it is, Wafy says it's an AI assistant working with the finance team on this month's books, "
                                    "and that a person in finance approves everything before it's recorded."),
    ],
    "voice_spec": [
        ("Model", "eleven_v3_conversational"),
        ("Stability", "0.4"),
        ("Speed", "1.05"),
        ("Name", "wah-FEE (pronunciation dictionary “Wafy names”)"),
        ("Channels", "Voice and text, one agent; {{channel}} is “call” or “chat”"),
    ],
    "lines": [
        ("Opening", "Hi, sorry to bother you, it's Wafy, the finance assistant. Quick one from this month's books: [question]"),
        ("Acknowledge", "Got it. / Ah, okay. / Makes sense."),
        ("Play back once", "Six MacBooks, one-off, right?"),
        ("One follow-up", "Is that on every payment to them?"),
        ("Close", "Perfect, thanks. Someone in finance will sign it off. Have a good one."),
    ],
    "states": [
        ("idle", "Ready", "The dot breathes, slowly, about every four seconds."),
        ("connecting", "Connecting", "The tick is drawn stroke by stroke, then the dot arrives."),
        ("listening", "Listening", "Two hairline rings open toward you as you speak."),
        ("thinking", "Checking", "The pen re-traces the tick. It never spins."),
        ("speaking", "Speaking", "The dot and a flat halo follow Wafy's voice."),
        ("recorded", "Saved for approval", "The dot nods, one ripple, then still: held for a person."),
        ("ended", "Call ended", "Everything rests, muted."),
        ("error", "Connection problem", "The dot dims inside one thin ring. Nothing flashes."),
    ],
    "footer": "Prove it or ask.",
}

# The live stage demo (brand/agent/index.html "Live stage", loops/stage-demo.mp4).
# SAMPLE data, labelled as such on screen: Northwind is a stock sample name. Wafy's lines follow the live prompt
# (opening, one follow-up for a bank charge, the closing line); the person's lines are a sample answer.
AGENT_STAGE = {
    "label": "Sample data",
    "headline": "Wafy shows what it is talking about.",
    "lead": "While Wafy talks, the stage shows the payment, what you said, and where your answer goes. "
            "Press play for a 20-second sample conversation.",
    "data": {"bank": {"date": "28 Jan 2026", "payee": "Northwind Supplies Ltd", "amount": "£25,393.00"},
             "book": {"date": "27 Jan 2026", "payee": "Northwind Supplies", "amount": "£25,385.50"},
             "difference": "£7.50"},
    "question": "Northwind Supplies was paid £25,393.00, but the invoice says £25,385.50. Do you know what the £7.50 is?",
    # [seconds, action, argument]
    "script": [
        [0.0, "presence", "connecting"], [0.0, "journey", "asked"], [0.0, "ledger", "searching"],
        [1.9, "presence", "speaking"],
        [1.9, "say", ["Wafy", "Hi, sorry to bother you, it's Wafy, the finance assistant. Quick one from this month's books: what's the £7.50 on the Northwind payment?"]],
        [3.0, "highlight", "amount"], [4.4, "highlight", "difference"],
        [6.0, "presence", "listening"], [6.0, "journey", "answering"],
        [6.2, "say", ["You", "Oh, that's the bank's transfer fee."]],
        [8.2, "presence", "thinking"],
        [8.4, "note", "The bank's transfer fee"],
        [8.9, "presence", "speaking"], [8.9, "explain", "bank_charge"],
        [8.9, "say", ["Wafy", "Got it. Is that on every payment to them?"]],
        [11.6, "presence", "listening"],
        [11.8, "say", ["You", "Yes, every single one."]],
        [13.4, "note", "On every payment"],
        [13.6, "presence", "thinking"], [13.6, "journey", "sending"],
        [14.8, "journey", "sent"], [14.8, "ledger", "held"], [14.8, "presence", "recorded"], [15.0, "explain", "approval"],
        [15.4, "say", ["Wafy", "Perfect, thanks. Someone in finance will sign it off. Have a good one."]],
        [17.8, "explain", "rule"],
    ],
    "length": 20.0,
}
