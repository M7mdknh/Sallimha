"""Bilingual message catalogue (docs/04, ADR-0006). Draft copy — not Meta-approved templates.

Changing wording never changes behaviour: buttons carry opaque action payloads, and the
button *key* (not its title) is what the outbox stores (AT-47). Titles are ≤ 20 characters.
"""

MESSAGES: dict[str, dict[str, str]] = {
    # WhatsApp front desk (ADR-0020): session messages only, answering a customer who just wrote.
    "frontdesk.welcome": {
        "ar": (
            "أهلًا بك في سلّمهم لخدمة صف السيارات 👋\n"
            "Welcome to Sallimhum Valet Parking.\n"
            "اختر لغتك / Choose your language."
        ),
        "en": (
            "أهلًا بك في سلّمهم لخدمة صف السيارات 👋\n"
            "Welcome to Sallimhum Valet Parking.\n"
            "اختر لغتك / Choose your language."
        ),
    },
    "frontdesk.menu": {
        "ar": 'كيف نقدر نخدمك؟ اضغط «الخيارات» واختر.',
        "en": 'How can we help you? Tap “Options” and choose.',
    },
    "frontdesk.cancelled": {
        "ar": 'تم الإلغاء. كيف نقدر نخدمك؟',
        "en": 'Cancelled. How can we help you?',
    },
    "frontdesk.book_form": {
        "ar": '{progress}اضغط «تعبئة الحجز» واختر التاريخ والوقت وأدخل تفاصيل المناسبة.',
        "en": '{progress}Tap “Fill in booking” to choose the date and time and add the event details.',
    },
    "frontdesk.book_form_alt": {
        "ar": 'غيّرت رأيك؟ اضغط «رجوع» للعودة إلى القائمة.',
        "en": 'Changed your mind? Tap “Back” to return to the menu.',
    },
    "frontdesk.book_form_invalid": {
        "ar": 'لم تكتمل بيانات الحجز. اضغط «تعبئة الحجز» وأكمل الحقول المطلوبة.',
        "en": 'Some booking details are missing. Tap “Fill in booking” and complete the required fields.',
    },
    "frontdesk.book_name": {
        "ar": '{progress}يسعدنا ذلك! ما الاسم الذي نسأل عنه عند التواصل؟',
        "en": '{progress}Great! What name should we ask for when we call?',
    },
    "frontdesk.book_type": {
        "ar": '{progress}ما نوع المناسبة؟',
        "en": '{progress}What type of event is it?',
    },
    "frontdesk.book_place": {
        "ar": '{progress}ما اسم المكان؟ (مثال: قاعة الريم، الرياض)',
        "en": '{progress}What is the venue called? (for example: Al Reem Hall, Riyadh)',
    },
    "frontdesk.book_location": {
        "ar": '{progress}أرسل موقع المناسبة: اضغط «إرسال الموقع» واختر المكان على الخريطة.',
        "en": '{progress}Send the event location: tap “Send location” and pick the place on the map.',
    },
    "frontdesk.book_location_alt": {
        "ar": 'لا تعرف الموقع الآن؟ اضغط «تخطي».',
        "en": 'Not sure of the location yet? Tap “Skip”.',
    },
    "frontdesk.book_date": {
        "ar": '{progress}متى المناسبة؟ اضغط «الخيارات» واختر اليوم، أو اكتب التاريخ مثل 25/12.',
        "en": '{progress}When is the event? Tap “Options” and choose the day, or type the date like 25/12.',
    },
    "frontdesk.book_date_invalid": {
        "ar": '{progress}لم نتمكن من قراءة التاريخ، أو أنه مضى. اختر يومًا من «الخيارات»، أو اكتبه بالأرقام مثل 25/12.',
        "en": '{progress}We could not read that date, or it has passed. Choose a day from “Options”, or type it like '
              '25/12.',
    },
    "frontdesk.book_start": {
        "ar": '{progress}متى تبدأ المناسبة؟ اختر الوقت من «الخيارات»، أو اكتبه مثل 8:30 م.',
        "en": '{progress}What time does it start? Choose from “Options”, or type it like 8:30 pm.',
    },
    "frontdesk.book_start_period": {
        "ar": '{progress}صباحًا أم مساءً؟',
        "en": '{progress}Morning or evening?',
    },
    "frontdesk.book_end": {
        "ar": '{progress}تبدأ {start}. ومتى تنتهي تقريبًا؟ اختر من «الخيارات»، أو اكتب الوقت.',
        "en": '{progress}It starts at {start}. About what time does it end? Choose from “Options”, or type the time.',
    },
    "frontdesk.book_time_invalid": {
        "ar": '{progress}لم نتمكن من قراءة الوقت. اختر من «الخيارات»، أو اكتبه مثل 8:30 م.',
        "en": '{progress}We could not read that time. Choose from “Options”, or type it like 8:30 pm.',
    },
    "frontdesk.book_cars": {
        "ar": '{progress}كم سيارة تتوقع تقريبًا؟',
        "en": '{progress}About how many cars do you expect?',
    },
    "frontdesk.book_notes": {
        "ar": '{progress}هل لديك ملاحظات أخرى؟ اكتبها، أو اضغط «تخطي».',
        "en": '{progress}Anything else we should know? Type it, or tap “Skip”.',
    },
    "frontdesk.book_summary": {
        "ar": (
            "راجع طلبك:\n"
            "الاسم: {name}\n"
            "نوع المناسبة: {type}\n"
            "المكان: {place}\n"
            "الموقع: {location}\n"
            "التاريخ: {date}\n"
            "الوقت: من {start} إلى {end}\n"
            "عدد السيارات: {cars}\n"
            "ملاحظات: {notes}"
        ),
        "en": (
            "Please check your request:\n"
            "Name: {name}\n"
            "Event type: {type}\n"
            "Place: {place}\n"
            "Location: {location}\n"
            "Date: {date}\n"
            "Time: from {start} to {end}\n"
            "Cars: {cars}\n"
            "Notes: {notes}"
        ),
    },
    "frontdesk.book_edit": {
        "ar": 'ماذا تريد أن تعدّل؟ اضغط «الخيارات» واختر.',
        "en": 'What would you like to change? Tap “Options” and choose.',
    },
    "frontdesk.location_shared": {
        "ar": 'تم إرسال الموقع 📍',
        "en": 'Location shared 📍',
    },
    "frontdesk.book_sent": {
        "ar": 'شكرًا لك! وصلنا طلبك رقم {ref}، وسيتواصل معك فريقنا قريبًا بالسعر والتفاصيل.',
        "en": 'Thank you! We have your request {ref}. Our team will contact you soon with a price and details.',
    },
    "frontdesk.help_place": {
        "ar": '{progress}نأسف لذلك، سنساعدك. في أي مكان ركنّا سيارتك؟',
        "en": '{progress}Sorry to hear that, we will help. Where did we park your car?',
    },
    "frontdesk.help_location": {
        "ar": '{progress}أرسل موقعك: اضغط «إرسال الموقع»، أو اكتب اسم المكان.',
        "en": '{progress}Send your location: tap “Send location”, or type the name of the place.',
    },
    "frontdesk.help_location_alt": {
        "ar": 'اخترت المكان الخطأ؟ اضغط «رجوع».',
        "en": 'Chose the wrong place? Tap “Back”.',
    },
    "frontdesk.help_phone": {
        "ar": '{progress}ما رقم الجوال الذي سجّلناه عند استلام سيارتك؟',
        "en": '{progress}What phone number did we register when we took your car?',
    },
    "frontdesk.help_phone_invalid": {
        "ar": 'لم نتعرف على الرقم. اكتبه كاملًا، مثل 05xxxxxxxx.',
        "en": "We couldn't read that number. Type it in full, like 05xxxxxxxx.",
    },
    "frontdesk.help_plate": {
        "ar": '{progress}ما رقم لوحة السيارة؟',
        "en": "{progress}What is the car's plate number?",
    },
    "frontdesk.help_sent": {
        "ar": 'وصلنا طلبك رقم {ref}. سيتحقق المشرف من هويتك عند نقطة التسليم، ثم تصلك تذكرتك على هذا الرقم لتطلب '
              'سيارتك.',
        "en": (
            "We have your request {ref}. A supervisor will check your identity at the pickup point, then "
            "your ticket will come to this number so you can request your car."
        ),
    },
    "frontdesk.support_open": {
        "ar": 'تفضل، اكتب رسالتك هنا وسيرد عليك أحد أفراد فريقنا في أقرب وقت. لإنهاء المحادثة اضغط «إنهاء المحادثة».',
        "en": 'Please type your message here and a member of our team will reply as soon as possible. '
              'To end the conversation, tap “End chat”.',
    },
    "frontdesk.support_received": {
        "ar": 'وصلت رسالتك، وسيرد عليك فريقنا قريبًا.',
        "en": 'Your message has reached us. Our team will reply soon.',
    },
    "frontdesk.support_ended": {
        "ar": 'تم إنهاء المحادثة، شكرًا لتواصلك معنا. كيف نقدر نخدمك؟',
        "en": 'The conversation has ended, thank you for contacting us. How can we help you?',
    },
    "frontdesk.choose": {
        "ar": 'اختر من الخيارات أعلاه، أو اكتب «القائمة» للبدء من جديد.',
        "en": 'Please choose one of the options above, or type “menu” to start again.',
    },
    "frontdesk.support_waiting": {
        "ar": "فريقنا مشغول حاليًا وسيرد عليك في أقرب وقت. إن كان الأمر عاجلًا فاكتب «القائمة» لخيارات أخرى.",
        "en": ("Our team is busy right now and will reply as soon as possible. "
               "If it is urgent, type “menu” for other options."),
    },
    "frontdesk.book_limit": {
        "ar": "وصلتنا طلباتك السابقة، وسيتواصل معك فريقنا قريبًا. للاستفسار اختر «تواصل معنا» من القائمة.",
        "en": ("We already have your earlier requests and our team will contact you soon. "
               "For questions, choose “Talk to us” from the menu."),
    },
    "frontdesk.reply": {
        "ar": '{text}',
        "en": '{text}',
    },
    # --- Guest -----------------------------------------------------------------------------
    "guest.ticket": {
        "ar": "استلمنا مركبتك ونقوم بركنها الآن. تذكرتك رقم {ticket} لدى {venue}. سنرسل لك صورتها عند اكتمال "
        "الركن. عندما تستعد للمغادرة اطلب مركبتك من هنا.",
        "en": "We have received your car and are parking it now. Your ticket is {ticket} at {venue}. We will send "
        "you a photo when it is parked. When you are ready to leave, request your car here.",
    },
    # Sent when the valet records the car parked, with the Request my car button. The photo version carries the car's
    # first drop-off photo as its image header; the text version is used when there is no photo to send.
    "guest.parked": {
        "ar": "تم ركن مركبتك. تذكرتك {ticket}. عندما تستعد للمغادرة اضغط «اطلب سيارتي».",
        "en": "Your car is parked. Ticket {ticket}. When you are ready to leave, tap “Request my car”.",
    },
    "guest.parked_photo": {
        "ar": "تم ركن مركبتك، وهذه صورتها. تذكرتك {ticket}. عندما تستعد للمغادرة اضغط «اطلب سيارتي».",
        "en": "Your car is parked; here is its photo. Ticket {ticket}. When you are ready to leave, tap “Request my "
        "car”.",
    },
    "guest.early_request": {
        "ar": "استلمنا طلبك. يجري استكمال ركن المركبة، وسنتابع طلب الإحضار فور جاهزيتها.",
        "en": "Request received. Parking is still being completed. Retrieval will proceed as soon as the vehicle "
        "is ready.",
    },
    "guest.queued": {
        "ar": "استلمنا طلبك لتذكرة {ticket}. طلبك في الانتظار، وسنخبرك عند بدء الإحضار.",
        "en": "Request received for ticket {ticket}. You are in the queue. We will notify you when retrieval starts.",
    },
    "guest.accepted": {
        "ar": "جارٍ إحضار مركبتك. سنخبرك عند وصولها إلى نقطة التسليم.",
        "en": "Your car is being retrieved. We will notify you when it reaches the pickup point.",
    },
    "guest.ready": {
        "ar": "مركبتك جاهزة عند {pickup_point}. أظهر رمز الاستلام {code} للموظف عند التسليم.",
        "en": "Your car is ready at {pickup_point}. Show collection code {code} to the attendant at handover.",
    },
    "guest.car_ready": {
        "ar": "مركبتك جاهزة عند {pickup_point}. أظهر رسالة التذكرة {ticket} للموظف عند الاستلام.",
        "en": "Your car is ready at {pickup_point}. Show ticket {ticket} to the attendant at pickup.",
    },
    "guest.delivered": {
        "ar": "تم تسليم مركبتك. رافقتك السلامة. كيف كانت خدمتنا؟",
        "en": "Your vehicle has been handed over. Safe travels. How was our service?",
    },
    "guest.poor_ack": {
        "ar": "نأسف لأن التجربة لم تكن بالمستوى المطلوب. أبلغنا المشرف بمتابعة ملاحظتك.",
        "en": "We are sorry the experience fell short. The supervisor has been notified to follow up.",
    },
    "guest.thanks": {"ar": "شكرًا لتقييمك.", "en": "Thank you for your feedback."},
    "guest.duplicate": {
        "ar": "طلبك مسجل بالفعل. الحالة الحالية: {status}.",
        "en": "Your request is already recorded. Current status: {status}.",
    },
    "guest.select_ticket": {
        "ar": "لديك أكثر من تذكرة نشطة. اختر المركبة المطلوبة:",
        "en": "You have more than one active ticket. Choose the vehicle:",
    },
    "guest.cancelled": {
        "ar": "تم إلغاء تذكرة {ticket}. إن كان لديك استفسار فتواصل مع فريق الخدمة.",
        "en": "Ticket {ticket} has been cancelled. Please contact the service team if you have any questions.",
    },
    "guest.withdrawn": {
        "ar": "أُلغي طلب إحضار مركبتك لتذكرة {ticket}، ومركبتك ما زالت مركونة بأمان. يمكنك طلبها مجددًا متى شئت.",
        "en": "Your retrieval request for ticket {ticket} was withdrawn. Your car is still safely parked; you can "
        "request it again any time.",
    },
    "guest.not_authorized": {
        "ar": "لا يمكن تنفيذ هذا الطلب من هذا الرقم. للمساعدة تواصل مع فريق الخدمة في الموقع.",
        "en": "This request cannot be made from this number. Please ask the service team on site for help.",
    },
    "guest.help": {
        "ar": "للمساعدة تواصل مع فريق الخدمة في الموقع، أو اطلب مركبتك من رسالة التذكرة.",
        "en": "For help, speak to the service team on site, or request your car from your ticket message.",
    },
    "guest.help_received": {
        "ar": "وصلت رسالتك إلى فريق الخدمة وسيتواصل معك أحد أفراده. لطلب مركبتك استخدم زر «اطلب سيارتي» في رسالة "
        "التذكرة.",
        "en": "Your message has reached the service team and someone will contact you. To request your car, use the "
        "“Request my car” button in your ticket message.",
    },
    "guest.no_active_ticket": {
        "ar": "لا توجد تذكرة نشطة مرتبطة بهذا الرقم. للمساعدة تواصل مع فريق الخدمة.",
        "en": "There is no active ticket linked to this number. Please ask the service team for help.",
    },
    # --- Valet -----------------------------------------------------------------------------
    "valet.shift_started": {
        "ar": "بدأت مناوبتك في {event}. هل أنت جاهز لاستقبال المهام؟",
        "en": "Your shift at {event} has started. Are you ready to receive tasks?",
    },
    "valet.available_ok": {"ar": "أنت الآن متاح لاستقبال المهام.", "en": "You are now available for tasks."},
    "valet.unavailable_ok": {"ar": "تم تسجيلك غير متاح. اضغط «جاهز» عند العودة.", "en": "You are marked unavailable. "
                             "Tap “Ready” when you are back."},
    "valet.break_pending": {
        "ar": "ستبدأ استراحتك بعد إنهاء مهمتك الحالية.",
        "en": "Your break will start after you finish your current task.",
    },
    "valet.not_on_shift": {
        "ar": "لا توجد لديك مناوبة نشطة. تواصل مع المشرف.",
        "en": "You do not have an active shift. Please contact your supervisor.",
    },
    "valet.busy": {
        "ar": "لديك مهمة جارية لتذكرة {ticket}. أنهِها أولاً.",
        "en": "You have a task in progress for ticket {ticket}. Finish it first.",
    },
    "valet.ask_phone": {
        "ar": "تذكرة جديدة {ticket}. أرسل رقم جوال الضيف مع رمز الدولة.",
        "en": "New ticket {ticket}. Send the guest's phone number with country code.",
    },
    "valet.phone_invalid": {
        "ar": "الرقم غير صحيح. أرسل رقم جوال الضيف مع رمز الدولة.",
        "en": "That number is not valid. Send the guest's phone number with country code.",
    },
    "valet.confirm_phone": {
        "ar": "تذكرة {ticket}: هل الرقم {masked} صحيح؟ سيستلم الضيف تذكرته وتحديثات الخدمة عليه.",
        "en": "Ticket {ticket}: is {masked} correct? The guest will receive their ticket and service updates there.",
    },
    "valet.ask_receipt": {
        "ar": "تذكرة {ticket}: هل ظهرت التذكرة على جوال الضيف؟",
        "en": "Ticket {ticket}: has the ticket appeared on the guest's phone?",
    },
    "valet.receipt_unconfirmed": {
        "ar": "سُجّل أن الضيف لم يستلم التذكرة؛ سيظهر ذلك للمشرف. أكمل الاستلام.",
        "en": "Recorded that the guest has not received the ticket; the supervisor will see it. Continue intake.",
    },
    "valet.ask_vehicle": {
        "ar": "تذكرة {ticket}: أرسل رقم اللوحة ووصفًا مختصرًا (اختياري)، مثال: ABC 1234 كامري بيضاء.",
        "en": "Ticket {ticket}: send the plate and an optional short description, e.g. ABC 1234 white Camry.",
    },
    "valet.ask_photos": {
        "ar": "تذكرة {ticket}: أرسل ٤ صور للمركبة (أمام، يمين، خلف، يسار) قبل تحريكها.",
        "en": "Ticket {ticket}: send 4 photos of the vehicle (front, right, rear, left) before moving it.",
    },
    "valet.photo_count": {
        "ar": "تذكرة {ticket}: استلمنا {count} من ٤ صور.",
        "en": "Ticket {ticket}: {count} of 4 photos received.",
    },
    "valet.ready_to_park": {
        "ar": "تذكرة {ticket}: اكتملت الصور. اضغط «بدء الركن» قبل تحريك المركبة.",
        "en": "Ticket {ticket}: photos complete. Tap “Start parking” before moving the vehicle.",
    },
    "valet.ask_location": {
        "ar": "تذكرة {ticket}: أين ركنت المركبة؟ أرسل رمز المنطقة ثم الموقع، مثال: A 12. المناطق: {zones}",
        "en": "Ticket {ticket}: where is the car parked? Send the zone code then the spot, e.g. A 12. Zones: {zones}",
    },
    "valet.location_invalid": {
        "ar": "رمز المنطقة غير معروف. المناطق: {zones}",
        "en": "Unknown zone code. Zones: {zones}",
    },
    "valet.ask_hook": {
        "ar": "تذكرة {ticket}: أرسل رقم خطاف المفتاح.",
        "en": "Ticket {ticket}: send the key hook number.",
    },
    "valet.hook_invalid": {
        "ar": "رقم الخطاف غير صحيح أو مشغول. أرسل رقمًا آخر.",
        "en": "That hook number is invalid or occupied. Send another number.",
    },
    "valet.parked_done": {
        "ar": "تم الركن — تذكرة {ticket}، {location}، المفتاح {hook}. شكرًا.",
        "en": "Parked — ticket {ticket}, {location}, key {hook}. Thank you.",
    },
    "valet.offer": {
        "ar": "مهمة إحضار — تذكرة {ticket}. {vehicle}. الموقع {location}، المفتاح {hook}. ينتهي العرض {expires}.",
        "en": "Retrieval task — ticket {ticket}. {vehicle}. Location {location}, key {hook}. Offer expires {expires}.",
    },
    "valet.assigned": {
        "ar": "تم إسنادها إليك. أحضر المفتاح والمركبة، ثم اضغط «السيارة جاهزة» عند نقطة التسليم.",
        "en": "Assigned to you. Fetch the key and the car, then tap “Car ready” at the pickup point.",
    },
    "valet.offer_released": {"ar": "تم تسجيل اعتذارك.", "en": "Declined."},
    "valet.relocation_offer": {
        "ar": "طلب نقل مركبة — تذكرة {ticket}. {vehicle}. الموقع الحالي {location}، المفتاح {hook}. السبب: {reason}. "
        "ينتهي العرض {expires}.",
        "en": "Move request — ticket {ticket}. {vehicle}. Now at {location}, key {hook}. Reason: {reason}. "
        "Offer expires {expires}.",
    },
    "valet.relocation_accepted": {
        "ar": "تذكرة {ticket}: النقل مسند إليك. انقل المركبة، ثم اضغط «تم النقل» وأرسل الموقع الجديد ورقم الخطاف.",
        "en": "Ticket {ticket}: the move is yours. Move the car, then tap “Moved” and send the new location and "
        "key hook.",
    },
    "valet.relocation_done": {
        "ar": "تم تسجيل النقل — تذكرة {ticket}، {location}، المفتاح {hook}. شكرًا.",
        "en": "Move recorded — ticket {ticket}, {location}, key {hook}. Thank you.",
    },
    "valet.relocation_cancelled": {
        "ar": "أُلغي طلب نقل التذكرة {ticket}. لا تنقل المركبة.",
        "en": "The move for ticket {ticket} was cancelled. Do not move the car.",
    },
    "valet.ask_code": {
        "ar": "تذكرة {ticket}: اطلب من الضيف رمز الاستلام وأرسله هنا.",
        "en": "Ticket {ticket}: ask the guest for the collection code and send it here.",
    },
    "valet.code_ok": {
        "ar": "الرمز صحيح لتذكرة {ticket} — {vehicle}. سلّم المركبة ثم اضغط «تم التسليم».",
        "en": "Code correct for ticket {ticket} — {vehicle}. Hand over the car, then tap “Delivered”.",
    },
    "valet.code_wrong": {
        "ar": "الرمز غير صحيح. المحاولات المتبقية: {remaining}.",
        "en": "Incorrect code. Attempts remaining: {remaining}.",
    },
    "valet.code_locked": {
        "ar": "تم إيقاف التحقق لهذه التذكرة. لا تسلّم المركبة — تواصل مع المشرف.",
        "en": "Verification is locked for this ticket. Do not hand over the car — contact the supervisor.",
    },
    "valet.delivered_done": {"ar": "تم التسليم لتذكرة {ticket}. شكرًا.", "en": "Ticket {ticket} delivered. Thank you."},
    "valet.handover_blocked": {
        "ar": "التسليم موقوف لهذه التذكرة. لا تسلّم المركبة — تواصل مع المشرف.",
        "en": "Handover is on hold for this ticket. Do not hand over the car — contact the supervisor.",
    },
    "valet.stale": {
        "ar": "هذه المهمة لم تعد مسندة إليك. راجع مهمتك الحالية قبل تحريك المركبة.",
        "en": "This task is no longer assigned to you. Check your current task before moving the vehicle.",
    },
    "valet.duplicate": {"ar": "تم تسجيل ذلك مسبقًا.", "en": "That was already recorded."},
    "valet.praise": {
        "ar": "قيّم ضيف تذكرة {ticket} الخدمة بأنها ممتازة. أحسنت!",
        "en": "The guest on ticket {ticket} rated the service excellent. Well done!",
    },
    "valet.custody_assigned": {
        "ar": "نُقلت إليك عهدة تذكرة {ticket}. المركبة: {vehicle_location}. المفتاح: {key_location}. أكّد الاستلام.",
        "en": "Custody of ticket {ticket} was transferred to you. Car: {vehicle_location}. Key: {key_location}. "
        "Confirm receipt.",
    },
    "valet.custody_released": {
        "ar": "حُلّت عهدة تذكرة {ticket} وأصبحت المهمة منتهية بالنسبة لك.",
        "en": "Custody of ticket {ticket} has been resolved; the task is closed for you.",
    },
    "valet.help": {
        "ar": "مهمتك الحالية: {current}. للأوامر: «مركبة جديدة»، «جاهز»، «استراحة». للمساعدة تواصل مع المشرف.",
        "en": "Current task: {current}. Commands: “New car”, “Ready”, “Break”. For help contact your supervisor.",
    },
    "valet.unknown_input": {
        "ar": "لم أفهم. اختر من الأزرار، أو أرسل «مساعدة».",
        "en": "I did not understand. Use the buttons, or send “Help”.",
    },
    "valet.photo_no_incident": {
        "ar": "لا توجد بلاغات مفتوحة على مهامك؛ لم تُحفظ الصورة. اطلب من المشرف فتح بلاغ أولاً.",
        "en": "There is no open incident on your tasks; the photo was not saved. Ask the supervisor to open one first.",
    },
    "valet.photo_choose_incident": {
        "ar": "اختر البلاغ الذي تخصه هذه الصورة:",
        "en": "Choose the incident this photo belongs to:",
    },
    "valet.photo_attached": {
        "ar": "حُفظت الصورة في البلاغ {incident}.",
        "en": "Photo saved to incident {incident}.",
    },
    "valet.cancelled": {
        "ar": "أُلغيت تذكرة {ticket} وأُنهيت مهمة الاستلام.",
        "en": "Ticket {ticket} was cancelled and the intake task closed.",
    },
}

# Approved WhatsApp templates and their variables in `{{1}}, {{2}}…` order, which is the order they appear in the
# wording in both languages (so no template needs {{2}} before {{1}}): the inventory the owner submits to Meta
# (docs/staging/whatsapp-onboarding.md, section C; a test keeps the two identical). The stored params are jsonb, which
# does not keep key order, so the Cloud request is built from this list, never from the stored order (B05-03).
TEMPLATE_PARAMS: dict[str, tuple[str, ...]] = {
    "guest.ticket": ("ticket", "venue"),
    "guest.parked": ("ticket",),
    "guest.parked_photo": ("ticket",),
    "guest.car_ready": ("pickup_point", "ticket"),
    "guest.ready": ("pickup_point", "code"),
    "guest.accepted": (),
    "guest.delivered": (),
    "guest.withdrawn": ("ticket",),
    "guest.cancelled": ("ticket",),
}

# Templates approved with an IMAGE header: the image goes with every send of them (section C of the onboarding guide).
TEMPLATE_IMAGE_HEADER: frozenset[str] = frozenset({"guest.parked_photo"})

BUTTONS: dict[str, dict[str, str]] = {
    "lang_ar": {"ar": "العربية", "en": "العربية"},
    "lang_en": {"ar": "English", "en": "English"},
    "menu_request": {"ar": "اطلب سيارتي الآن", "en": "Request my car now"},
    "menu_book": {"ar": "احجز سلّمهم", "en": "Book Sallimhum"},
    "menu_help": {"ar": "اطلب سيارتي", "en": "Request my car"},
    "menu_support": {"ar": "تواصل معنا", "en": "Talk to us"},
    "back": {"ar": "رجوع", "en": "Back"},
    "cancel": {"ar": "إلغاء", "en": "Cancel"},
    "edit": {"ar": "تعديل", "en": "Edit"},
    "end_chat": {"ar": "إنهاء المحادثة", "en": "End chat"},
    "flow_cta": {"ar": "تعبئة الحجز", "en": "Fill in booking"},
    "location_cta": {"ar": "إرسال الموقع", "en": "Send location"},
    "type_wedding": {"ar": "زواج", "en": "Wedding"},
    "type_conference": {"ar": "مؤتمر", "en": "Conference"},
    "type_party": {"ar": "حفلة خاصة", "en": "Private party"},
    "type_hospitality": {"ar": "فندق أو مطعم", "en": "Hotel or restaurant"},
    "type_other": {"ar": "أخرى", "en": "Other"},
    "cars_lt50": {"ar": "أقل من 50", "en": "Under 50"},
    "cars_50_150": {"ar": "50 – 150", "en": "50 – 150"},
    "cars_150_300": {"ar": "150 – 300", "en": "150 – 300"},
    "cars_300": {"ar": "أكثر من 300", "en": "Over 300"},
    "skip": {"ar": "تخطي", "en": "Skip"},
    "send": {"ar": "إرسال", "en": "Send"},
    "place_choice": {"ar": "{place}", "en": "{place}"},
    "choice": {"ar": "{title}", "en": "{title}"},  # a list row or button whose wording the flow supplies
    "place_other": {"ar": "مكان آخر", "en": "Another place"},
    "request_car": {"ar": "اطلب سيارتي", "en": "Request my car"},
    "rate_excellent": {"ar": "ممتازة", "en": "Excellent"},
    "rate_okay": {"ar": "عادية", "en": "Okay"},
    "rate_poor": {"ar": "سيئة", "en": "Poor"},
    "ready": {"ar": "جاهز", "en": "Ready"},
    "unavailable": {"ar": "غير متاح", "en": "Unavailable"},
    "confirm_phone": {"ar": "تأكيد الرقم", "en": "Confirm number"},
    "edit_phone": {"ar": "تعديل الرقم", "en": "Edit number"},
    "receipt_yes": {"ar": "نعم، استلمها", "en": "Yes, received"},
    "receipt_no": {"ar": "لم تصل", "en": "Not received"},
    "start_parking": {"ar": "بدء الركن", "en": "Start parking"},
    "accept": {"ar": "قبول", "en": "Accept"},
    "decline": {"ar": "اعتذار", "en": "Decline"},
    "car_ready": {"ar": "السيارة جاهزة", "en": "Car ready"},
    "moved": {"ar": "تم النقل", "en": "Moved"},
    "delivered": {"ar": "تم التسليم", "en": "Delivered"},
    "ack_custody": {"ar": "استلمت العهدة", "en": "Custody received"},
    "select_ticket": {"ar": "تذكرة {ticket}", "en": "Ticket {ticket}"},
    "select_incident": {"ar": "بلاغ {incident}", "en": "Incident {incident}"},
}

REQUEST_STATUS = {
    "WAITING_FOR_PARKING": {"ar": "يجري استكمال الركن", "en": "parking still in progress"},
    "QUEUED": {"ar": "في الانتظار", "en": "in the queue"},
    "OFFERED": {"ar": "في الانتظار", "en": "in the queue"},
    "ACCEPTED": {"ar": "جارٍ الإحضار", "en": "being retrieved"},
    "READY": {"ar": "جاهزة عند نقطة التسليم", "en": "ready at the pickup point"},
}


# Values that must read left to right inside either language (AT-38, R-19): wrapped in LEFT-TO-RIGHT ISOLATE ...
# POP DIRECTIONAL ISOLATE, so "#012" or a code inside Arabic text is never reordered by the surrounding text.
IDENTIFIER_PARAMS = ("ticket", "code")


def isolate_identifiers(params: dict) -> dict:
    return {k: (f"\u2066{v}\u2069" if k in IDENTIFIER_PARAMS and v not in (None, "") else v)
            for k, v in params.items()}


def render_text(template: str, language: str, params: dict, overrides: dict | None = None) -> str:
    """Approved wording overrides (admin configuration) change text only, never actions."""
    entry = (overrides or {}).get(template) or MESSAGES[template]
    return entry.get(language, entry["ar"]).format(**params)


# The list's open button (WhatsApp: ≤20 characters) when a menu has more than three options.
LIST_BUTTON = {"ar": "الخيارات", "en": "Options"}

# A list row's second line (WhatsApp: ≤72 characters), by button key (ADR-0020 amendment).
ROW_DESCRIPTIONS: dict[str, dict[str, str]] = {
    "menu_request": {"ar": "تذكرتك على هذا الرقم", "en": "Your ticket is on this number"},
    "menu_book": {"ar": "خدمة صف السيارات لمناسبتك", "en": "Valet parking for your event"},
    "menu_help": {"ar": "جوالي خارج الخدمة", "en": "My phone is off"},
    "menu_support": {"ar": "تحدّث مع فريقنا مباشرة", "en": "Chat with our team"},
    "choice": {"ar": "{desc}", "en": "{desc}"},
}

# Words the chat booking puts in its list rows (ADR-0020 amendment, 2026-12-12).
CHAT_WORDS: dict[str, dict[str, str]] = {
    "today": {"ar": "اليوم", "en": "Today"},
    "tomorrow": {"ar": "غدًا", "en": "Tomorrow"},
    "next_day": {"ar": "اليوم التالي", "en": "next day"},
    "fix_name": {"ar": "الاسم", "en": "Name"},
    "fix_type": {"ar": "نوع المناسبة", "en": "Event type"},
    "fix_place": {"ar": "المكان والموقع", "en": "Place and location"},
    "fix_date": {"ar": "التاريخ", "en": "Date"},
    "fix_time": {"ar": "الوقت", "en": "Time"},
    "fix_cars": {"ar": "عدد السيارات", "en": "Cars"},
    "fix_notes": {"ar": "ملاحظات", "en": "Notes"},
}


def chat_word(key: str, language: str) -> str:
    entry = CHAT_WORDS[key]
    return entry.get(language, entry["ar"])

# "Step 2 of 5" above each question of a front-desk journey.
PROGRESS = {"ar": "الخطوة {i} من {n}\n", "en": "Step {i} of {n}\n"}


def button_title(key: str, language: str, params: dict | None = None) -> str:
    entry = BUTTONS[key]
    return entry.get(language, entry["ar"]).format(**(params or {}))


def row_description(key: str, language: str, params: dict | None = None) -> str:
    entry = ROW_DESCRIPTIONS.get(key)
    if not entry:
        return ""
    try:
        return entry.get(language, entry["ar"]).format(**(params or {}))
    except KeyError:  # a row whose wording carries no second line
        return ""
