"""The customer bot's fixed texts (English, Malay, Chinese and Tamil; the JS-SEZ readiness check in English and Malay), the owner's bot settings and the reply type. Re-exported by webhooks.py."""
import os
import re

from .. import db, worktime

HELP = ("👋 Hi! Send what you need in a message or a voice note, and we will send you a quote.\n"
        "💬 For example: \"50 kg PLA, how much?\"\n🙋 To talk to a person, send /person.\n\n"  # an empty line only before the part for staff: webhooks.py cuts there
        "👷 Staff: forward a supplier PDF or photo to record its prices, or send a product photo with the caption /catalog.")
SORRY = "🙏 Sorry, we could not process that message. Our team will follow up."
VOICE_SORRY = "🎙️ Sorry, I could not hear that clearly. Please send the voice note again, or type your request."
# The fixed customer-facing strings, English and Malay (the owner picks the language, or "auto" follows the customer's words).
T = {"en": {"welcome": HELP, "help": HELP, "sorry": SORRY,
            "voice": VOICE_SORRY,
            "voice_full": "🎙️ Sorry, we cannot listen to voice notes right now. Please type your request, or send /person to talk to a person.",
            "voice_long": "🎙️ Sorry, that voice note is too long. Please keep it under 5 minutes, or type your request.",
            "no_prices": "🔍 We found no prices in that, so nothing was saved. Send a supplier price list or PDF, or a product photo with the caption /catalog.",
            "ask_laris": "\n\n💬 To ask the LARIS team something, send /support.",
            "noted": "👍 Noted, thank you. We will confirm {doc} with you shortly.",
            "received": "📥 Received {doc}; it is queued for review.", "doc": "your document",
            "thanks": "✅ Thanks, we received your enquiry ({doc}).\n🧾 We will send your quote shortly.",
            "ask_info": "📏 Thanks! To quote {items} we still need the size. Please reply with the width, height and unit (mm, cm, m, in or ft), for example 4 x 2 ft.",
            "ask_detail": "📝 Thanks! To quote this we also need: {items}. Please reply with those details.",
            "clarify": "🤔 Sorry, we could not tell what you need or how many.\n📦 We quote for: {names}.\n✏️ Please reply with the item and quantity.\n🙋 To talk to a person, send /person.",
            "person": "🙋 A person on our team will answer you here.\n🤖 To go back to automatic answers, send /start.",
            "after": "🌙 We are closed right now. We will reply when we open.",
            "holiday": "🏖️ We are closed until {to} and will reply when we are back.",
            "notice": "Privacy notice: to answer your enquiry and prepare your quote we collect your name, your chat number or ID, the messages and voice notes you send, "
                      "and the quotes we prepare for you. Giving us this is voluntary, but we cannot quote without it. Chat text is kept for {days} days; quotes are kept as business records. "
                      "Voice notes are transcribed and the audio is not kept by us. The business and its team can see your data. The services that run our chat, "
                      "AI reading, email and hosting process it for us, and some of them are outside Malaysia.{dpo}\n"
                      "Your choices: send /mydata for a copy of your data, /forget to ask us to erase it, or tell us here to correct it or to limit how we use it. "
                      "Send /privacy to read this again.",
            "ask_profile": "👤 Before we prepare your quote, please reply with your name and phone number, for example: Ah Seng 012-3456789",
            "ask_profile_again": "📞 Sorry, we could not find a phone number. Please reply with your name and phone number, for example: Ah Seng 012-3456789",
            "profile_ok": "🤝 Thank you, {name}.",
            "limit": "🙋 Thanks for your message. Our assistant is at its limit for now, so a person on the team will reply to you.",
            "dpo": " For questions, contact our data protection contact: {who}.",
            "agree": "To continue, reply YES.", "agreed": "Thank you. Please send your request.",
            "forget": "We received your request. The business will confirm after checking quotes it must keep.",
            "erased": "Your data has been erased.",
            "kept": "The business could not erase your data because it must keep some records.{dpo}",
            "mydata": "A copy of the data we hold about you.",
            "mydata_fail": "Sorry, we could not send your data file. Please try again later or contact the business."},
     "ms": {"welcome": "👋 Hai! Hantar apa yang anda perlukan dalam mesej atau nota suara, dan kami akan hantar sebut harga.\n"
                       "💬 Contohnya: \"50 kg PLA, berapa harga?\"\n🙋 Untuk bercakap dengan orang, hantar /person.\n\n"
                       "👷 Staf: majukan PDF atau gambar pembekal untuk merekod harganya, atau hantar gambar produk dengan kapsyen /catalog.",
            "no_prices": "🔍 Tiada harga dijumpai, jadi tiada apa yang disimpan. Hantar senarai harga atau PDF pembekal, atau gambar produk dengan kapsyen /catalog.",
            "ask_laris": "\n\n💬 Untuk bertanya kepada pasukan LARIS, hantar /support.",
            "sorry": "🙏 Maaf, kami tidak dapat memproses mesej itu. Pasukan kami akan menghubungi anda.",
            "voice": "🎙️ Maaf, saya tidak dapat mendengar nota suara itu dengan jelas. Sila hantar semula, atau taip permintaan anda.",
            "voice_full": "🎙️ Maaf, kami tidak dapat mendengar nota suara buat masa ini. Sila taip permintaan anda, atau hantar /person untuk bercakap dengan orang.",
            "voice_long": "🎙️ Maaf, nota suara itu terlalu panjang. Sila hadkan kepada bawah 5 minit, atau taip permintaan anda.",
            "noted": "👍 Baik, terima kasih. Kami akan sahkan {doc} dengan anda tidak lama lagi.",
            "received": "📥 {doc} telah diterima dan sedang menunggu semakan.", "doc": "Dokumen anda",
            "thanks": "✅ Terima kasih, pertanyaan anda ({doc}) telah kami terima.\n🧾 Kami akan hantar sebut harga tidak lama lagi.",
            "ask_info": "📏 Terima kasih! Untuk memberi sebut harga bagi {items}, kami masih perlukan saiz. Sila balas dengan lebar, tinggi dan unit (mm, cm, m, in atau ft), contohnya 4 x 2 ft.",
            "ask_detail": "📝 Terima kasih! Untuk sebut harga ini kami juga perlukan: {items}. Sila balas dengan butiran tersebut.",
            "clarify": "🤔 Maaf, kami tidak pasti apa yang anda perlukan atau berapa banyak.\n📦 Kami beri sebut harga untuk: {names}.\n✏️ Sila balas dengan item dan kuantiti.\n🙋 Untuk bercakap dengan orang, hantar /person.",
            "person": "🙋 Seorang daripada pasukan kami akan membalas anda di sini.\n🤖 Untuk kembali kepada jawapan automatik, hantar /start.",
            "after": "🌙 Kami sudah tutup sekarang. Kami akan balas apabila kedai dibuka semula.",
            "holiday": "🏖️ Kami tutup hingga {to} dan akan balas apabila kami kembali.",
            "notice": "Notis privasi: untuk menjawab pertanyaan anda dan menyediakan sebut harga, kami mengumpul nama anda, nombor atau ID sembang anda, mesej dan nota suara "
                      "yang anda hantar, serta sebut harga yang kami sediakan untuk anda. Memberi maklumat ini adalah sukarela, tetapi kami tidak dapat memberi sebut harga tanpanya. "
                      "Teks sembang disimpan selama {days} hari; sebut harga disimpan sebagai rekod perniagaan. Nota suara ditranskripsi dan audio tidak disimpan oleh kami. "
                      "Perniagaan ini dan pasukannya boleh melihat data anda. Perkhidmatan yang menjalankan sembang, bacaan AI, e-mel dan pengehosan kami memprosesnya "
                      "bagi pihak kami, dan sebahagiannya berada di luar Malaysia.{dpo}\n"
                      "Pilihan anda: hantar /mydata untuk salinan data anda, /forget untuk meminta kami memadamnya, atau beritahu kami di sini untuk membetulkannya "
                      "atau menghadkan cara kami menggunakannya. Hantar /privacy untuk baca semula.",
            "ask_profile": "👤 Sebelum kami sediakan sebut harga, sila balas dengan nama dan nombor telefon anda, contohnya: Ah Seng 012-3456789",
            "ask_profile_again": "📞 Maaf, kami tidak jumpa nombor telefon. Sila balas dengan nama dan nombor telefon anda, contohnya: Ah Seng 012-3456789",
            "profile_ok": "🤝 Terima kasih, {name}.",
            "limit": "🙋 Terima kasih atas mesej anda. Pembantu kami telah mencapai had buat masa ini, jadi seseorang daripada pasukan akan membalas anda.",
            "dpo": " Untuk pertanyaan, hubungi pegawai perlindungan data kami: {who}.",
            "agree": "Untuk meneruskan, balas YA.", "agreed": "Terima kasih. Sila hantar permintaan anda.",
            "forget": "Kami telah menerima permintaan anda. Perniagaan akan mengesahkan selepas menyemak sebut harga yang mesti disimpan.",
            "erased": "Data anda telah dipadam.",
            "kept": "Perniagaan tidak dapat memadam data anda kerana ada rekod yang mesti disimpan.{dpo}",
            "mydata": "Salinan data anda yang kami simpan.",
            "mydata_fail": "Maaf, kami tidak dapat menghantar fail data anda. Sila cuba lagi nanti atau hubungi perniagaan."}}
T["ms"]["help"] = T["ms"]["welcome"]
# Chinese and Tamil: the everyday replies only. The privacy notice, the data-protection contact, the erase refusal and the YES/YA consent prompt stay in
# English (the notice also goes out in Malay) until a lawyer and a native reader have checked a translation; every other key falls back to English.
T["zh"] = {**T["en"],
           "welcome": "👋 您好！请用文字或语音留言告诉我们您需要什么，我们会发送报价给您。\n💬 例如：“50 公斤 PLA，多少钱？”\n🙋 想和真人沟通，请发送 /person。\n\n👷 员工：转发供应商的 PDF 或照片以记录价格，或发送产品照片并加上说明 /catalog。",
           "no_prices": "🔍 没有找到价格，因此未保存任何内容。请发送供应商价格表或 PDF，或发送产品照片并加上说明 /catalog。",
           "ask_laris": "\n\n💬 想联系 LARIS 团队，请发送 /support。",
           "sorry": "🙏 抱歉，我们无法处理这条消息。我们的团队会跟进。",
           "voice": "🎙️ 抱歉，我没能听清这条语音。请重新发送语音，或直接输入您的需求。",
           "voice_full": "🎙️ 抱歉，我们暂时无法收听语音。请直接输入您的需求，或发送 /person 与真人沟通。",
           "voice_long": "🎙️ 抱歉，这条语音太长了。请控制在 5 分钟以内，或直接输入您的需求。",
           "noted": "👍 好的，谢谢。我们很快会与您确认 {doc}。",
           "received": "📥 已收到 {doc}，正在等待审核。", "doc": "您的文件",
           "thanks": "✅ 谢谢，我们已收到您的询价（{doc}）。\n🧾 我们很快会发送报价。",
           "ask_info": "📏 谢谢！要为 {items} 报价，我们还需要尺寸。请回复宽度、高度和单位（mm、cm、m、in 或 ft），例如 4 x 2 ft。",
           "ask_detail": "📝 谢谢！要为此报价，我们还需要：{items}。请回复这些信息。",
           "clarify": "🤔 抱歉，我们不确定您需要什么或要多少。\n📦 我们可以报价的有：{names}。\n✏️ 请回复项目和数量。\n🙋 想和真人沟通，请发送 /person。",
           "person": "🙋 我们的团队成员会在这里回复您。\n🤖 如需恢复自动回复，请发送 /start。",
           "after": "🌙 我们现在已休息，营业后会尽快回复您。",
           "holiday": "🏖️ 我们休息至 {to}，回来后会尽快回复您。",
           "ask_profile": "👤 在为您准备报价之前，请回复您的姓名和电话号码，例如：Ah Seng 012-3456789",
           "ask_profile_again": "📞 抱歉，我们没有找到电话号码。请回复您的姓名和电话号码，例如：Ah Seng 012-3456789",
           "profile_ok": "🤝 谢谢，{name}。",
           "limit": "🙋 感谢您的留言。我们的助手暂时已达上限，团队成员会尽快回复您。",
           "forget": "我们已收到您的请求。商家会在核对必须保留的报价后确认。",
           "erased": "您的数据已被删除。",
           "mydata": "这是我们持有的您的数据副本。",
           "mydata_fail": "抱歉，我们无法发送您的数据文件。请稍后再试，或联系商家。"}
T["zh"]["help"] = T["zh"]["welcome"]
T["ta"] = {**T["en"],
           "welcome": "👋 வணக்கம்! உங்களுக்குத் தேவையானதை செய்தியாகவோ குரல் பதிவாகவோ அனுப்புங்கள், நாங்கள் விலைப்புள்ளி அனுப்புவோம்.\n💬 எடுத்துக்காட்டு: \"50 கிலோ PLA, விலை எவ்வளவு?\"\n🙋 ஒருவருடன் பேச, /person என அனுப்புங்கள்.\n\n"
                      "👷 ஊழியர்கள்: விலைகளைப் பதிவு செய்ய விநியோகஸ்தரின் PDF அல்லது படத்தை அனுப்புங்கள், அல்லது தயாரிப்புப் படத்தை /catalog என்ற தலைப்புடன் அனுப்புங்கள்.",
           "no_prices": "🔍 அதில் விலைகள் எதுவும் இல்லை, எனவே எதுவும் சேமிக்கப்படவில்லை. விநியோகஸ்தரின் விலைப் பட்டியல் அல்லது PDF ஐ, அல்லது /catalog என்ற தலைப்புடன் தயாரிப்புப் படத்தை அனுப்புங்கள்.",
           "ask_laris": "\n\n💬 LARIS குழுவிடம் கேட்க, /support என அனுப்புங்கள்.",
           "sorry": "🙏 மன்னிக்கவும், அந்தச் செய்தியைச் செயலாக்க முடியவில்லை. எங்கள் குழு உங்களைத் தொடர்புகொள்ளும்.",
           "voice": "🎙️ மன்னிக்கவும், குரல் பதிவு தெளிவாகக் கேட்கவில்லை. தயவுசெய்து மீண்டும் அனுப்புங்கள் அல்லது உங்கள் கோரிக்கையை எழுதுங்கள்.",
           "voice_full": "🎙️ மன்னிக்கவும், இப்போது குரல் பதிவுகளைக் கேட்க முடியவில்லை. உங்கள் தேவையைத் தட்டச்சு செய்யுங்கள், அல்லது ஒருவருடன் பேச /person என அனுப்புங்கள்.",
           "voice_long": "🎙️ மன்னிக்கவும், அந்தக் குரல் பதிவு மிக நீளமானது. 5 நிமிடத்திற்குள் அனுப்புங்கள், அல்லது உங்கள் தேவையைத் தட்டச்சு செய்யுங்கள்.",
           "noted": "👍 சரி, நன்றி. {doc} பற்றி விரைவில் உங்களுடன் உறுதிசெய்வோம்.",
           "received": "📥 {doc} பெறப்பட்டது; மதிப்பாய்வுக்காகக் காத்திருக்கிறது.", "doc": "உங்கள் ஆவணம்",
           "thanks": "✅ நன்றி, உங்கள் விசாரணை ({doc}) எங்களுக்குக் கிடைத்தது.\n🧾 விரைவில் விலைப்புள்ளி அனுப்புவோம்.",
           "ask_info": "📏 நன்றி! {items} க்கு விலைப்புள்ளி தர எங்களுக்கு அளவு தேவை. தயவுசெய்து அகலம், உயரம், அலகு (mm, cm, m, in அல்லது ft) ஆகியவற்றுடன் பதிலளியுங்கள், எ.கா. 4 x 2 ft.",
           "ask_detail": "📝 நன்றி! இதற்கு விலைப்புள்ளி தர எங்களுக்கு இவையும் தேவை: {items}. தயவுசெய்து அந்த விவரங்களைப் பதிலளிக்கவும்.",
           "clarify": "🤔 மன்னிக்கவும், உங்களுக்கு என்ன, எத்தனை தேவை என்று புரியவில்லை.\n📦 நாங்கள் விலைப்புள்ளி தருபவை: {names}.\n✏️ பொருளும் எண்ணிக்கையும் குறிப்பிட்டு பதிலளியுங்கள்.\n🙋 ஒருவருடன் பேச, /person என அனுப்புங்கள்.",
           "person": "🙋 எங்கள் குழுவில் ஒருவர் இங்கே உங்களுக்குப் பதிலளிப்பார்.\n🤖 தானியங்கி பதில்களுக்குத் திரும்ப /start என அனுப்புங்கள்.",
           "after": "🌙 இப்போது நாங்கள் மூடியுள்ளோம். திறந்ததும் பதிலளிப்போம்.",
           "holiday": "🏖️ {to} வரை மூடியிருப்போம், திரும்பியதும் பதிலளிப்போம்.",
           "ask_profile": "👤 விலைப்புள்ளி தயாரிக்கும் முன், உங்கள் பெயரையும் தொலைபேசி எண்ணையும் அனுப்புங்கள், எ.கா: Ah Seng 012-3456789",
           "ask_profile_again": "📞 மன்னிக்கவும், தொலைபேசி எண் கிடைக்கவில்லை. உங்கள் பெயரையும் தொலைபேசி எண்ணையும் அனுப்புங்கள், எ.கா: Ah Seng 012-3456789",
           "profile_ok": "🤝 நன்றி, {name}.",
           "limit": "🙋 உங்கள் செய்திக்கு நன்றி. எங்கள் உதவியாளர் தற்போது வரம்பை எட்டியுள்ளார், எனவே குழுவில் ஒருவர் உங்களுக்குப் பதிலளிப்பார்.",
           "forget": "உங்கள் கோரிக்கை கிடைத்தது. வைத்திருக்க வேண்டிய விலைப்புள்ளிகளைச் சரிபார்த்த பின் வணிகம் உறுதிப்படுத்தும்.",
           "erased": "உங்கள் தரவு அழிக்கப்பட்டது.",
           "mydata": "எங்களிடம் உள்ள உங்கள் தரவின் நகல்.",
           "mydata_fail": "மன்னிக்கவும், உங்கள் தரவுக் கோப்பை அனுப்ப முடியவில்லை. பின்னர் முயலுங்கள் அல்லது வணிகத்தைத் தொடர்புகொள்ளுங்கள்."}
T["ta"]["help"] = T["ta"]["welcome"]
# The JS-SEZ readiness check (src/api/chat_check.py): English (/ready) and Malay (/siap) only, one language per check. q_<key> is the question with
# one line on why buyers ask (the "why" lines follow web/src/Readiness.tsx); fix_<key> is the next step named when that key is a gap.
CHECK = {"en": {"button": "📋 Check JS-SEZ readiness",
                "intro": "📋 \x02JS-SEZ readiness check\x03\n10 quick questions on selling to big buyers in the Johor-Singapore Special Economic Zone.\n\n"
                         "👇 Tap Yes, No or Not sure.\n🔒 No account needed, and your name and number are not kept with your answers.\n✋ Send /forget to stop.",
                "n": "\x02Question {n} of {total}\x03", "yes": "✅ Yes", "no": "❌ No", "unsure": "🤔 Not sure", "tap": "👇 Please tap Yes, No or Not sure.",
                "q_sst": "Is your SST in order: registered with an SST number, or you have checked that you do not need to register?\n"
                         "💡 Why buyers ask: they check that your tax documents are correct before they add you as a supplier.",
                "q_einvoice": "Do you have your e-invoice details ready: tax number (TIN), business activity code (MSIC), state and postcode?\n"
                              "💡 Why buyers ask: large buyers need suppliers whose invoices can go through MyInvois.",
                "q_quote_speed": "Do you usually send a written quote within one day of being asked?\n"
                                 "💡 Why buyers ask: a buyer comparing suppliers often takes the first complete quote.",
                "q_on_time": "Do you write down the promised delivery date of each order, and deliver on time at least 9 times out of 10?\n"
                             "💡 Why buyers ask: a delivery record is one of the first things a supply-chain team asks for.",
                "q_chain": "For every order, do you give a delivery order, an invoice and a receipt?\n"
                           "💡 Why buyers ask: they check the paper trail from quote and order to delivery order, invoice and receipt.",
                "q_terms": "Do your quotes state your payment terms in writing, for example 30 days or a 50% deposit?\n"
                           "💡 Why buyers ask: they need your terms in writing before they raise a purchase order.",
                "q_pdpa": "Have you named one person who handles personal data, with an email or phone number?\n"
                          "💡 Why buyers ask: multinationals ask who handles personal data.",
                "q_waste": "Do you write down your waste or electricity use every month?\n"
                           "💡 Why buyers ask: buyers with ESG reporting ask suppliers for basic waste and energy figures.",
                "q_sgd": "Can you give a quote in Singapore dollars (SGD) and say which exchange rate you used?\n"
                         "💡 Why buyers ask: Singapore buyers compare prices in their own currency.",
                "q_docs": "Do you have the documents buyers ask for: SSM registration, a bank letter and business insurance?\n"
                          "💡 Why buyers ask: they need them to register you as a supplier.",
                "fix_sst": "SST: check whether you must register (MySST portal); if you must, register and print your SST number on quotes and invoices.",
                "fix_einvoice": "E-invoice details: get your TIN from MyTax and your MSIC code from your SSM details, and keep them with your state and postcode.",
                "fix_quote_speed": "Quote speed: keep a price list for your usual jobs so you can send a written quote the same day.",
                "fix_on_time": "On-time delivery: write the promised date on every order and tick it off when delivered, so you can show your record.",
                "fix_chain": "Paperwork: issue a delivery order, an invoice and a receipt for every order, numbered in sequence.",
                "fix_terms": "Payment terms: add one line to every quote, for example \"50% deposit, balance 30 days after delivery\".",
                "fix_pdpa": "Data protection contact: name one person (it can be you) and put their email or phone on your quotes.",
                "fix_waste": "Waste and energy: each month, note your electricity use (kWh) from the bill and roughly how much material you threw away.",
                "fix_sgd": "Quoting in SGD: pick an exchange rate, write it and its date on the quote, and show SGD beside the ringgit price.",
                "fix_docs": "Supplier documents: keep a current SSM printout, a bank confirmation letter and your insurance certificate in one folder, ready to send.",
                "district": "📍 Last question, and optional: which district is your business in?", "tap_district": "Please tap a district, or Skip.",
                "d_johor_bahru": "Johor Bahru", "d_kulai": "Kulai", "d_pontian": "Pontian", "d_kota_tinggi": "Kota Tinggi", "d_batu_pahat": "Batu Pahat",
                "d_muar": "Muar", "d_other": "Other", "skip": "⏭️ Skip",
                "score": "🏁 \x02Your JS-SEZ readiness: {score} out of {total}.\x03", "gaps": "🔧 The most important gaps to fix first:",
                "none": "🎉 You answered Yes to every question. Keep the documents ready to show a buyer.",
                "signup": "🚀 LARIS can check these from your real quotes, orders and invoices. Free to start: {url}\nThis is a self-check, not a certification.",
                "dropped": "Your unfinished readiness check was discarded."},
         "ms": {"button": "📋 Semak kesediaan JS-SEZ",
                "intro": "📋 \x02Semakan kesediaan JS-SEZ\x03\n10 soalan ringkas tentang menjual kepada pembeli besar di Zon Ekonomi Khas Johor-Singapura.\n\n"
                         "👇 Tekan Ya, Tidak atau Tidak pasti.\n🔒 Tiada akaun diperlukan, dan nama serta nombor anda tidak disimpan bersama jawapan anda.\n✋ Hantar /forget untuk berhenti.",
                "n": "\x02Soalan {n} daripada {total}\x03", "yes": "✅ Ya", "no": "❌ Tidak", "unsure": "🤔 Tidak pasti", "tap": "👇 Sila tekan Ya, Tidak atau Tidak pasti.",
                "q_sst": "Adakah SST anda teratur: berdaftar dengan nombor SST, atau anda sudah semak bahawa anda tidak perlu mendaftar?\n"
                         "💡 Kenapa pembeli tanya: mereka menyemak dokumen cukai anda betul sebelum menerima anda sebagai pembekal.",
                "q_einvoice": "Adakah butiran e-invois anda sedia: nombor cukai (TIN), kod aktiviti perniagaan (MSIC), negeri dan poskod?\n"
                              "💡 Kenapa pembeli tanya: pembeli besar memerlukan pembekal yang invoisnya boleh melalui MyInvois.",
                "q_quote_speed": "Adakah anda biasanya menghantar sebut harga bertulis dalam masa satu hari selepas diminta?\n"
                                 "💡 Kenapa pembeli tanya: pembeli yang membandingkan pembekal selalunya mengambil sebut harga lengkap yang pertama.",
                "q_on_time": "Adakah anda mencatat tarikh hantar yang dijanjikan bagi setiap pesanan, dan menghantar tepat masa sekurang-kurangnya 9 daripada 10 kali?\n"
                             "💡 Kenapa pembeli tanya: rekod penghantaran antara perkara pertama yang ditanya pasukan rantaian bekalan.",
                "q_chain": "Bagi setiap pesanan, adakah anda memberi nota hantar, invois dan resit?\n"
                           "💡 Kenapa pembeli tanya: mereka menyemak jejak dokumen daripada sebut harga dan pesanan hingga nota hantar, invois dan resit.",
                "q_terms": "Adakah sebut harga anda menyatakan terma bayaran secara bertulis, contohnya 30 hari atau deposit 50%?\n"
                           "💡 Kenapa pembeli tanya: mereka perlukan terma bertulis sebelum mengeluarkan pesanan belian.",
                "q_pdpa": "Adakah anda sudah menamakan seorang yang mengurus data peribadi, dengan e-mel atau nombor telefon?\n"
                          "💡 Kenapa pembeli tanya: syarikat multinasional bertanya siapa mengurus data peribadi.",
                "q_waste": "Adakah anda mencatat sisa atau penggunaan elektrik anda setiap bulan?\n"
                           "💡 Kenapa pembeli tanya: pembeli yang membuat laporan ESG meminta angka asas sisa dan tenaga daripada pembekal.",
                "q_sgd": "Bolehkah anda memberi sebut harga dalam dolar Singapura (SGD) dan menyatakan kadar pertukaran yang digunakan?\n"
                         "💡 Kenapa pembeli tanya: pembeli Singapura membandingkan harga dalam mata wang mereka.",
                "q_docs": "Adakah anda mempunyai dokumen yang diminta pembeli: pendaftaran SSM, surat pengesahan bank dan insurans perniagaan?\n"
                          "💡 Kenapa pembeli tanya: mereka memerlukannya untuk mendaftarkan anda sebagai pembekal.",
                "fix_sst": "SST: semak sama ada anda wajib mendaftar (portal MySST); jika wajib, daftar dan cetak nombor SST pada sebut harga dan invois.",
                "fix_einvoice": "Butiran e-invois: dapatkan TIN daripada MyTax dan kod MSIC daripada maklumat SSM anda, dan simpan bersama negeri dan poskod.",
                "fix_quote_speed": "Kelajuan sebut harga: sediakan senarai harga untuk kerja biasa supaya anda boleh menghantar sebut harga bertulis pada hari yang sama.",
                "fix_on_time": "Penghantaran tepat masa: tulis tarikh yang dijanjikan pada setiap pesanan dan tandakan apabila dihantar, supaya anda boleh tunjuk rekod anda.",
                "fix_chain": "Dokumen: keluarkan nota hantar, invois dan resit bagi setiap pesanan, bernombor mengikut turutan.",
                "fix_terms": "Terma bayaran: tambah satu baris pada setiap sebut harga, contohnya \"Deposit 50%, baki 30 hari selepas penghantaran\".",
                "fix_pdpa": "Pegawai perlindungan data: namakan seorang (boleh jadi anda sendiri) dan letakkan e-mel atau telefonnya pada sebut harga.",
                "fix_waste": "Sisa dan tenaga: setiap bulan, catat penggunaan elektrik (kWh) daripada bil dan anggaran bahan yang dibuang.",
                "fix_sgd": "Sebut harga SGD: pilih kadar pertukaran, tulis kadar dan tarikhnya pada sebut harga, dan tunjukkan SGD di sebelah harga ringgit.",
                "fix_docs": "Dokumen pembekal: simpan cetakan SSM terkini, surat pengesahan bank dan sijil insurans dalam satu folder, sedia untuk dihantar.",
                "district": "📍 Soalan terakhir, tidak wajib: perniagaan anda di daerah mana?", "tap_district": "Sila tekan satu daerah, atau Langkau.",
                "d_johor_bahru": "Johor Bahru", "d_kulai": "Kulai", "d_pontian": "Pontian", "d_kota_tinggi": "Kota Tinggi", "d_batu_pahat": "Batu Pahat",
                "d_muar": "Muar", "d_other": "Lain-lain", "skip": "⏭️ Langkau",
                "score": "🏁 \x02Kesediaan JS-SEZ anda: {score} daripada {total}.\x03", "gaps": "🔧 Jurang paling penting untuk dibaiki dahulu:",
                "none": "🎉 Anda menjawab Ya untuk setiap soalan. Simpan dokumen sedia untuk ditunjukkan kepada pembeli.",
                "signup": "🚀 LARIS boleh menyemak perkara ini daripada sebut harga, pesanan dan invois sebenar anda. Percuma untuk bermula: {url}\n"
                          "Ini semakan kendiri, bukan pensijilan.",
                "dropped": "Semakan kesediaan anda yang belum selesai telah dibuang."}}
SORRYS = {t[k] for t in T.values() for k in ("sorry", "voice")}
MALAY = {"nak", "ada", "tak", "tidak", "berapa", "tolong", "harga", "boleh", "saya", "kita", "kami", "terima", "kasih", "mahu", "hendak", "tempah", "sila", "untuk"}
# The shop's opening hours. enabled False = open 24 hours, every day; week and holidays: see worktime._spans
AH = {"enabled": False, "message": "", "week": worktime.week_of("09:00", "18:00", range(1, 8)), "holidays": []}
NO_ROW = {"welcome": None, "help": None, "language": "auto", "quick_replies": [], "after_hours": AH, "reactions": True}


class Reply(str):
    """Reply text that also carries a Telegram reply keyboard (the /start welcome), or a file to send with the text as its caption
    (document = (bytes, file name, text to send instead if the file cannot be sent))."""
    markup = None
    document = None


def bot_settings(conn, tid, bot_id=None) -> dict:
    """The owner's customisation of the customer bot (tenant_bot_settings); no row = the defaults. bot_id: one of several bots, which may have words of its own."""
    own = bot_id and conn.execute("select welcome, help, language from telegram_more_bots where bot_id=%s and tenant_id=%s", (bot_id, tid)).fetchone()
    if own:
        return {**bot_settings(conn, tid), **{k: v for k, v in own.items() if v}}
    row = conn.execute("select welcome, help, language, quick_replies, after_hours, reactions from tenant_bot_settings where tenant_id=%s", (tid,)).fetchone()
    if not row:
        return NO_ROW
    ah = {**AH, **row["after_hours"]}
    if "open" in ah:  # saved before 28 December 2026: one opening time for all days
        ah["week"] = worktime.week_of(ah.pop("open"), ah.pop("close", "18:00"), ah.pop("days", range(1, 8)))
    return {**row, "after_hours": ah}


def hours_of(cfg: dict) -> dict:
    """What worktime counts with: the shop's week, or all day every day, and its holidays."""
    ah = cfg["after_hours"]
    return {"week": ah["week"] if ah["enabled"] else worktime.ALWAYS, "holidays": ah["holidays"], "zone": db.tz()}


def _lang(cfg, text) -> str:
    if cfg["language"] != "auto":
        return cfg["language"]
    text = text or ""
    if re.search(r"[\u4e00-\u9fff]", text):  # Chinese characters, then Tamil script, then Malay words; anything else is English
        return "zh"
    if re.search(r"[\u0b80-\u0bff]", text):
        return "ta"
    return "ms" if MALAY & set(re.findall(r"[a-z]+", text.lower())) else "en"


def dpo_line(conn, tid, lang) -> str:
    """The data protection contact for a customer-facing text, or "" when the owner has not set one."""
    row = conn.execute("select dpo_name, dpo_email, dpo_phone from tenant_privacy where tenant_id=%s", (tid,)).fetchone()
    who = ", ".join(x for x in (row or {}).values() if x)
    return T[lang]["dpo"].format(who=who) if who else ""


def notice_text(conn, tid) -> str:
    """The privacy notice in both national languages at once (Act 709 s.7(3): Malay and English), English first."""
    days = os.environ.get("RETENTION_DAYS", "180")
    return "\n\n".join(T[l]["notice"].format(dpo=dpo_line(conn, tid, l), days=days) for l in ("en", "ms"))
