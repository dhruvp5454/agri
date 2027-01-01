"""Multilingual agricultural Q&A engine for the public Farmer Voice Mitra bot.

Supports:
1. Live LLM completions via `ai_engine.assistant.provider` whenever `OPENAI_API_KEY`
   (or any OpenAI-compatible provider such as Gemini / Groq) is configured.
2. A broad, fuzzy-matching offline knowledge engine across 25+ Gujarat & Indian
   farming topics in Gujarati, Hindi, English, and Romanized Gujarati/Hinglish.
"""
from __future__ import annotations

from difflib import SequenceMatcher
import re
from typing import Iterable, Mapping

from ai_engine.assistant import knowledge, provider

SUPPORTED_LANGUAGES = ("gu", "hi", "en")

STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "can", "do", "does",
    "for", "from", "give", "how", "i", "in", "is", "it", "ke", "ki", "ko",
    "kya", "me", "my", "na", "ne", "no", "nu", "of", "on", "or", "please",
    "se", "tell", "the", "to", "what", "when", "where", "which", "who",
    "why", "with", "you", "your", "che", "chhe", "su", "shu", "hu", "ane",
    "મા", "માં", "ના", "ની", "નું", "ને", "થી", "છે", "શું", "કેવી", "રીતે",
    "में", "का", "की", "के", "को", "से", "है", "हैं", "क्या", "कैसे", "और",
}

TOPICS: list[dict[str, object]] = [
    {
        "id": "greeting",
        "keywords": (
            "hello", "hi", "hey", "namaste", "namaskar", "kem cho", "kem chho",
            "majama", "help", "who are you", "kon cho", "su kare", "kya kar sakte",
            "નમસ્તે", "કેમ છો", "મદદ", "नमस्ते", "मदद", "कैसे हो",
        ),
        "answers": {
            "gu": (
                "🙏 **નમસ્તે ખેડૂત મિત્ર! હું AgriSathi AI મિત્ર છું.**\n\n"
                "તમે મને ખેતીનો કોઈપણ પ્રશ્ન પૂછી શકો છો:\n"
                "• **પાક અને રોગ:** કપાસ, મગફળી, જીરૂ, ઘઉં, ડુંગળી, બટાકા, ટામેટા, કેરી, કેળા\n"
                "• **ખાતર અને જમીન:** NPK, યુરિયા, DAP, માટી પરીક્ષણ, ઓર્ગેનિક/જીવામૃત\n"
                "• **પાણી અને બાંધકામ:** કૂવો (Kuvo), ટપક સિંચાઈ, કોલ્ડ સ્ટોરેજ, સોલાર પંપ\n"
                "• **યોજના અને ભાવ:** PM-KUSUM, PM-KISAN, પાક વીમો, KCC લોન, APMC મંડી ભાવ\n\n"
                "તમારા પાકનું નામ અને સમસ્યા લખો અથવા માઈક દબાવીને બોલો!"
            ),
            "hi": (
                "🙏 **नमस्ते किसान मित्र! मैं AgriSathi AI मित्र हूँ।**\n\n"
                "आप मुझसे खेती से जुड़ा कोई भी सवाल पूछ सकते हैं:\n"
                "• **फसल व रोग:** कपास, मूंगफली, जीरा, गेहूं, प्याज, आलू, टमाटर, धान\n"
                "• **खाद व मिट्टी:** यूरिया, DAP, NPK, मिट्टी जांच, जैविक/जीवामृत\n"
                "• **सिंचाई व निर्माण:** कुआं लागत, ड्रिप सिंचाई, कोल्ड स्टोरेज, सोलर पंप\n"
                "• **सरकारी योजना व भाव:** PM-KUSUM, PM-KISAN, फसल बीमा, KCC, मंडी भाव\n\n"
                "अपनी फसल का नाम और समस्या लिखें या माइक से बोलें!"
            ),
            "en": (
                "🙏 **Hello Farmer Friend! I am AgriSathi AI Mitra.**\n\n"
                "You can ask me about anything in farming:\n"
                "• **Crops & Pests:** Cotton, Groundnut, Cumin, Wheat, Onion, Tomato, Mango, Banana\n"
                "• **Soil & Fertilizers:** Urea, DAP, NPK doses, Soil pH, Vermicompost\n"
                "• **Farm Infra:** Well (Kuvo) cost, Drip irrigation, Cold storage, Solar pumps\n"
                "• **Schemes & Rates:** PM-KUSUM, PM-KISAN, PMFBY insurance, KCC loan, APMC prices\n\n"
                "Type your crop name and question, or tap the mic button to speak!"
            ),
        },
    },
    {
        "id": "cotton_pest",
        "keywords": (
            "cotton", "kapas", "bollworm", "pink bollworm", "iyad", "gulabi iyad",
            "sundi", "gulabi sundi", "કપાસ", "ઇયળ", "ગુલાબી ઇયળ", "कपास", "सुंडी",
        ),
        "answers": {
            "gu": (
                "🌱 **કપાસમાં ગુલાબી ઇયળ (Pink Bollworm) અને જીવાત નિયંત્રણ:**\n\n"
                "1. **મોનિટરિંગ:** પ્રતિ એકર ૫ ફેરોમોન ટ્રેપ લગાવો. જો સતત ૩ દિવસ દરરોજ ૮+ પતંગિયા પકડાય તો તરત છંટકાવ કરો.\n"
                "2. **જૈવિક ઉપાય:** ૫% લીંબોળી અર્ક (NSKE) અથવા ૧૦,૦૦૦ ppm નીમ ઓઇલ ૨૫-૩૦ મિલી પ્રતિ ૧૫ લીટર પંપમાં છાંટો.\n"
                "3. **રાસાયણિક દવા:** પ્રોફેનોફોસ ૫૦% EC (૩૦-૩૫ મિલી) અથવા એમામેક્ટીન બેન્ઝોએટ ૫% SG (૭ ગ્રામ) પ્રતિ ૧૫ લીટર પંપ.\n"
                "⚠️ કપાસની વીણી પછી ડાંખળા જમીનમાં ઊંડા ખેડી દો."
            ),
            "hi": (
                "🌱 **कपास में गुलाबी सुंडी (Pink Bollworm) नियंत्रण:**\n\n"
                "1. **निगरानी:** प्रति एकड़ 5 फेरोमोन ट्रैप लगाएं। लगातार 3 दिन 8 से अधिक पतंगे आने पर उपचार करें।\n"
                "2. **जैविक उपाय:** 5% नीम बीज अर्क (NSKE) या नीम तेल (10,000 ppm) 30 ml प्रति 15L पंप से छिड़कें।\n"
                "3. **दवा:** प्रोफेनोफॉस 50% EC (30 ml) या इमामेक्टिन बेंजोएट 5% SG (7 g) प्रति 15L पंप में उपयोग करें।"
            ),
            "en": (
                "🌱 **Cotton Pink Bollworm & Pest Management:**\n\n"
                "1. **Monitoring:** Place 5 pheromone traps/acre. Act when catches reach 8+ moths/trap/night for 3 nights.\n"
                "2. **Bio Control:** Spray 5% NSKE or Neem Oil (10,000 ppm @ 2-3 ml/L).\n"
                "3. **Chemical Spray:** Spray Profenofos 50% EC (30 ml/15L pump) or Emamectin Benzoate 5% SG (7 g/15L pump).\n"
                "⚠️ Avoid early synthetic pyrethroids and confirm severe outbreaks with your local KVK."
            ),
        },
    },
    {
        "id": "sucking_pests",
        "keywords": (
            "whitefly", "safed makhi", "jassid", "aphid", "thrips", "mite", "molo",
            "chusiyu", "chusia", "tadtadiya", "સફેદ માખી", "ચૂસિયા", "મોલો", "થ્રીપ્સ",
            "તડતડિયા", "સફેદ", "सफेद मक्खी", "माहू", "थ्रिप्स",
        ),
        "answers": {
            "gu": (
                "🪰 **સફેદ માખી, મોલોમશી, થ્રીપ્સ અને ચૂસિયા જીવાત નિયંત્રણ:**\n\n"
                "1. **ટ્રેપ:** પ્રતિ એકર ૧૦-૧૨ પીળા (સફેદ માખી માટે) અને વાદળી (થ્રીપ્સ માટે) ચીકણા ટ્રેપ લગાવો.\n"
                "2. **પ્રથમ ઉપાય:** ૧૫ લીટર પાણીમાં ૩૫-૪૦ મિલી લીમડાનું તેલ મિક્સ કરી પાનની નીચેની બાજુએ છંટકાવ કરો.\n"
                "3. **દવા:** ફ્લોનિકામિડ ૫૦% WG (૬ ગ્રામ) અથવા ઇમિડાક્લોપ્રિડ ૧૭.૮% SL (૫-૭ મિલી) અથવા ડાયફેન્થિયુરોન (૨૦ ગ્રામ) પ્રતિ પંપ. (થ્રીપ્સ માટે સ્પીનોસેડ ૬ મિલી).\n"
                "☀️ છંટકાવ સવારે વહેલા અથવા સાંજે ઠંડા સમયે કરવો."
            ),
            "hi": (
                "🪰 **सफेद मक्खी, माहू व थ्रिप्स (रस चूसक कीट) नियंत्रण:**\n\n"
                "1. प्रति एकड़ 10-12 पीले (सफेद मक्खी) व नीले (थ्रिप्स) चिपचिपे ट्रैप लगाएं।\n"
                "2. नीम का तेल (3 ml/लीटर) पत्तियों की निचली सतह पर छिड़कें।\n"
                "3. अधिक प्रकोप में फ्लोनिकामिड 50% WG (6 g) या डायफेंथियूरॉन 50% WP (20 g) प्रति 15L पंप सुबह/शाम छिड़कें।"
            ),
            "en": (
                "🪰 **Whitefly, Aphids, Thrips & Sucking Pest Control:**\n\n"
                "1. **Traps:** Install 10-12 Yellow Sticky Traps (whitefly/aphids) & Blue Sticky Traps (thrips) per acre.\n"
                "2. **First Spray:** Neem Oil (3 ml/L) covering the underside of leaves.\n"
                "3. **Targeted Spray:** Flonicamid 50% WG (6 g/15L) or Diafenthiuron 50% WP (20 g/15L). Spray early morning or late afternoon."
            ),
        },
    },
    {
        "id": "leaf_disease",
        "keywords": (
            "yellow", "yellowing", "leaf spot", "blight", "wilt", "fungus", "rust",
            "powdery", "pilu", "pila", "suko", "sukaro", "rog", "bimari", "dava",
            "પીળા", "પાન પીળા", "સુકારો", "ફૂગ", "ટપકા", "રોગ", "દવા", "पीला", "झुलसा", "रोग", "फफूंद",
        ),
        "answers": {
            "gu": (
                "🍃 **પાન પીળા પડવા, ટપકા (Blight) અને સુકારો (Wilt) નિવારણ:**\n\n"
                "• **પાન પીળા પડવાના મુખ્ય કારણો:**\n"
                "  1. *નીચેના જૂના પાન પીળા:* નાઇટ્રોજન (યુરિયા) કે મેગ્નેશિયમની ઉણપ.\n"
                "  2. *ઉપરના નવા પાન પીળા:* લોહ (Iron/Ferrous) અથવા સલ્ફરની ઉણપ — ચિલેટેડ Fe/Zn મિશ્રણ ૧ ગ્રામ/લીટર છાંટો.\n"
                "  3. *પાણી ભરાવો:* વધુ પિયત/વરસાદથી મૂળમાં ઓક્સિજન ઘટે ત્યારે તરત પાણી નિકાલ કરો.\n"
                "• **ફૂગ અને સુકારા માટે:** મૂળ પાસે ટ્રાઇકોડર્મા (૨.૫ કિલો/હેક્ટર છાણિયા ખાતર સાથે) અથવા જરૂર જણાય તો કાર્બેન્ડાઝીમ/કોપર ઓક્સીક્લોરાઇડ (૨.૫ ગ્રામ/લીટર) ડ્રેન્ચિંગ કરો.\n"
                "📸 ચોક્કસ રોગ જાણવા AgriSathi ડેશબોર્ડમાં **Photo Disease Detection** અથવા KVK નો સંપર્ક કરો."
            ),
            "hi": (
                "🍃 **पत्ते पीले पड़ना, झुलसा (Blight) और उकठा (Wilt) उपचार:**\n\n"
                "• **नीचे के पुराने पत्ते पीले:** नाइट्रोजन की कमी या जलभराव — पानी निकालें और संतुलित यूरिया दें।\n"
                "• **ऊपर के नए पत्ते पीले:** आयरन/सल्फर की कमी — चिलेटेड जिंक+फेरस (1 g/लीटर) का छिड़काव करें।\n"
                "• **पत्ती धब्बा / झुलसा (फफूंद):** मैन्कोज़ेब (2.5 g/लीटर) या कॉपर ऑक्सीक्लोराइड छिड़कें।\n"
                "• **जड़ गलन / उकठा:** जड़ों के पास ट्राइकोडर्मा जैविक खाद के साथ डालें।"
            ),
            "en": (
                "🍃 **Leaf Yellowing, Blight & Wilt Diagnosis:**\n\n"
                "• **Old lower leaves yellowing:** Nitrogen/Mg deficiency or waterlogging (drain excess water first).\n"
                "• **New top leaves yellowing:** Iron (Fe) or Zinc (Zn) deficiency — foliar spray Chelated Fe/Zn @ 1 g/L.\n"
                "• **Fungal leaf spots / blight:** Spray Mancozeb or Copper Oxychloride (2.5 g/L).\n"
                "• **Root wilt:** Apply *Trichoderma viride* enriched FYM near roots, or confirm on-site with your KVK plant clinic."
            ),
        },
    },
    {
        "id": "groundnut",
        "keywords": (
            "groundnut", "peanut", "magfali", "mungfali", "tikka", "white grub", "munda",
            "મગફળી", "મુંડા", "ટીક્કા", "मूंगफली",
        ),
        "answers": {
            "gu": (
                "🥜 **મગફળી (Groundnut) ખેતી અને રોગ-જીવાત માર્ગદર્શન:**\n\n"
                "• **મુખ્ય જાતો:** GG-20, GJG-22, GJG-32, TAG-24.\n"
                "• **ખાતર (એકર દીઠ):** વાવણી સમયે DAP ૨૫ કિલો + પોટાશ ૧૫ કિલો + જીપ્સમ (ચિરોડી) ૧૫૦-૨૦૦ કિલો (દાણા સારા ભરાય અને તેલ વધે).\n"
                "• **મુંડા (White Grub) નિયંત્રણ:** મેટારાઇઝિયમ એનિસોપ્લી ૨.૫ કિલો/એકર અથવા ક્લોરપાયરીફોસ ૨૦% EC પિયત સાથે આપો.\n"
                "• **ટીક્કા રોગ (પાનના ટપકા):** હેક્ઝાકોનાઝોલ ૧.૫ મિલી અથવા મેન્કોઝેબ ૨.૫ ગ્રામ પ્રતિ લીટર પાણીમાં છાંટો."
            ),
            "hi": (
                "🥜 **मूंगफली (Groundnut) की उन्नत देखरेख:**\n\n"
                "• **किस्में:** GG-20, GJG-22, TAG-24।\n"
                "• **खाद व जिप्सम:** बुवाई के समय 25 kg DAP + 15 kg MOP प्रति एकड़ दें। फूल आने/सुई बैठने पर 150 kg/एकड़ जिप्सम अवश्य डालें।\n"
                "• **टिक्का रोग:** मैन्कोज़ेब (2.5 g/L) या हेक्साकोनाजोल (1.5 ml/L) का छिड़काव करें।\n"
                "• **सफेद लट (White Grub):** सिंचाई के साथ मेटाराइजियम या क्लोरपायरीफॉस दें।"
            ),
            "en": (
                "🥜 **Groundnut (Magfali) Best Practices:**\n\n"
                "• **Popular Varieties:** GG-20, GJG-22, GJG-32, TAG-24.\n"
                "• **Key Nutrient:** Apply Gypsum @ 150-200 kg/acre at flowering/pegging for healthy pod filling and higher oil content.\n"
                "• **Tikka Leaf Spot:** Spray Hexaconazole (1.5 ml/L) or Mancozeb (2.5 g/L).\n"
                "• **White Grub:** Drench *Metarhizium anisopliae* (2.5 kg/acre) or soil-apply recommended larvicide with irrigation."
            ),
        },
    },
    {
        "id": "cumin_spices",
        "keywords": (
            "cumin", "jeera", "jiru", "variyali", "fennel", "coriander", "dhana", "unjha",
            "જીરૂ", "જીરુ", "વરિયાળી", "ધાણા", "કાળીયો", "जीरा", "सौंफ", "धनिया",
        ),
        "answers": {
            "gu": (
                "🌿 **જીરૂ (Cumin), વરિયાળી અને ધાણાની ખેતી:**\n\n"
                "• **જીરૂ વાવેતર:** નવેમ્બર ૧ થી ૨૦ (ઠંડુ હવામાન જરૂરી). બિયારણ દર ૫-૬ કિલો/એકર.\n"
                "• **કાળીયો રોગ (Alternaria Blight) અને ભૂકી છારો:** વાદળછાયું વાતાવરણ હોય ત્યારે તરત જ **મેન્કોઝેબ ૨.૫ ગ્રામ/લીટર** અથવા **એઝોક્સીસ્ટ્રોબિન + ટેબુકોનાઝોલ** છાંટો. ભૂકી છારા માટે દ્રાવ્ય સલ્ફર (૩ ગ્રામ/લીટર) ઉત્તમ છે.\n"
                "• **પિયત:** જીરૂમાં વધુ પાણી ન ભરાય તેનું ખાસ ધ્યાન રાખો — હળવું ટપક કે ફુવારા પિયત શ્રેષ્ઠ છે.\n"
                "• **ઊંઝા મંડી ભાવ:** જીરૂના તાજા ભાવ જોવા AgriSathi ના Mandi Prices વિભાગની મુલાકાત લો."
            ),
            "hi": (
                "🌿 **जीरा (Cumin), सौंफ और धनिया देखरेख:**\n\n"
                "• **बुवाई व बीज:** नवंबर पहला पखवाड़ा सर्वोत्तम, बीज दर 5-6 kg/एकड़।\n"
                "• **झुलसा / कालिया रोग (Blight):** बादल छाने या ओस पड़ने पर मैन्कोज़ेब (2.5 g/L) का सुरक्षात्मक छिड़काव करें।\n"
                "• **छाछ्या रोग (Powdery Mildew):** घुलनशील सल्फर (3 g/L) छिड़कें।\n"
                "• **सिंचाई:** खेत में पानी जमा न होने दें; हल्की फव्वारा सिंचाई सबसे सुरक्षित है।"
            ),
            "en": (
                "🌿 **Cumin (Jeera), Fennel & Coriander Care:**\n\n"
                "• **Sowing Window:** Early-to-mid November (5-6 kg seed/acre treated with Trichoderma or Thiram).\n"
                "• **Alternaria Blight Protection:** Before/during cloudy weather, spray Mancozeb (2.5 g/L).\n"
                "• **Powdery Mildew:** Spray Wettable Sulphur (3 g/L).\n"
                "• **Water Rule:** Cumin hates waterlogging — use light sprinkler/drip irrigation only."
            ),
        },
    },
    {
        "id": "wheat",
        "keywords": (
            "wheat", "gehu", "ghaun", "ghau", "gw496", "cri stage",
            "ઘઉં", "ઘઉ", "गेहूं",
        ),
        "answers": {
            "gu": (
                "🌾 **ઘઉં (Wheat) વાવેતર, ખાતર અને પિયત માર્ગદર્શન:**\n\n"
                "• **વાવણીનો સમય:** ૧૫ થી ૨૫ નવેમ્બર. જાતો: GW-496, GW-322, GW-366, સુપર-૪૦૮.\n"
                "• **બિયારણ:** ૪૦-૪૫ કિલો/એકર (થાયરમ ૨ ગ્રામ/કિલો પટ આપી વાવો).\n"
                "• **પ્રથમ અને મહત્વનું પિયત:** વાવણી પછી **૨૧ દિવસે** (મુગટ મૂળ ફૂટવા - CRI Stage) ખાસ આપવું, ત્યારબાદ દર ૧૫-૨૦ દિવસે પિયત.\n"
                "• **ખાતર (એકર):** વાવણી સમયે ૨૫ કિલો DAP + ૨૦ કિલો યુરિયા; ૨૧ દિવસે અને ૪૫ દિવસે ૨૫-૨૫ કિલો યુરિયા."
            ),
            "hi": (
                "🌾 **गेहूं की उन्नत खेती व सिंचाई:**\n\n"
                "• **बुवाई व किस्में:** 15-25 नवंबर उत्तम। GW-496, GW-322, HD-2967 (40-45 kg बीज/एकड़)।\n"
                "• **पहला पानी (CRI अवस्था):** बुवाई के ठीक **21 दिन बाद** पहला पानी और 25 kg यूरिया अवश्य दें।\n"
                "• **संपूर्ण खाद:** बुवाई पर 50 kg DAP + 20 kg MOP प्रति एकड़, फिर दो किस्तों में यूरिया दें।"
            ),
            "en": (
                "🌾 **Wheat Cultivation & Irrigation Guide:**\n\n"
                "• **Ideal Sowing:** Nov 15-25. Varieties: GW-496, GW-322, GW-366 (40-45 kg seed/acre).\n"
                "• **Critical First Watering:** Irrigate at **21 days (CRI stage)** and top-dress half of the remaining Urea.\n"
                "• **Fertilizer:** Basal DAP + Potash at sowing, remaining Nitrogen split at 21 and 45 days."
            ),
        },
    },
    {
        "id": "cereals",
        "keywords": (
            "rice", "paddy", "dangar", "dhan", "bajra", "bajri", "maize", "makai",
            "jowar", "sugarcane", "sherdi", "ડાંગર", "બાજરી", "મકાઈ", "જુવાર", "શેરડી",
            "धान", "बाजरा", "मक्का", "गन्ना",
        ),
        "answers": {
            "gu": (
                "🌽 **ડાંગર, બાજરી, મકાઈ અને શેરડી માટે ખાસ ટિપ્સ:**\n\n"
                "• **ડાંગર (Paddy):** રોપણી પછી ૧૦-૧૫ દિવસે ઝીંક સલ્ફેટ (૧૦ કિલો/એકર) આપવાથી પાન લાલ/પીળા પડતા અટકે છે.\n"
                "• **મકાઈ/બાજરી:** લશ્કરી ઇયળ (Fall Armyworm) માટે **એમામેક્ટીન બેન્ઝોએટ ૫% SG** (૫ ગ્રામ/૧૫ લી) છોડની ડૂંખમાં છાંટો.\n"
                "• **શેરડી:** પટ્ટી પદ્ધતિ (Pair Row) અને ટપક સિંચાઈથી ૪૦% પાણી બચે છે અને ઉત્પાદન ૧.૫ ગણું વધે છે."
            ),
            "hi": (
                "🌽 **धान, बाजरा, मक्का और गन्ना सलाह:**\n\n"
                "• **धान (Paddy):** रोपाई के 15 दिन में जिंक सल्फेट (10 kg/एकड़) देने से खैरा रोग नहीं लगता।\n"
                "• **मक्का/बाजरा:** फॉल आर्मीवर्म (सुंडी) के लिए इमामेक्टिन बेंजोएट (5 g/15L) पौधे के गोभ में छिड़कें।\n"
                "• **गन्ना:** ट्रेंच विधि व ड्रिप सिंचाई से पैदावार और चीनी की मात्रा दोनों बढ़ती हैं।"
            ),
            "en": (
                "🌽 **Paddy, Bajra, Maize & Sugarcane Tips:**\n\n"
                "• **Paddy:** Apply Zinc Sulphate (10 kg/acre) within 15-20 days after transplanting to prevent Khaira yellowing.\n"
                "• **Maize/Bajra:** Watch for Fall Armyworm in the whorl; spot-spray Emamectin Benzoate 5% SG (0.4 g/L).\n"
                "• **Sugarcane:** Paired-row planting with inline drip cuts water use by 40% and simplifies fertigation."
            ),
        },
    },
    {
        "id": "pulses_oilseeds",
        "keywords": (
            "soybean", "soyabean", "chana", "gram", "tuver", "toor", "pigeonpea",
            "moong", "mag", "mustard", "raydo", "castor", "eranda", "sesame", "tal", "til",
            "સોયાબીન", "ચણા", "તુવેર", "મગ", "રાયડો", "એરંડા", "તલ",
            "सोयाबीन", "चना", "अरहर", "तुअर", "मूंग", "सरसों", "अरंडी", "तिल",
        ),
        "answers": {
            "gu": (
                "🫘 **કઠોળ અને તેલીબિયાં (ચણા, તુવેર, સોયાબીન, રાયડો, એરંડા, તલ):**\n\n"
                "• **બિયારણ ઉપચાર:** વાવણી પહેલાં **રાઈઝોબિયમ કલ્ચર + PSB** નો પટ આપવાથી મૂળમાં ગાંઠો વધે છે અને ખાતર ખર્ચ ૨૫% ઘટે છે.\n"
                "• **ચણા અને તુવેર:** ફૂલ અવસ્થાએ ડૂંખ કાપવી (Nipping) થી વધુ ફૂટા અને શીંગો આવે છે. પોડ બોરર ઇયળ માટે ફેરોમોન ટ્રેપ + NPV કે એમામેક્ટીન છાંટો.\n"
                "• **રાયડો અને એરંડા:** સલ્ફર (ગંધક) ૧૫-૨૦ કિલો/એકર આપવાથી દાણામાં તેલનું પ્રમાણ વધે છે."
            ),
            "hi": (
                "🫘 **दलहन व तिलहन (चना, अरहर, सोयाबीन, सरसों, अरंडी, तिल):**\n\n"
                "• **बीजोपचार:** बुवाई से पहले राइजोबियम और ट्राइकोडर्मा का उपचार जरूर करें।\n"
                "• **चना/तुअर:** फली छेदक सुंडी के लिए फेरोमोन ट्रैप लगाएं व 5% नीम अर्क या इमामेक्टिन बेंजोएट छिड़कें।\n"
                "• **सरसों/तिल:** बुवाई पर सल्फर (15-20 kg/एकड़) डालने से दानों में तेल की मात्रा बढ़ती है।"
            ),
            "en": (
                "🫘 **Pulses & Oilseeds (Gram, Pigeonpea, Soybean, Mustard, Castor, Sesame):**\n\n"
                "• **Seed Treatment:** Inoculate pulses with *Rhizobium* + PSB before sowing to save ~25% Nitrogen.\n"
                "• **Gram & Pigeonpea:** Monitor for Pod Borer with pheromone traps; spray 5% NSKE or Emamectin Benzoate at early instar.\n"
                "• **Mustard & Castor:** Add Sulphur (15-20 kg/acre) basally to boost seed weight and oil %."
            ),
        },
    },
    {
        "id": "vegetables",
        "keywords": (
            "onion", "dungli", "kanda", "potato", "bataka", "aloo", "tomato", "tameta",
            "chilli", "marcha", "mirch", "brinjal", "ringan", "vegetable", "shakbhaji",
            "ડુંગળી", "બટાકા", "ટામેટા", "મરચા", "રીંગણ", "શાકભાજી",
            "प्याज", "आलू", "टमाटर", "मिर्च", "बैंगन", "सब्जी",
        ),
        "answers": {
            "gu": (
                "🍅 **શાકભાજી (ડુંગળી, બટાકા, ટામેટા, મરચા, રીંગણ) માર્ગદર્શન:**\n\n"
                "• **ડુંગળી અને મરચા:** થ્રીપ્સ (પાના વળવા/કૂકડ) માટે **ફિપ્રોનિલ ૫% SC** (૩૦ મિલી/પંપ) અથવા **સ્પીનોસેડ** સાથે લીમડાનું તેલ છાંટો.\n"
                "• **ટામેટા અને બટાકા:** આગોતરા/પાછોતરા સુકારા (Early/Late Blight) થી બચવા ભેજવાળા હવામાનમાં મેન્કોઝેબ અથવા મેટાલેક્સિલ+મેન્કોઝેબ (૨.૫ ગ્રામ/લી) છાંટો.\n"
                "• **લાંબો સંગ્રહ:** ડુંગળી/બટાકા બગડતા અટકાવવા અમારા **Cold Storage Solutions** માં ખર્ચ અને સબસિડી ચેક કરો."
            ),
            "hi": (
                "🍅 **सब्जी खेती (प्याज, आलू, टमाटर, मिर्च, बैंगन) सलाह:**\n\n"
                "• **प्याज और मिर्च:** थ्रिप्स व पत्ती मरोड़ से बचाव हेतु नीले चिपचिपे ट्रैप + फिप्रोनिल 5% SC (2 ml/L) छिड़कें।\n"
                "• **आलू व टमाटर:** झुलसा (Blight) रोग की रोकथाम के लिए नमी बढ़ने पर मैन्कोज़ेब (2.5 g/L) का छिड़काव करें।\n"
                "• **भंडारण:** प्याज-आलू सड़ने से बचाने के लिए हमारे **Cold Storage** कैलकुलेटर में 40% सब्सिडी देखें।"
            ),
            "en": (
                "🍅 **Vegetables (Onion, Potato, Tomato, Chilli, Brinjal) Guide:**\n\n"
                "• **Onion & Chilli Leaf Curl/Thrips:** Use Blue Sticky Traps + Fipronil 5% SC (2 ml/L) or Neem Oil rotation.\n"
                "• **Tomato & Potato Blight:** During humid/cool mornings, spray preventive Mancozeb (2.5 g/L).\n"
                "• **Reduce Spoilage:** Check AgriSathi's **Cold Storage** tool to estimate mini cold room costs and NHB 40% subsidy."
            ),
        },
    },
    {
        "id": "horticulture_fruits",
        "keywords": (
            "mango", "keri", "aam", "kesar", "banana", "kela", "kel", "pomegranate",
            "dadam", "papaya", "papaiya", "lemon", "limbu", "fruit", "bagayat",
            "કેરી", "કેળા", "દાડમ", "પપૈયા", "લીંબુ", "બાગાયત", "आम", "केला", "अनार", "पपीता", "नींबू",
        ),
        "answers": {
            "gu": (
                "🥭 **બાગાયતી પાકો (કેરી, કેળા, દાડમ, પપૈયા, લીંબુ) સલાહ:**\n\n"
                "• **આંબો (કેસર કેરી):** મોર ફૂટવાના સમયે મધિયા (Hopper) અને ભૂકી છારા માટે ઇમિડાક્લોપ્રિડ + દ્રાવ્ય સલ્ફર છાંટો. ફળ ખરતા અટકાવવા NAA (પ્લાનોફિક્સ) નો યોગ્ય છંટકાવ મદદરૂપ થાય છે.\n"
                "• **કેળા અને પપૈયા:** ટપક સિંચાઈ દ્વારા પાણીમાં દ્રાવ્ય ખાતર (૧૯:૧૯:૧૯ અને ૦:૦:૫૦) આપવાથી લૂમ મોટી અને ચમકદાર બને છે.\n"
                "• **બાગાયતી સહાય:** ટપક, ક્રોપ કવર અને મીની કોલ્ડ રૂમ માટે iKhedut / NHB સબસિડી અમારા **Subsidies** પેજ પર ઉપલબ્ધ છે."
            ),
            "hi": (
                "🥭 **बागवानी फसलें (आम, केला, अनार, पपीता, नींबू):**\n\n"
                "• **आम:** बौर आने पर भुनगा (Hopper) व चूर्णिल आसिता के लिए सल्फर + इमिडाक्लोप्रिड का संतुलित छिड़काव करें।\n"
                "• **केला व अनार:** ड्रिप फर्टिगेशन (पानी में घुलनशील NPK) से फल का आकार व गुणवत्ता बेहतर होती है।\n"
                "• **सरकारी अनुदान:** बागवानी के लिए 40-55% सब्सिडी की जानकारी **Subsidies** सेक्शन में देखें।"
            ),
            "en": (
                "🥭 **Horticulture (Mango, Banana, Pomegranate, Papaya, Lemon):**\n\n"
                "• **Mango:** Manage hoppers & powdery mildew at panicle emergence with recommended Imidacloprid + Wettable Sulphur.\n"
                "• **Banana & Pomegranate:** Water-soluble NPK (19:19:19 -> 0:0:50) via drip fertigation boosts bunch/fruit weight.\n"
                "• **NHB & State Subsidies:** Check **Subsidies** & **Cold Storage** tools for horticulture support up to 40-55%."
            ),
        },
    },
    {
        "id": "fertilizer_npk",
        "keywords": (
            "fertilizer", "khatar", "khad", "urea", "dap", "npk", "potash", "mop",
            "ssp", "zinc", "sulphur", "boron", "nano urea", "dose", "ખાતર", "યુરિયા",
            "ડીએપી", "પોટાશ", "ખાતર કેટલું", "खाद", "उर्वरक", "यूरिया", "डीएसपी",
        ),
        "answers": {
            "gu": (
                "🧪 **ખાતર વ્યવસ્થાપન (યુરિયા, DAP, NPK અને સૂક્ષ્મ તત્વો):**\n\n"
                "• **મૂળ નિયમ:** બધું ખાતર એકસાથે ન આપો!\n"
                "  1. **પાયાનું ખાતર (વાવણી વખતે):** પૂરેપૂરું ફોસ્ફરસ (DAP/SSP) અને પોટાશ (MOP) + ૧/૩ નાઇટ્રોજન.\n"
                "  2. **પૂરક ખાતર (Top Dressing):** બાકીનો યુરિયા ૨-૩ હપ્તામાં (વાવણી પછી ૨૫-૩૦ દિવસે અને ફૂલ અવસ્થાએ) આપવો.\n"
                "• **ઉનાળુ/ખરીફ અંદાજ (એકર દીઠ):** ૧૫-૨૫ કિલો DAP, ૧૫ કિલો પોટાશ, ૨૫-૪૦ કિલો યુરિયા (પાક મુજબ).\n"
                "• **નેનો યુરિયા:** ૨ થી ૪ મિલી/લીટર પાણીમાં ભેળવી ૩૦-૩૫ દિવસે છંટકાવ કરવાથી દાણાદાર યુરિયાનો ખર્ચ અડધો કરી શકાય.\n"
                "📊 ચોક્કસ ગણતરી માટે **Services -> Input Planner** વાપરો."
            ),
            "hi": (
                "🧪 **खाद एवं उर्वरक संतुलन (यूरिया, DAP, NPK):**\n\n"
                "• **बुवाई के समय (Basal):** पूरा फॉस्फोरस (DAP/SSP) और पोटाश (MOP) के साथ 1/3 यूरिया डालें।\n"
                "• **बाद की खुराक:** शेष यूरिया 2-3 बराबर भागों में 25-30 दिन व कल्ले/फूल निकलते समय दें।\n"
                "• **सूक्ष्म पोषक तत्व:** जिंक (10 kg/एकड़) व सल्फर से दाने चमकदार व रोग-रोधी बनते हैं।\n"
                "📊 सही मात्रा जोड़ने के लिए **Services -> Input Planner** का उपयोग करें।"
            ),
            "en": (
                "🧪 **Balanced Fertilizer Dosing (Urea, DAP, NPK & Micronutrients):**\n\n"
                "• **Split Rule:** Never dump all Nitrogen at once.\n"
                "  1. **Basal (at sowing):** Apply 100% P (DAP/SSP) + 100% K (MOP) + 1/3 N.\n"
                "  2. **Top-Dressing:** Split remaining Urea 2-3 times at active vegetative and flowering stages.\n"
                "• **Nano Urea Liquid:** Spray 2-4 ml/L at 30-35 days to cut granular urea usage safely.\n"
                "📊 Use our **Input Planner** under Services to calculate exact bags needed for your acreage."
            ),
        },
    },
    {
        "id": "soil_health",
        "keywords": (
            "soil", "mati", "jamin", "ph", "saline", "alkaline", "acidic", "kharash",
            "khari", "gypsum", "soil test", "health card", "માટી", "જમીન", "ચકાસણી",
            "ખારાશ", "પીએચ", "मिट्टी", "जमीन", "खारापन", "मिट्टी जांच",
        ),
        "answers": {
            "gu": (
                "🪱 **જમીન પરીક્ષણ (Soil Health), pH અને ખારાશ સુધારણા:**\n\n"
                "• **સેમ્પલ લેવાની રીત:** ખેતરમાં ૮-૧૦ જગ્યાએથી ૬ ઇંચ ઊંડી 'V' આકારની માટી ભેગી કરી, સરખી મિક્સ કરી ૫૦૦ ગ્રામ સેમ્પલ નજીકની Soil Testing Lab / KVK માં આપો.\n"
                "• **ખારી/ભાસ્મિક જમીન (pH > 8.0):** જિપ્સમ (ચિરોડી) ૩૦૦-૫૦૦ કિલો/એકર + પુષ્કળ સડેલું છાણિયું ખાતર અને ઢૈંચા/ઇકડ નો લીલો પડવાશ કરો.\n"
                "• **અમ્લીય જમીન (pH < 5.5):** ખેતી ચૂનો (Agricultural Lime) ભેળવવો.\n"
                "• **સેન્દ્રિય કાર્બન વધારવા:** દર વર્ષે ૩-૪ ટન/એકર કમ્પોસ્ટ ખાતર અચૂક નાખો."
            ),
            "hi": (
                "🪱 **मिट्टी जांच (Soil Health), pH और सुधार:**\n\n"
                "• **नमूना लेने की विधि:** खेत के 8-10 स्थानों से 6 इंच गहरा 'V' आकार का गड्ढा कर मिट्टी मिलाएं और 500 g नमूना जांच केंद्र भेजें।\n"
                "• **खारी/क्षारीय मिट्टी (pH > 8.0):** जिप्सम + गोबर की खाद व ढैंचा की हरी खाद मिलाएं।\n"
                "• **अम्लीय मिट्टी (pH < 5.5):** कृषि चूना उपयोग करें।\n"
                "• **ऑर्गेनिक कार्बन:** हर वर्ष 3-4 टन/एकड़ सड़ी गोबर खाद या वर्मीकम्पोस्ट डालें।"
            ),
            "en": (
                "🪱 **Soil Testing, pH & Salinity Management:**\n\n"
                "• **Soil Sampling:** Collect 6-inch 'V'-cut cores from 8-10 spots, mix well, quarter to 500 g, and submit to your nearest Soil Health Card lab/KVK.\n"
                "• **Saline/Alkaline Soil (pH > 8.0):** Incorporate Gypsum + heavy FYM/compost + Dhaincha green manuring.\n"
                "• **Acidic Soil (pH < 5.5):** Apply agricultural lime based on lab test.\n"
                "• Check the **Soil Health** tracker after signing in to store your pH and N-P-K history."
            ),
        },
    },
    {
        "id": "organic_compost",
        "keywords": (
            "organic", "jaivik", "vermicompost", "compost", "jeevamrut", "jivo", "gobar",
            "neem", "natural farming", "prakrutik", "દેશી", "ઓર્ગેનિક", "જૈવિક",
            "અળસિયાનું ખાતર", "જીવામૃત", "પ્રાકૃતિક", "जैविक", "वर्मीकम्पोस्ट", "जीवामृत",
        ),
        "answers": {
            "gu": (
                "🌿 **પ્રાકૃતિક ખેતી, જીવામૃત અને વર્મીકમ્પોસ્ટ બનાવવાની રીત:**\n\n"
                "• **જીવામૃત (૧ એકર માટે - ૨૦૦ લીટર ડ્રમ):**\n"
                "  ૧૦ કિલો દેશી ગાયનું તાજું છાણ + ૧૦ લીટર ગૌમૂત્ર + ૨ કિલો ગોળ + ૨ કિલો ચણાનો લોટ + મુઠ્ઠીભર શેઢાની માટી.\n"
                "  આ બધું ૨૦૦ લીટર પાણીમાં ભેળવી છાંયડામાં ૩-૫ દિવસ સવાર-સાંજ હલાવો, પછી પિયત સાથે આપો.\n"
                "• **દસપર્ણી અર્ક / નીમાસ્ત્ર:** દરેક પ્રકારની જીવાત સામે રામબાણ અને સસ્તું દેશી દ્રાવણ.\n"
                "• **વર્મીકમ્પોસ્ટ (અળસિયા ખાતર):** ૬૦-૭૫ દિવસમાં પાકીને તૈયાર થાય છે અને જમીનની ભેજ શક્તિ બમણી કરે છે."
            ),
            "hi": (
                "🌿 **प्राकृतिक खेती, जीवामृत व वर्मीकम्पोस्ट विधि:**\n\n"
                "• **जीवामृत (1 एकड़ के लिए 200L ड्रम):**\n"
                "  10 kg देसी गाय का गोबर + 10L गोमूत्र + 2 kg गुड़ + 2 kg बेसन + मुट्ठीभर मेड़ की मिट्टी मिलाकर छाया में 4 दिन रखें (सुबह-शाम घोलें) और सिंचाई के साथ दें।\n"
                "• **वर्मीकम्पोस्ट:** 60-75 दिनों में तैयार केंचुआ खाद मिट्टी की उर्वरा शक्ति तेजी से बढ़ाती है।"
            ),
            "en": (
                "🌿 **Organic Farming, Jeevamrut & Vermicompost:**\n\n"
                "• **Jeevamrut (200 L drum for 1 acre):** Mix 10 kg fresh desi cow dung + 10 L cow urine + 2 kg jaggery + 2 kg pulse flour + a handful of undisturbed bund soil in 200 L water. Stir twice daily for 3-5 days in shade and apply with irrigation.\n"
                "• **Vermicompost:** Ready in 60-75 days with *Eisenia fetida* worms; boosts soil moisture retention and microbial life."
            ),
        },
    },
    {
        "id": "subsidies",
        "keywords": (
            "subsidy", "sahay", "scheme", "yojana", "kusum", "solar", "pump", "ikhedut",
            "i-khedut", "pm kisan", "pmkisan", "6000", "2000", "સબસિડી", "યોજના", "સહાય",
            "સોલાર", "કુસુમ", "આઈ ખેડૂત", "પીએમ કિસાન", "सब्सिडी", "योजना", "सोलर पंप",
        ),
        "answers": {
            "gu": (
                "☀️ **સરકારી ખેતી સબસિડી અને યોજનાઓ (PM-KUSUM / iKhedut / PM-KISAN):**\n\n"
                "• **PM-KUSUM સોલાર પંપ (૯૦% સબસિડી):** કેન્દ્ર (૩૦%) + રાજ્ય (૬૦%) = કુલ ૯૦% સબસિડી! ખેડૂતે માત્ર ૧૦% રકમ ભરવાની. ૩, ૫ અને ૭.૫ HP પંપ ઉપલબ્ધ.\n"
                "• **PM-KISAN:** દર વર્ષે ₹૬,૦૦૦ (₹૨,૦૦૦ ના ૩ હપ્તા) સીધા બેંક ખાતામાં. (e-KYC ફરજિયાત).\n"
                "• **iKhedut / ટપક અને ઓજાર સહાય:** ટ્રેક્ટર, રોટાવેટર, ટપક સિંચાઈ (૫૫-૭૫%), તાડપત્રી અને પાક સંગ્રહ ગોડાઉન પર સહાય.\n"
                "• **ડોક્યુમેન્ટ્સ:** ૭/૧૨, ૮-અ ઉતારો, આધાર કાર્ડ, બેંક પાસબુક, રેશનકાર્ડ.\n"
                "👉 અમારા **A-to-Z Subsidies** પેજ પર સીધી ઓનલાઈન અરજી કરો (કોઈ લોગિન વિના)!"
            ),
            "hi": (
                "☀️ **प्रमुख सरकारी किसान सब्सिडी व योजनाएं:**\n\n"
                "• **PM-KUSUM सोलर पंप (90% सब्सिडी):** केंद्र व राज्य सरकार मिलकर 90% अनुदान देती हैं; किसान को केवल 10% देना होता है।\n"
                "• **PM-KISAN:** प्रति वर्ष ₹6,000 (3 किस्तों में ₹2,000 सीधे बैंक खाते में; e-KYC आवश्यक)।\n"
                "• **कृषि यंत्र व सिंचाई सब्सिडी:** ड्रिप सिंचाई (55%), ट्रैक्टर/रोटावेटर, और गोदाम पर अनुदान।\n"
                "👉 सीधे आवेदन करने के लिए **Subsidies** पोर्टल पर जाएं।"
            ),
            "en": (
                "☀️ **Government Subsidies (PM-KUSUM, PM-KISAN & State Schemes):**\n\n"
                "• **PM-KUSUM Solar Pump:** Up to **90% subsidy** (Central 30% + State 60%) on 3-7.5 HP DC solar pumps.\n"
                "• **PM-KISAN:** ₹6,000/year in three installments directly to Aadhaar-linked bank accounts.\n"
                "• **Equipment & Infra:** Subsidies for drip irrigation (55%), mini cold rooms (40%), farm ponds, and tractors.\n"
                "• **Required Docs:** 7/12 & 8-A land records, Aadhaar, Bank Passbook.\n"
                "👉 Browse and submit applications directly in our **Subsidies** section (no login needed)!"
            ),
        },
    },
    {
        "id": "loan_kcc",
        "keywords": (
            "loan", "kcc", "kisan credit", "credit card", "interest", "vyaj", "bank",
            "karj", "rin", "લોન", "ધિરાણ", "વ્યાજ", "કેસીસી", "બેંક", "कर्ज", "लोन", "ब्याज",
        ),
        "answers": {
            "gu": (
                "🏦 **કિસાન ક્રેડિટ કાર્ડ (KCC) અને ૦% વ્યાજ ખેતી ધિરાણ:**\n\n"
                "• **વ્યાજ દર:** KCC દ્વારા ₹૩ લાખ સુધીના પાક ધિરાણ પર સમયસર ચુકવણી કરવાથી કેન્દ્ર + ગુજરાત સરકારની વ્યાજ સહાય બાદ **૦% થી ૪% જેટલું નહિવત વ્યાજ** લાગે છે.\n"
                "• **કોણ મેળવી શકે:** જમીન ધારક ખેડૂત, ભાગીદાર ખેડૂત, અને પશુપાલક/મત્સ્યપાલક (પશુ દીઠ KCC પણ મળે છે).\n"
                "• **જરૂરી કાગળો:** ૭/૧૨, ૮-અ ઉતારો, પાક વાવેતર દાખલો (તલાટી), આધાર/પાન કાર્ડ, બેંક ફોર્મ.\n"
                "• નજીકની રાષ્ટ્રીયકૃત બેંક, સહકારી મંડળી અથવા CSC સેન્ટર પર અરજી કરો."
            ),
            "hi": (
                "🏦 **किसान क्रेडिट कार्ड (KCC) व सस्ता कृषि ऋण:**\n\n"
                "• **ब्याज दर:** ₹3 लाख तक के फसल ऋण पर समय पर भुगतान करने पर केवल 4% ब्याज (कई राज्यों में 0% प्रभावी)।\n"
                "• **पात्रता:** भूमि मालिक, बटाईदार और पशुपालक (पशु KCC भी उपलब्ध)।\n"
                "• **दस्तावेज:** खतौनी (7/12), आधार कार्ड, पैन कार्ड और पासपोर्ट फोटो के साथ नजदीकी बैंक या सहकारी समिति में आवेदन करें।"
            ),
            "en": (
                "🏦 **Kisan Credit Card (KCC) & Crop Loans:**\n\n"
                "• **Interest Benefit:** Up to ₹3 Lakh short-term crop loans carry 7% interest with a 3% prompt-repayment incentive (4% effective, and 0% in several state programs).\n"
                "• **Coverage:** Crop cultivation, livestock/dairy working capital, and fisheries.\n"
                "• **Documents:** Land records (7/12 & 8-A), Aadhaar, and bank KYC at your nearest bank or cooperative society."
            ),
        },
    },
    {
        "id": "insurance",
        "keywords": (
            "insurance", "bima", "vimo", "pmfby", "fasal bima", "claim",
            "વીમો", "વિમો", "બીમા", "ફસલ બીમા", "फसल बीमा", "बीमा",
        ),
        "answers": {
            "gu": (
                "🛡️ **પાક વીમો (PMFBY) પ્રીમિયમ અને ક્લેઈમ નિયમો:**\n\n"
                "• **ખેડૂત પ્રીમિયમ:** ખરીફ પાક = **૨.૦%** | રવિ પાક = **૧.૫%** | બાગાયતી/રોકડિયા પાક = **૫.૦%**.\n"
                "• **કવર થતાં જોખમો:** અતિવૃષ્ટિ, પૂર, દુષ્કાળ, કરા (માવઠું), અને કાપણી પછી ખેતરમાં પડેલા પાકને વરસાદથી નુકસાન.\n"
                "• **૭૨ કલાકનો નિયમ:** કુદરતી આફતથી નુકસાન થાય તો **૭૨ કલાકની અંદર** વીમા કંપની, કૃષિ હેલ્પલાઇન (૧૪૪૪૭) અને અમારા **Destroyed Crop Relief** પેજ પર ફોટો સહિત જાણ કરવી અત્યંત જરૂરી છે."
            ),
            "hi": (
                "🛡️ **प्रधानमंत्री फसल बीमा योजना (PMFBY):**\n\n"
                "• **किसान प्रीमियम:** खरीफ = 2.0% | रबी = 1.5% | बागवानी/वाणिज्यिक = 5.0%।\n"
                "• **कवरेज:** सूखा, बाढ़, ओलावृष्टि, कीट प्रकोप और कटाई के बाद 14 दिन तक खेत में सूख रही फसल पर बेमौसम बारिश।\n"
                "• **72 घंटे नियम:** आपदा होने पर 72 घंटे के भीतर 14447 हेल्पलाइन या हमारे **Crop Relief** पोर्टल पर सूचना जरूर दें।"
            ),
            "en": (
                "🛡️ **Crop Insurance (PMFBY) & Claim Rules:**\n\n"
                "• **Farmer Premium Cap:** Kharif = **2.0%** | Rabi = **1.5%** | Commercial/Horticulture = **5.0%** (rest subsidized by Govt).\n"
                "• **72-Hour Rule:** For localized hailstorm, inundation, or post-harvest unseasonal rain loss, report within **72 hours** via helpline 14447 and upload geo-tagged photos in our **Crop Relief** page."
            ),
        },
    },
    {
        "id": "crop_relief",
        "keywords": (
            "damage", "loss", "relief", "destroyed", "flood", "hail", "mavthu", "kamausami",
            "nuksan", "compensation", "sdrf", "નુકસાન", "માવઠું", "પૂર", "કમોસમી", "વળતર",
            "नुकसान", "मुआवजा", "ओलावृष्टि", "बाढ़",
        ),
        "answers": {
            "gu": (
                "🆘 **પાક નુકસાની વળતર અને SDRF સહાય માર્ગદર્શન:**\n\n"
                "• **પાત્રતા:** કમોસમી વરસાદ (માવઠું), પૂર કે કરાથી **૩૩% થી વધુ** પાક નુકસાન.\n"
                "• **સરકારી SDRF ધોરણો:** બિનપિયત પાક ₹૮,૫૦૦/હેક્ટર | પિયત પાક ₹૧૭,૦૦૦/હેક્ટર | બાગાયતી પાક ₹૨૨,૫૦૦/હેક્ટર સુધી.\n"
                "• **તાત્કાલિક પગલાં:** નુકસાનગ્રસ્ત ખેતરના સ્પષ્ટ ફોટા પાડી અમારા **Destroyed Crop Relief** વિભાગમાં અપલોડ કરો અને નુકસાન અંદાજ + રેફરન્સ નંબર મેળવો."
            ),
            "hi": (
                "🆘 **फसल नुकसान राहत (SDRF व आपदा मुआवजा):**\n\n"
                "• **पात्रता:** बेमौसम बारिश, बाढ़ या ओलों से 33% से अधिक नुकसान।\n"
                "• **सहायता दर:** असिंचित ₹8,500/हेक्टेयर | सिंचित ₹17,000/हेक्टेयर | बागवानी ₹22,500/हेक्टेयर।\n"
                "• **तुरंत करें:** नुकसान के फोटो खींचकर हमारे **Crop Relief** पेज पर अपलोड करें और ट्रैकिंग नंबर प्राप्त करें।"
            ),
            "en": (
                "🆘 **Destroyed Crop Relief & SDRF Compensation:**\n\n"
                "• **Threshold:** ≥33% crop loss due to flood, hail, or unseasonal rain.\n"
                "• **Indicative Relief:** Rainfed ~₹8,500/ha | Irrigated ~₹17,000/ha | Perennial Horticulture ~₹22,500/ha.\n"
                "• **Action Now:** Capture clear field photos and submit a claim in our **Destroyed Crop Relief** page to generate a timestamped reference code."
            ),
        },
    },
    {
        "id": "well_kuvo",
        "keywords": (
            "well", "kuvo", "kuva", "borewell", "bor", "boring", "water capacity",
            "કુવો", "કૂવો", "બોર", "બોરવેલ", "પાણી સંગ્રહ", "ખેત તલાવડી",
            "कुआं", "बोरवेल", "खुदाई",
        ),
        "answers": {
            "gu": (
                "💧 **ખેતરમાં કૂવો (Kuvo) બાંધકામ, ખર્ચ અને પાણીની ક્ષમતા:**\n\n"
                "• **ગણતરીનું ઉદાહરણ:** ૧૫ ફૂટ પહોળો અને ૪૦ ફૂટ ઊંડો કૂવો આશરે **૨,૦૦,૦૦૦ લીટર** (૪૦ પાણીના ટેન્કર જેટલું!) પાણી સંગ્રહ કરી શકે છે.\n"
                "• **મટિરિયલ અને ખર્ચ (અંદાજ):**\n"
                "  - ખોદકામ (કાળો પથ્થર/માટી): ~₹૩૫,૦૦૦ - ₹૫૫,૦૦૦\n"
                "  - ૩૮-૪૦ RCC રિંગ્સ / ૧૪,૦૦૦ ઈંટો + સિમેન્ટ: ~₹૭૫,૦૦૦\n"
                "  - કારીગર મજૂરી અને સેફ્ટી પેરાપેટ: ~₹૩૨,૦૦૦\n"
                "👉 તમારા કૂવાની પહોળાઈ અને ઊંડાઈ નાખી સચોટ ખર્ચ જોવા **Well Construction (Kuvo)** પેજ ખોલો!"
            ),
            "hi": (
                "💧 **खेत में कुआं (Kuvo) निर्माण, लागत व जल क्षमता:**\n\n"
                "• **उदाहरण:** 15 फीट व्यास व 40 फीट गहरा कुआं लगभग **2,00,000 लीटर** पानी जमा करता है।\n"
                "• **अनुमानित खर्च:** खुदाई ₹35,000+ | RCC रिंग/ईंट सामग्री ₹75,000 | मजदूरी ₹32,000 (कुल ~₹1.42 लाख)।\n"
                "👉 अपनी चौड़ाई व गहराई डालकर पूरा एस्टीमेट **Well Construction** पेज पर देखें!"
            ),
            "en": (
                "💧 **Well (Kuvo) Construction Cost & Water Storage:**\n\n"
                "• **Sample Calculation:** A 15 ft diameter × 40 ft deep well holds ~2,00,000 Liters (~40 water tankers).\n"
                "• **Typical Package:** Excavation ~₹35,000+ | ~38-40 RCC rings or bricks + cement ~₹75,000 | Labour ~₹32,000.\n"
                "👉 Open our **Well Construction** calculator to enter your exact width & depth for a full bill of materials and timeline!"
            ),
        },
    },
    {
        "id": "irrigation",
        "keywords": (
            "irrigation", "drip", "sprinkler", "tapak", "fuvvara", "piyat", "sinchai",
            "GGRC", "pmksy", "ટપક", "ફુવારા", "સિંચાઈ", "પિયત", "ड્રીप", "सिंचाई", "ड्रिप", "फव्वारा",
        ),
        "answers": {
            "gu": (
                "🚿 **સ્માર્ટ સિંચાઈ પેકેજ (ટપક / ફુવારા) અને ૫૫-૭૫% સબસિડી:**\n\n"
                "• **ઇનલાઇન ડ્રીપ પેકેજ (૧ એકર):** કુલ ખર્ચ ~₹૩૨,૦૦૦. GGRC / PMKSY સબસિડી (૫૫% થી ૭૫%) બાદ ખેડૂત હિસ્સો માત્ર **₹૧૨,૦૦૦ - ₹૧૪,૪૦૦**!\n"
                "• **મીની સ્પ્રિંકલર (ફુવારા):** મગફળી, ઘઉં, ડુંગળી અને જીરૂ માટે ઉત્તમ. ૫૫% સબસિડી સાથે ઉપલબ્ધ.\n"
                "• **સંપૂર્ણ ટર્નકી પેકેજમાં શું મળે:** મેઈન PVC પાઈપ, લેટરલ નળી, સેન્ડ/સ્ક્રીન ફિલ્ટર, ખાતર ચઢાવવા વેન્ચ્યુરી, મોટર-વીજળી કનેક્શન અને ફિટિંગ મજૂરી.\n"
                "👉 **Smart Irrigation Packages** પેજ પર બધા પેકેજ સરખાવો અને બુક કરો!"
            ),
            "hi": (
                "🚿 **स्मार्ट सिंचाई पैकेज (ड्रिप व फव्वारा - 55% सब्सिडी):**\n\n"
                "• **ड्रिप सिस्टम:** 60-65% पानी की बचत और 30-35% अधिक उपज। ₹32,000/एकड़ के पैकेज पर 55% अनुदान के बाद किसान को लगभग ₹14,400 ही देना होता है।\n"
                "• **स्प्रिंकलर:** गेहूं, मूंगफली, चना व जीरा के लिए सर्वश्रेष्ठ।\n"
                "• पैकेज में मेन पाइप, फिल्टर, वेंचुरी, फिटिंग लेबर व बिजली/पंप कनेक्शन शामिल हैं। **Smart Irrigation** पेज देखें!"
            ),
            "en": (
                "🚿 **Smart Irrigation Turnkey Packages (Drip & Sprinkler):**\n\n"
                "• **Inline Drip:** Saves ~65% water, raises yield ~35%. ~₹32,000/acre total (~₹14,400 net after 55% PMKSY/GGRC subsidy).\n"
                "• **Micro/Mini Sprinkler:** Ideal for Groundnut, Wheat, Onion & Cumin.\n"
                "• **Includes:** Main PVC lines, laterals, filters, venturi fertigation kit, pump connection & installation labour. See **Smart Irrigation**!"
            ),
        },
    },
    {
        "id": "cold_storage",
        "keywords": (
            "cold", "storage", "cold room", "godown", "warehouse", "rotting", "decay",
            "કોલ્ડ", "સ્ટોરેજ", "ગોડાઉન", "સંગ્રહ", "બગડે", "कोल्ड", "स्टोरेज", "गोदाम", "भंडारण",
        ),
        "answers": {
            "gu": (
                "❄️ **કોલ્ડ સ્ટોરેજ અને ખેતર પર મીની કોલ્ડ રૂમ બિલ્ડર:**\n\n"
                "• **ફાયદો:** બજારમાં ભાવ ન મળે ત્યારે માલ સડતો અટકાવીને સારા ભાવ આવે ત્યારે વેચાણ કરી ૨૦-૪૦% વધુ નફો મેળવો.\n"
                "• **યોગ્ય તાપમાન:** બટાકા (૨-૪°C), ડુંગળી (૦-૨°C, ૬૫% ભેજ), ટામેટા (૧૦-૧૨°C).\n"
                "• **૧૦ ટન મીની કોલ્ડ રૂમ:** ૧૦૦mm PUF પેનલ્સ + ૩ HP યુનિટ સાથે કુલ ખર્ચ ~₹૪.૮ લાખ. NHB દ્વારા ૪૦% સબસિડી (₹૧.૯૨ લાખ) મળતા ચોખ્ખો ખર્ચ ~₹૨.૮૮ લાખ.\n"
                "👉 માપ નાખી સચોટ પેકેજ જોવા **Cold Storage Solutions** પેજ ખોલો!"
            ),
            "hi": (
                "❄️ **कोल्ड स्टोरेज व मिनी कोल्ड रूम (40% सब्सिडी):**\n\n"
                "• सही मंडी भाव मिलने तक उपज सुरक्षित रखें: आलू (2-4°C), प्याज (0-2°C), टमाटर (10-12°C)।\n"
                "• **10 MT मिनी कोल्ड रूम:** 100mm PUF पैनल व 3 HP यूनिट की लागत ~₹4.8 लाख। NHB की 40% सब्सिडी के बाद खर्च ~₹2.88 लाख।\n"
                "👉 **Cold Storage** पेज पर अपने आकार के अनुसार लागत निकालें!"
            ),
            "en": (
                "❄️ **Cold Storage & On-Farm Mini Cold Room Builder:**\n\n"
                "• **Stop Distress Selling:** Store produce safely when prices dip — Potatoes (2-4°C), Onions (0-2°C, 65% RH), Tomatoes (10-12°C).\n"
                "• **10 MT Mini Cold Room:** ~₹4.8 Lakhs gross (~₹2.88 Lakhs net after 40% NHB subsidy), built with 100mm PUF panels.\n"
                "👉 Enter your room dimensions in **Cold Storage Solutions** for a full material + labour estimate!"
            ),
        },
    },
    {
        "id": "mandi_prices",
        "keywords": (
            "price", "mandi", "apmc", "bhav", "rate", "msp", "unjha", "gondal", "rajkot",
            "sell", "store", "ભાવ", "બજાર", "મંડી", "ટેકાના ભાવ", "વેચાણ",
            "भाव", "मंडी", "रेट", "एमएसपी",
        ),
        "answers": {
            "gu": (
                "📈 **ગુજરાત APMC મંડી ભાવ અને વેચવું કે સાચવવું (Sell or Store)?**\n\n"
                "• **મુખ્ય બજાર ભાવ અંદાજ (પ્રતિ ક્વિન્ટલ / ૧૦૦ કિલો):**\n"
                "  - કપાસ (રાજકોટ/ગોંડલ): ₹૭,૧૦૦ – ₹૭,૪૫૦\n"
                "  - ઘઉં (પાટણ/આણંદ): ₹૨,૨૭૫ – ₹૨,૪૫૦\n"
                "  - મગફળી (ગોંડલ/જુનાગઢ): ₹૫,૮૦૦ – ₹૬,૨૫૦\n"
                "  - જીરૂ (ઊંઝા APMC): ₹૨૪,૫૦૦ – ₹૨૭,૮૦૦\n"
                "• **નિર્ણય ટિપ:** જો ૨ મહિનામાં અપેક્ષિત ભાવ વધારો સ્ટોરેજ + ટ્રાન્સપોર્ટ + ગુણવત્તા ઘટાડાથી વધુ હોય તો જ રોકાણ કરો.\n"
                "👉 હોમપેજ પર **Sell or Store?** કેલ્ક્યુલેટર અને **Mandi Prices** ચેક કરો!"
            ),
            "hi": (
                "📈 **ताजा APMC मंडी भाव व Sell-or-Store सलाह:**\n\n"
                "• **प्रमुख भाव (प्रति क्विंटल):** कपास ₹7,100-7,450 | गेहूं ₹2,275-2,450 | मूंगफली ₹5,800-6,250 | जीरा ₹24,500-27,800 | सरसों ₹5,100-5,400।\n"
                "• होमपेज पर **Sell or Store?** टूल से तुरंत तुलना करें कि अभी बेचने में फायदा है या स्टोरेज में रखने में!"
            ),
            "en": (
                "📈 **APMC Mandi Rates & Sell-or-Store Guidance:**\n\n"
                "• **Indicative Modal Rates (per quintal):** Cotton ₹7,100-7,450 | Wheat ₹2,275-2,450 | Groundnut ₹5,800-6,250 | Cumin (Unjha) ₹24,500-27,800.\n"
                "• Use the **Sell or Store?** calculator on our home page to weigh storage costs and spoilage loss before holding stock."
            ),
        },
    },
    {
        "id": "weather_monsoon",
        "keywords": (
            "weather", "rain", "varsad", "barish", "monsoon", "havaman", "mosam",
            "heat", "cold", "frost", "thandi", "વરસાદ", "હવામાન", "ઠંડી", "હિમ", "ગરમી",
            "मौसम", "बारिश", "पाला", "ठंड", "गर्मी",
        ),
        "answers": {
            "gu": (
                "🌦️ **હવામાન, વરસાદ, હીટવેવ અને હિમ (Frost) સામે પાક સુરક્ષા:**\n\n"
                "• **છંટકાવ પહેલાં:** આગામી ૨૪ કલાકમાં વરસાદની આગાહી હોય તો કોઈપણ દવાનો છંટકાવ ટાળવો; જો કરવો પડે તો સ્ટિકર (Spreader) મિક્સ કરો.\n"
                "• **વધુ ગરમી / લૂ:** ઉભા પાકમાં સાંજે હળવું પિયત આપવું અને મલ્ચિંગ (પરાળ/પ્લાસ્ટિક) રાખવું.\n"
                "• **ઠંડી અને હિમ (Frost):** રાત્રે ખેતરની ઉત્તર-પશ્ચિમ દિશામાં હળવો ધુમાડો કરવો અને પિયત આપવું તથા **દ્રાવ્ય સલ્ફર (૨ ગ્રામ/લી)** નો છંટકાવ કરવો.\n"
                "👉 લોગિન બાદ **Weather** પેજ પર તમારા તાલુકાનું લાઈવ હવામાન જુઓ!"
            ),
            "hi": (
                "🌦️ **मौसम, बारिश और पाले (Frost) से फसल बचाव:**\n\n"
                "• **छिड़काव नियम:** 24 घंटे में बारिश का अनुमान हो तो स्प्रे न करें, या स्टिकर (चिपको) मिलाएं।\n"
                "• **पाला (ठंड) बचाव:** शाम को हल्की सिंचाई करें, खेत के किनारों पर धुआं करें और 0.2% घुलनशील गंधक (सल्फर) छिड़कें।\n"
                "• **तेज गर्मी:** मल्चिंग अपनाएं और शाम के समय सिंचाई करें।"
            ),
            "en": (
                "🌦️ **Weather, Rainfall, Heatwave & Frost Protection:**\n\n"
                "• **Spray Rule:** Avoid spraying pesticides if rain is expected within 6-24 hours, or add a non-ionic sticker.\n"
                "• **Frost Warning:** Give light evening irrigation, create smoke screens on the upwind bund, and apply 0.2% wettable sulphur.\n"
                "• Sign in and open the **Weather** panel for live district forecasts and alerts."
            ),
        },
    },
    {
        "id": "machinery_drones",
        "keywords": (
            "tractor", "drone", "rotavator", "machine", "equipment", "rent", "sadhan",
            "harvester", "spray pump", "ટ્રેક્ટર", "ડ્રોન", "રોટાવેટર", "સાધન", "ભાડા",
            "ट्रैक्टर", "ड्रोन", "मशीन", "किराए",
        ),
        "answers": {
            "gu": (
                "🚜 **ટ્રેક્ટર, કૃષિ ડ્રોન (Kisan Drone) અને સાધન ભાડા સેવા:**\n\n"
                "• **કૃષિ ડ્રોન છંટકાવ:** માત્ર ૧૦ મિનિટમાં ૧ એકર ખેતરમાં એકસરખો છંટકાવ (~₹૪૦૦-૫૦૦/એકર ભાડું) અને ૯૦% પાણીની બચત.\n"
                "• **ડ્રોન અને ઓજાર સબસિડી:** ખેડૂત જૂથ / FPO ને ડ્રોન ખરીદી પર **૪૦% થી ૭૫% સુધી** સરકારી સહાય, અને વ્યક્તિગત ખેડૂતને રોટાવેટર/સીડ ડ્રિલ પર સબસિડી મળે છે.\n"
                "👉 સાધનો ભાડે લેવા કે આપવા લોગિન કરી **Equipment Rentals** વિભાગ જુઓ!"
            ),
            "hi": (
                "🚜 **ट्रैक्टर, किसान ड्रोन और कृषि उपकरण किराए/सब्सिडी:**\n\n"
                "• **कृषि ड्रोन:** 1 एकड़ में सिर्फ 10 मिनट में छिड़काव (~₹400-500/एकड़ किराया) और 90% पानी की बचत।\n"
                "• **सब्सिडी:** कृषि यंत्रों (रोटावेटर, थ्रेशर, स्प्रे पंप) पर 40-50% और FPO को ड्रोन पर 75% तक अनुदान उपलब्ध है।\n"
                "👉 बुकिंग के लिए **Equipment Rentals** सेक्शन देखें।"
            ),
            "en": (
                "🚜 **Tractors, Agri Drones & Equipment Rentals:**\n\n"
                "• **Agri Drone Spraying:** Covers 1 acre in ~10 minutes (~₹400-500/acre custom hiring) while saving 90% water and reducing chemical exposure.\n"
                "• **Equipment Subsidies:** 40-50% for individuals on rotavators/seed drills and up to 75% for FPOs on Kisan Drones.\n"
                "👉 Visit **Equipment Rentals** in your Farmer workspace to book or list implements."
            ),
        },
    },
    {
        "id": "dairy_fodder",
        "keywords": (
            "cow", "buffalo", "gay", "bhens", "milk", "dudh", "dairy", "pashu",
            "fodder", "charo", "ghas", "silage", "animal", "પશુ", "દૂધ", "ગાય", "ભેંસ",
            "ચારો", "डेयरी", "गाय", "भैंस", "दूध", "चारा",
        ),
        "answers": {
            "gu": (
                "🐄 **પશુપાલન, દૂધ ઉત્પાદન અને લીલો ચારો વ્યવસ્થાપન:**\n\n"
                "• **દૈનિક આહાર (૫૦૦ કિલો પશુ માટે):** ૧૫-૨૦ કિલો લીલો ચારો + ૫-૬ કિલો સૂકો ચારો + દૂધ મુજબ દાણ (દર ૨.૫ લીટર દૂધે ૧ કિલો દાણ) + ૫૦ ગ્રામ મિનરલ મિક્સર.\n"
                "• **શ્રેષ્ઠ લીલો ચારો:** હાઇબ્રિડ નેપિયર (CO-4/5), લુસર્ન (રજકો), બરસીમ અને મકાઈ — પશુને પ્રોટીન અને ફેટ વધારવા અડધો કઠોળ વર્ગનો ચારો (રજકો) ભેળવો.\n"
                "• **સાવધાની:** ઠંડી/પહેલા વરસાદ પછીની કુમળી જુવાર ક્યારેય ભૂખ્યા પશુને ન ખવડાવવી (ઝેર/HCN જોખમ)."
            ),
            "hi": (
                "🐄 **पशुपालन, दूध वृद्धि व हरा चारा सलाह:**\n\n"
                "• **दैनिक राशन:** 15-20 kg हरा चारा + 5-6 kg सूखा चारा + प्रति 2.5L दूध पर 1 kg संतुलित दाना + 50 g मिनरल मिक्सचर अवश्य दें।\n"
                "• **बेहतरीन चारा:** नेपियर घास, बरसीम, रिजका और चारा मक्का; बरसीम/रिजका से दूध में फैट और मात्रा दोनों बढ़ते हैं।"
            ),
            "en": (
                "🐄 **Dairy, Livestock & Green Fodder Guide:**\n\n"
                "• **Balanced Ration (~500 kg animal):** 15-20 kg green fodder + 5-6 kg dry roughage + 1 kg concentrate per 2.5 L milk + 50 g mineral mixture daily.\n"
                "• **Top Fodders:** Hybrid Napier (CO-4/5), Berseem, Lucerne, and multi-cut fodder maize. Avoid stressed/immature sorghum to prevent HCN toxicity."
            ),
        },
    },
    {
        "id": "weed_control",
        "keywords": (
            "weed", "nindaman", "khadpatwar", "herbicide", "pendimethalin", "glyphosate",
            "grass", "નીંદણ", "ખડ", "નિંદામણ", "ખરપતવાર", "खरपतवार", "निराई",
        ),
        "answers": {
            "gu": (
                "🌱 **નીંદણ (ખડ) નિયંત્રણ માર્ગદર્શન:**\n\n"
                "• **વાવણી સમયે (Pre-emergence):** વાવણી પછી ૪૮ કલાકમાં જમીનમાં ભેજ હોય ત્યારે **પેન્ડીમેથાલીન ૩૦% EC** (૧ લીટર/એકર) છાંટવાથી ૩૦-૩૫ દિવસ સુધી નીંદણ ઊગતું નથી.\n"
                "• **ઊભા પાકમાં:** મલચિંગ (પરાળ કે પ્લાસ્ટિક) અને ૨૦-૨૫ દિવસે કરબડી/ખેડ કરવાથી પાકના મૂળમાં હવા જાય છે અને નીંદણ દૂર થાય છે.\n"
                "⚠️ ઊભા પાકમાં કદી 'રાઉન્ડઅપ' (Glyphosate) ન છાંટશો — માત્ર શેઢા-પાળા પર જ વાપરો."
            ),
            "hi": (
                "🌱 **खरपतवार (घास) नियंत्रण:**\n\n"
                "• **बुवाई के 48 घंटे के भीतर:** नमी होने पर पेंडीमेथालिन 30% EC (1L/एकड़) का छिड़काव करें।\n"
                "• **खड़ी फसल में:** 20-25 दिन पर निराई-गुड़ाई या फसल विशेष खरपतवारनाशी ही डालें; खड़ी फसल पर कभी ग्लाइफोसेट न छिड़कें।"
            ),
            "en": (
                "🌱 **Effective Weed Management:**\n\n"
                "• **Pre-Emergence:** Spray Pendimethalin 30% EC (~1 L/acre) within 48 hours of sowing into moist soil to prevent weeds for 30-35 days.\n"
                "• **Interculture & Mulch:** Shallow hoeing at 20-25 days aerates roots. Never spray non-selective Glyphosate inside standing crops."
            ),
        },
    },
    {
        "id": "agrisathi_help",
        "keywords": (
            "agrisathi", "website", "account", "login", "register", "dashboard", "twin",
            "event", "mela", "exhibition", "my account", "વેબસાઇટ", "એકાઉન્ટ", "મેળા",
            "લોગિન", "रजिस्टर", "लॉगिन", "अकाउंट",
        ),
        "answers": {
            "gu": (
                "📱 **AgriSathi વેબસાઇટ અને 'My Account' કેવી રીતે વાપરવું?**\n\n"
                "• **લોગિન વગર ઉપલબ્ધ ટૂલ્સ:** સ્માર્ટ સિંચાઈ પેકેજ, કૂવો (Kuvo) ખર્ચ ગણતરી, સરકારી સબસિડી ફોર્મ, પાક વીમા પ્લાન, કોલ્ડ સ્ટોરેજ બિલ્ડર, અને પાક નુકસાન ફોટો સહાય — આ બધું સીધું **Services** માંથી વાપરી શકાય છે!\n"
                "• **તમારું અંગત ડેશબોર્ડ:** ઉપર જમણી બાજુ **Login / Register** કર્યા પછી તમે હોમપેજ પર આવશો. ત્યાં **My Account** પર ક્લિક કરીને **Farm Dashboard, Farm Digital Twin, Crops, Equipment Rentals, Mandi Prices** બધું જ જોઈ શકશો.\n"
                "• કોઈપણ મદદ માટે **Contact** પેજ પર કોલબેક વિનંતી પણ મૂકી શકો છો."
            ),
            "hi": (
                "📱 **AgriSathi वेबसाइट और 'My Account' उपयोग गाइड:**\n\n"
                "• **बिना लॉगिन सेवाएं:** ड्रिप सिंचाई, कुआं लागत कैलकुलेटर, सब्सिडी आवेदन, फसल बीमा, कोल्ड स्टोरेज और फसल नुकसान फोटो सहायता सीधे **Services** में उपलब्ध हैं।\n"
                "• **पर्सनल डैशबोर्ड:** **Login / Register** करने के बाद ऊपर **My Account** पर क्लिक कर अपना **Farm Dashboard, Digital Twin, Crops व Mandi Prices** खोलें।"
            ),
            "en": (
                "📱 **How to Use AgriSathi & 'My Account':**\n\n"
                "• **Open to Everyone (No Login):** Smart Irrigation, Well (Kuvo) Cost Builder, Subsidies Form, Crop Insurance, Cold Storage Calculator, Live Agri Events & Crop Loss Relief.\n"
                "• **Personal Workspace:** After signing in via **Login / Register**, click **My Account** in the top bar anytime to open **Farm Dashboard, Farm Digital Twin, My Farms, Mandi Prices, Equipment Rentals & Soil Health**."
            ),
        },
    },
]


def _normalize(text: str) -> str:
    lowered = (text or "").lower().strip()
    return re.sub(r"[^a-z0-9\u0900-\u097f\u0a80-\u0aff ]+", " ", lowered)


def _tokens(text: str) -> list[str]:
    return [tok for tok in _normalize(text).split() if tok and tok not in STOPWORDS]


def _fuzzy_token_hit(token: str, keyword: str) -> bool:
    if token == keyword:
        return True
    if len(token) >= 4 and len(keyword) >= 4:
        if token in keyword or keyword in token:
            return True
        if SequenceMatcher(None, token, keyword).ratio() >= 0.82:
            return True
    return False


def _score_topic(query: str, topic: dict[str, object]) -> int:
    norm_q = _normalize(query)
    q_tokens = _tokens(query)
    score = 0
    for raw_kw in topic["keywords"]:  # type: ignore[index]
        kw = _normalize(str(raw_kw))
        if not kw:
            continue
        if " " in kw:
            if kw in norm_q:
                score += 4
        else:
            if kw in q_tokens:
                score += 3
            elif len(kw) >= 4 and kw in norm_q:
                score += 2
            elif any(_fuzzy_token_hit(tok, kw) for tok in q_tokens):
                score += 2
    return score


def _detect_script_language(text: str, requested_lang: str) -> str:
    if any("\u0a80" <= ch <= "\u0aff" for ch in text):
        return "gu"
    if any("\u0900" <= ch <= "\u097f" for ch in text):
        return "hi"
    return requested_lang if requested_lang in SUPPORTED_LANGUAGES else "en"


def _match_offline_topic(message: str, lang: str) -> tuple[str, str]:
    ranked = sorted(
        ((_score_topic(message, topic), topic) for topic in TOPICS),
        key=lambda row: -row[0],
    )
    if ranked and ranked[0][0] >= 2:
        top_score = ranked[0][0]
        # Prefer explicit service/action intents (price, fertilizer, disease, irrigation, subsidy) over generic crop fallback on ties
        crop_ids = {"cotton_pest", "groundnut", "cumin_spices", "wheat", "cereals", "pulses_oilseeds", "vegetables", "horticulture_fruits"}
        tied = [row[1] for row in ranked if row[0] == top_score]
        topic = next((t for t in tied if str(t["id"]) not in crop_ids), tied[0])
        answers: Mapping[str, str] = topic["answers"]  # type: ignore[assignment]
        reply = answers.get(lang) or answers["en"]
        return reply, str(topic["id"])

    # Secondary check against backend/ai_engine/assistant/knowledge.py entries
    kb_entry = knowledge.find_best(message)
    if kb_entry is not None:
        return f"🌿 **{kb_entry.question}**\n\n{kb_entry.answer}", f"kb:{kb_entry.id}"

    # Helpful contextual guidance if the question couldn't be matched to a topic
    if lang == "gu":
        return (
            f'🌱 **તમારો પ્રશ્ન:** "{message}"\n\n'
            "હું તમને વધુ સચોટ સલાહ આપી શકું તે માટે કૃપા કરીને આમાંથી ૧-૨ વિગત ઉમેરીને ફરી પૂછો:\n"
            "• **પાકનું નામ:** કપાસ, મગફળી, જીરૂ, ઘઉં, ડુંગળી, ટામેટા, કેરી, કેળા\n"
            "• **સમસ્યા કે જરૂરિયાત:** રોગ/જીવાત, ખાતર, કૂવો ખર્ચ, ટપક સિંચાઈ, સબસિડી, કોલ્ડ સ્ટોરેજ, કે આજના APMC ભાવ\n\n"
            "💡 અથવા નીચેના ઝડપી બટન પર ટેપ કરો / નજીકના કૃષિ વિજ્ઞાન કેન્દ્ર (KVK) માટે Contact પેજ પર સંદેશ મોકલો."
        ), ""
    if lang == "hi":
        return (
            f'🌱 **आपका प्रश्न:** "{message}"\n\n'
            "सटीक कृषि सलाह के लिए कृपया फसल का नाम और समस्या लिखें — जैसे:\n"
            "• *\"कपास में गुलाबी सुंडी की दवा\"*\n"
            "• *\"गेहूं में पहला पानी और यूरिया मात्रा\"*\n"
            "• *\"पीएम कुसुम सोलर पंप सब्सिडी या ड्रिप सिंचाई लागत\"*\n\n"
            "💡 किसी विशेष क्षेत्र की समस्या के लिए आप हमारे **Contact** पेज पर विशेषज्ञ से कॉल बैक भी मंगवा सकते हैं।"
        ), ""
    return (
        f'🌱 **Your question:** "{message}"\n\n'
        "To give you the most accurate farming advice, please include your **crop name** and **topic** — for example:\n"
        "• *\"Cotton whitefly control\"* or *\"Groundnut yellowing leaves\"*\n"
        "• *\"Wheat fertilizer schedule\"* or *\"Soil pH correction\"*\n"
        "• *\"Well (Kuvo) cost\"*, *\"Drip 55% subsidy\"*, *\"Cold storage\"*, or *\"Today mandi price\"*\n\n"
        "💡 For field-specific emergencies or local KVK guidance, you can also attach a photo in our **Contact** page."
    ), ""


def ask_farmer_assistant(
    *,
    message: str,
    language: str = "gu",
    history: Iterable[Mapping[str, object]] | None = None,
    farm_context: str = "",
) -> dict[str, object]:
    """Answer any farmer query using the live LLM when configured, else the multilingual engine."""
    clean_message = (message or "").strip()
    lang = _detect_script_language(clean_message, language)

    if provider.is_configured():
        convo: list[dict[str, str]] = []
        for item in history or ():
            role = str(item.get("role") or "").strip()
            text = str(item.get("text") or item.get("content") or "").strip()
            if role in ("user", "assistant") and text:
                convo.append({"role": role, "content": text})
        convo.append({"role": "user", "content": clean_message})
        portal_hint = (
            "AgriSathi web portal sections the farmer can use directly: "
            "Smart Irrigation Packages, Well (Kuvo) Construction Calculator, A-to-Z Subsidies, "
            "Crop Insurance Plans, Cold Storage Solutions, Destroyed Crop Relief (72h photo claim), "
            "Agri Events & Melas, Live Mandi Prices, and Equipment Rentals."
        )
        combined_context = f"{portal_hint}\n{farm_context}".strip()
        try:
            reply_text = provider.chat(convo, farm_context=combined_context, language=lang)
            return {
                "success": True,
                "reply": reply_text,
                "mode": "ai",
                "ai_configured": True,
                "model": provider.get_model(),
                "topic_id": "",
                "language": lang,
            }
        except provider.AssistantProviderError:
            # Degrade gracefully so farmers still get instant practical advice if upstream times out.
            reply_text, topic_id = _match_offline_topic(clean_message, lang)
            return {
                "success": True,
                "reply": reply_text,
                "mode": "fallback",
                "ai_configured": True,
                "upstream_fallback": True,
                "model": provider.get_model(),
                "topic_id": topic_id,
                "language": lang,
            }

    reply_text, topic_id = _match_offline_topic(clean_message, lang)
    return {
        "success": True,
        "reply": reply_text,
        "mode": "fallback",
        "ai_configured": False,
        "model": "",
        "topic_id": topic_id,
        "language": lang,
    }
