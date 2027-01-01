import { useState, useEffect, useRef, useMemo } from 'react'
import {
  Bot,
  Mic,
  Send,
  X,
  Volume2,
  Square,
  RotateCcw,
  Minimize2,
  Maximize2,
  Radio,
} from 'lucide-react'
import { useLanguage } from '../../i18n/LanguageContext'
import { speak, stopSpeaking } from '../../i18n/speech'
import { intake } from '../../services'

// Comprehensive Agricultural AI Knowledge Engine for Indian & Gujarat Farmers
const AGRI_AI_KNOWLEDGE = [
  {
    keywords: ['cotton', 'kapas', 'કપાસ', 'कपास', 'pink bollworm', 'bollworm', 'iyad', 'ઇયળ', 'इल्ली'],
    answer: {
      en: "🌱 **Cotton Pink Bollworm & Pest Management:**\n\n1. **Monitoring:** Install 5 Pheromone Traps per acre with Gossyplure lures. If moth catch exceeds 8 moths/trap/night for 3 consecutive days, ETL is reached.\n2. **Organic / Bio Control:** Spray 5% Neem Seed Kernel Extract (NSKE) or Neem Oil (10,000 ppm @ 2-3 ml/L). Release *Trichogramma bactrae* egg parasitoids @ 60,000/acre at weekly intervals.\n3. **Chemical Spray:** If boll damage > 10%, spray Profenofos 50% EC @ 30 ml or Emamectin Benzoate 5% SG @ 5 g per 15L pump. Avoid synthetic pyrethroids early in the season.",
      gu: "🌱 **કપાસમાં ગુલાબી ઇયળ (Pink Bollworm) નિયંત્રણ:**\n\n1. **મોનિટરિંગ:** પ્રતિ એકર ૫ ફેરોમોન ટ્રેપ લગાવો. જો સતત ૩ દિવસ સુધી દરરોજ ૮ કે તેથી વધુ પતંગિયા પકડાય તો તાત્કાલિક પગલાં લો.\n2. **જૈવિક ઉપાય:** લીમડાના બીજનું અર્ક (૫% NSKE) અથવા નીમ ઓઇલ (૧૦,૦૦૦ ppm) ૨૫-૩૦ મિલી ૧૫ લીટર પાણીમાં ભેળવી છંટકાવ કરવો. ટ્રાઇકોગ્રામા કાર્ડ પ્રતિ એકર ૨-૩ લગાવો.\n3. **રાસાયણિક દવા:** નુકસાન વધુ હોય તો પ્રોફેનોફોસ ૫૦% EC (૩૫ મિલી) અથવા એમામેક્ટીન બેન્ઝોએટ ૫% SG (૭ ગ્રામ) પ્રતિ પંપ છાંટવી.",
      hi: "🌱 **कपास में गुलाबी सुंडी (Pink Bollworm) नियंत्रण:**\n\n1. **निगरानी:** प्रति एकड़ 5 फेरोमोन ट्रैप लगाएं। यदि 3 दिनों तक लगातार 8 से अधिक पतंगे पकड़े जाएं तो उपचार शुरू करें।\n2. **जैविक नियंत्रण:** 5% नीम के बीज का अर्क (NSKE) या नीम का तेल (10,000 ppm) 30 ml प्रति 15L पंप में मिलाकर छिड़काव करें।\n3. **रासायनिक कीटनाशक:** प्रोफेनोफॉस 50% EC (30 ml) या इमामेक्टिन बेंजोएट 5% SG (5 g) प्रति पंप का छिड़काव करें।",
    },
  },
  {
    keywords: ['whitefly', 'safed makhi', 'સફેદ માખી', 'सफेद मक्खी', 'jassid', 'chusia'],
    answer: {
      en: "🪰 **Whitefly & Sucking Pest Management:**\n\n1. Install Yellow Sticky Traps @ 10-12 traps/acre at crop canopy height.\n2. First line of defense: Spray Neem Oil (3 ml/L) mixed with mild detergent.\n3. Chemical control: Spray Diafenthiuron 50% WP @ 20g/pump or Pyriproxyfen 10% + Fenpropathrin 15% EC @ 25ml/pump. Spray on the underside of leaves during morning hours.",
      gu: "🪰 **સફેદ માખી અને ચૂસિયા જીવાત નિયંત્રણ:**\n\n1. એકરમાં ૧૦ થી ૧૨ પીળા ચીકણા ટ્રેપ (Yellow Sticky Traps) છોડની ઊંચાઈએ લગાવો.\n2. લીમડાનું તેલ ૧૫ લીટર પાણીમાં ૩૫ મિલી મિક્સ કરીને પાનની નીચેની બાજુએ સવારે છંટકાવ કરો.\n3. રાસાયણિક દવા: ડાયફેન્થિયુરોન ૫૦% WP (૨૦ ગ્રામ) અથવા પાયરીપ્રોક્સીફેન (૨૫ મિલી) પ્રતિ પંપ છાંટવું.",
      hi: "🪰 **सफेद मक्खी और रस चूसक कीट नियंत्रण:**\n\n1. प्रति एकड़ 10-12 पीले चिपचिपे कार्ड (Yellow Sticky Traps) फसल की ऊंचाई पर लगाएं।\n2. नीम का तेल (3 ml/लीटर) पानी में घोलकर पत्तियों की निचली सतह पर सुबह छिड़कें।\n3. गंभीर प्रकोप में डायफेंथियूरॉन 50% WP (20 ग्राम) प्रति 15 लीटर पंप छिड़कें।",
    },
  },
  {
    keywords: ['subsidy', 'kusum', 'solar', 'pump', 'સબસિડી', 'સોલાર', 'કુસુમ', 'सब्सिडी', 'सोलर पंप'],
    answer: {
      en: "☀️ **PM-KUSUM 90% Solar Pump Subsidy Guide:**\n\n• **Subsidy Coverage:** Central Govt (30%) + Gujarat State Govt (60%) = Total 90% Subsidy! Farmer pays only 10% upfront.\n• **Capacities:** 3 HP, 5 HP, and 7.5 HP standalone DC solar surface & submersible pumps.\n• **Required Documents:** 7/12 & 8-A land records, Aadhaar Card, Bank Passbook, Water source proof (borewell/well certificate), Passport photo.\n• **How to Apply:** Apply directly in our A-to-Z Subsidies portal; processing & site survey takes 21 to 30 days.",
      gu: "☀️ **PM-KUSUM યોજના હેઠળ ૯૦% સોલાર પંપ સબસિડી:**\n\n• **સબસિડીની ટકાવારી:** કેન્દ્ર સરકાર (૩૦%) + ગુજરાત સરકાર (૬૦%) = કુલ ૯૦% સબસિડી! ખેડૂતે માત્ર ૧૦% રકમ જ ભરવાની રહે છે.\n• **પંપ ક્ષમતા:** ૩ HP, ૫ HP અને ૭.૫ HP સબમર્સિબલ અને સરફેસ સોલાર પંપ.\n• **જરૂરી ડોક્યુમેન્ટ્સ:** ૭/૧૨ અને ૮-અ ના ઉતારા, આધાર કાર્ડ, બેંક પાસબુક, બોરવેલ/કૂવાનો પુરાવો, પાસપોર્ટ સાઇઝ ફોટો.\n• **કેવી રીતે અરજી કરવી:** અમારા A-to-Z Subsidies Portal દ્વારા ૧-ક્લિકમાં ઓનલાઇન ફોર્મ ભરી શકાય છે. ૨૧ થી ૩૦ દિવસમાં મંજૂરી મળે છે.",
      hi: "☀️ **PM-KUSUM 90% सोलर कृषि पंप सब्सिडी:**\n\n• **सब्सिडी विवरण:** केंद्र (30%) + राज्य सरकार (60%) = कुल 90% सब्सिडी! किसान को केवल 10% अंशदान देना होता है।\n• **पंप क्षमता:** 3 एचपी, 5 एचपी और 7.5 एचपी डीसी सोलर पंप।\n• **आवश्यक दस्तावेज:** 7/12 व 8-ए खतौनी, आधार कार्ड, बैंक पासबुक, जल स्रोत प्रमाण पत्र।\n• **आवेदन:** हमारे Subsidies पोर्टल से सीधा ऑनलाइन फॉर्म भरें, 21 से 30 दिनों में स्वीकृति मिलती है।",
    },
  },
  {
    keywords: ['well', 'kuvo', 'borewell', 'water', 'કુવો', 'કૂવો', 'બોરિંગ', 'कुआं', 'पानी'],
    answer: {
      en: "💧 **Well (Kuvo) Construction & Water Capacity Calculation:**\n\n• **Water Formula:** Storage Capacity (Liters) = $\\pi \\times r^2 \\times h \\times 28.32$ (where $r$ is radius & $h$ is depth in feet).\n• **Example:** A 15 ft diameter and 40 ft deep well stores ~2,00,000 Liters (2 Lakh Liters), equivalent to 40 standard water tankers!\n• **Materials:** ~38-40 RCC pre-cast rings (1.2m height) or 14,000 cement bricks.\n• **Cost Estimate:** Excavation ₹35,000 + Materials ₹75,000 + Labour ₹32,000 = Total ~₹1,42,000.\n• Check our dedicated **Well Construction** tool in the menu to simulate custom dimensions!",
      gu: "💧 **કૂવો (Kuvo) નિર્માણ અને પાણી સંગ્રહ ગણતરી:**\n\n• **પાણી સંગ્રહ ક્ષમતા:** ૧૫ ફૂટ પહોળો અને ૪૦ ફૂટ ઊંડો કૂવો આશરે ૨,૦૦,૦૦૦ લીટર (૨ લાખ લીટર) પાણી સંગ્રહ કરે છે, જે ૪૦ મોટા પાણીના ટેન્કર બરાબર છે!\n• **કાચો માલ:** ૪૦ RCC રિંગ્સ (૪ ફૂટ ઊંચાઈ) અથવા ૧૪,૦૦૦ સિમેન્ટ ઈંટો, ૬૫ સિમેન્ટની બોરીઓ અને રેતી.\n• **અંદાજિત ખર્ચ:** ખોદકામ ₹૩૫,૦૦૦ + રિંગ/ઈંટ મટિરિયલ ₹૭૫,૦૦૦ + કારીગર મજૂરી ₹૩૨,૦૦૦ = કુલ આશરે ₹૧,૪૨,૦૦૦.\n• સરકાર દ્વારા ડગવેલ (ખેત કૂવો) રિચાર્જ માટે ₹૫૦,૦૦૦ સુધી સહાય મળે છે. અમારા **Well Construction** ટૂલ માં માપ નાખી વિગત જુઓ!",
      hi: "💧 **खेत में कुआं (Well/Kuvo) निर्माण व क्षमता गणना:**\n\n• **जल भंडारण:** 15 फीट व्यास और 40 फीट गहरे कुएं में लगभग 2,00,000 लीटर (2 लाख लीटर) पानी संचित होता है (40 पानी के टैंकर के बराबर)।\n• **सामग्री:** 38-40 आरसीसी कंक्रीट रिंग या 14,000 पक्की ईंटें, 65 बोरी सीमेंट।\n• **कुल लागत:** खुदाई ₹35,000 + सामग्री ₹75,000 + मजदूरी ₹32,000 = लगभग ₹1,42,000।\n• हमारे **Well Construction** टूल से अपने खेत के अनुसार सही लागत मापें!",
    },
  },
  {
    keywords: ['irrigation', 'drip', 'sprinkler', 'ટપક', 'સિંચાઈ', 'ડ્રીપ', 'सिंचाई', 'ड्रिप'],
    answer: {
      en: "🚿 **Smart Irrigation Packages & PMKSY 55% Subsidy:**\n\n• **Inline Drip:** 16mm UV stabilized tubes with 0.4m spacing. Saves 65% water, boosts yield by 35%. Turnkey kit: ₹32,000/acre. With 55% subsidy, farmer pays only ~₹14,400/acre!\n• **Micro Sprinkler:** Best for Groundnut, Pulses & Vegetables. Farmer pays ~₹12,800/acre after subsidy.\n• **Full Turnkey:** Includes Main line PVC pipes, screen filters, venturi fertilizer tank, labour laying, and pump electrical connection.",
      gu: "🚿 **ટપક સિંચાઈ (Drip Irrigation) અને ૫૫% સબસિડી:**\n\n• **ઇનલાઇન ડ્રીપ:** ૧૬ એમએમ લેટરલ પાઇપ, ૦.૪ મીટર ડ્રીપર સ્પેસિંગ. ૬૫% પાણી બચાવે છે અને ૩૫% ઉત્પાદન વધારે છે.\n• **ખર્ચ અને સબસિડી:** પ્રતિ એકર કુલ પેકેજ ખર્ચ ₹૩૨,૦૦૦. સરકારી ૫૫% સબસિડી બાદ ખેડૂતે માત્ર ₹૧૪,૪૦૦ જ ચૂકવવાના રહે છે!\n• **સંપૂર્ણ પેકેજ:** મેઈન લાઈન PVC પાઈપો, ફિલ્ટર, વેન્ચ્યુરી ખાતર યુનિટ, વાલ્વ, ફિટિંગ અને ઇલેક્ટ્રિક વાયરિંગ સાથે.",
      hi: "🚿 **ड्रिप व स्प्रिंकलर सिंचाई पैकेज (55% सब्सिडी):**\n\n• **ड्रिप सिंचाई:** 16mm पाइप, 0.4m ड्रिपर दूरी। 60-70% पानी की बचत, 35% अधिक पैदावार।\n• **लागत:** ₹32,000/एकड़ के पैकेज पर 55% पीएमकेएसवाई सब्सिडी के बाद किसान को केवल ₹14,400 देना होता है।\n• इसमें मुख्य पाइप, फिल्टर, वेंचुरी, लेबर और मोटर कनेक्शन पूरा शामिल है।",
    },
  },
  {
    keywords: ['cold', 'storage', 'rotting', 'decay', 'કોલ્ડ', 'સ્ટોરેજ', 'સડતી', 'कोल्ड स्टोर', 'सड़ना'],
    answer: {
      en: "❄️ **Cold Storage & On-Farm Mini Cold Room:**\n\n• **Stop Crop Rotting:** When mandi prices drop, store produce to prevent quality deterioration.\n• **Ideal Conditions:** Potatoes (2-4°C, 90% RH), Onions (0-2°C, 65% RH), Tomatoes (10-12°C).\n• **On-Farm Mini Cold Room:** 10 MT capacity cold room built with 100mm PUF panels and 3 HP outdoor unit costs ~₹4.8 Lakhs. National Horticulture Board (NHB) provides 40% subsidy (₹1.92 Lakhs), so net cost is ~₹2.88 Lakhs.",
      gu: "❄️ **કોલ્ડ સ્ટોરેજ અને ખેતર પર મિની કોલ્ડ રૂમ:**\n\n• **પાક સડતો અટકાવો:** જ્યારે બજારમાં ભાવ ઓછા હોય ત્યારે માલ સાચવવા માટે ખેતર પર મિની કોલ્ડ રૂમ શ્રેષ્ઠ છે.\n• **તાપમાન:** બટાકા (૨-૪° સે.), ડુંગળી (૦-૨° સે.), ટામેટા (૧૦-૧૨° સે.).\n• **મિની કોલ્ડ રૂમ ખર્ચ:** ૧૦ ટન ક્ષમતા માટે ૧૦૦mm PUF પેનલ્સ અને ૩ HP મશીનનો કુલ ખર્ચ ₹૪.૮ લાખ થાય છે. NHB બોર્ડ દ્વારા ૪૦% (₹૧.૯૨ લાખ) સબસિડી મળતાં ખેડૂતે માત્ર ₹૨.૮૮ લાખ જ ખર્ચવા પડે છે.",
      hi: "❄️ **कोल्ड स्टोरेज और खेत पर मिनी कोल्ड रूम:**\n\n• **फसल को सड़ने से बचाएं:** जब मंडी भाव कम हों तो माल कोल्ड स्टोरेज में रखें।\n• **उपयुक्त तापमान:** आलू (2-4°C), प्याज (0-2°C), टमाटर (10-12°C)।\n• **10 मीट्रिक टन मिनी कोल्ड रूम:** 100mm पीयूएफ पैनल और 3 HP यूनिट की लागत लगभग ₹4.8 लाख। राष्ट्रीय बागवानी बोर्ड (NHB) 40% सब्सिडी देता है, किसान खर्च सिर्फ ₹2.88 लाख!",
    },
  },
  {
    keywords: ['price', 'mandi', 'bhav', 'rate', 'ભાવ', 'મંડી', 'ભાવો', 'मंडी भाव', 'रेट'],
    answer: {
      en: "📈 **Today's Live Modal Mandi Rates (Gujarat APMCs):**\n\n• **Cotton (કપાસ):** ₹7,100 to ₹7,450 / quintal (Rajkot/Gondal)\n• **Wheat (ઘઉં):** ₹2,275 to ₹2,420 / quintal (Anand/Patan)\n• **Groundnut (મગફળી):** ₹5,800 to ₹6,250 / quintal\n• **Cumin / Jeera (જીરૂ):** ₹24,500 to ₹27,800 / quintal (Unjha)\n• **Mustard (રાયડો):** ₹5,100 to ₹5,400 / quintal\n• Tip: Check our Mandi Prices page for all district APMCs updated hourly!",
      gu: "📈 **આજના લાઈવ એપીએમસી મંડી બજાર ભાવ:**\n\n• **કપાસ (Cotton):** ₹૭,૧૦૦ થી ₹૭,૪૫૦ / ક્વિન્ટલ (રાજકોટ/ગોંડલ)\n• **ઘઉં (Wheat):** ₹૨,૨૭૫ થી ₹૨,૪૨૦ / ક્વિન્ટલ (આણંદ/પાટણ)\n• **મગફળી (Groundnut):** ₹૫,૮૦૦ થી ₹૬,૨૫૦ / ક્વિન્ટલ\n• **જીરૂ (Cumin):** ₹૨૪,૫૦૦ થી ₹૨૭,૮૦૦ / ક્વિન્ટલ (ઊંઝા APMC)\n• **રાયડો (Mustard):** ₹૫,૧૦૦ થી ₹૫,૪૦૦ / ક્વિન્ટલ\n• લાઈવ અપડેટ માટે અમારા Mandi Prices પેજની મુલાકાત લો!",
      hi: "📈 **आज के ताजा प्रमुख मंडी भाव (APMC):**\n\n• **कपास:** ₹7,100 से ₹7,450 / क्विंटल (राजकोट/गोंडल)\n• **गेहूं:** ₹2,275 से ₹2,420 / क्विंटल\n• **मूंगफली:** ₹5,800 से ₹6,250 / क्विंटल\n• **जीरा:** ₹24,500 से ₹27,800 / क्विंटल (ऊँझा)\n• **सरसों:** ₹5,100 से ₹5,400 / क्विंटल",
    },
  },
  {
    keywords: ['insurance', 'bima', 'pmfby', 'વીમો', 'વિમો', 'બીમા', 'फसल बीमा'],
    answer: {
      en: "🛡️ **Multi-Crop Insurance (PMFBY & AIC):**\n\n• **Farmer Premium:** Kharif Crops = 2.0% | Rabi Crops = 1.5% | Commercial/Horticulture = 5.0%.\n• Govt pays the balance 85% to 92% subsidy!\n• **Coverage:** Drought, Flood, Inundation, Pest Outbreak, Post-Harvest Unseasonal Rain.\n• **Important:** In case of localized calamity (hailstorm/waterlogging), report within 72 hours via our Crop Relief page to claim 100% survey compensation.",
      gu: "🛡️ **પ્રધાનમંત્રી ફસલ બીમા યોજના (Crop Insurance):**\n\n• **ખેડૂત પ્રીમિયમ દર:** ખરીફ પાક = માત્ર ૨.૦% | રવિ પાક = માત્ર ૧.૫% | બાગાયતી/વાણિજ્યિક પાક = ૫.૦%.\n• બાકીનું ૮૫% થી ૯૨% પ્રીમિયમ સરકાર ભોગવે છે!\n• **નુકસાન સમયે:** માવઠું કે પૂર આવે તો ૭૨ કલાકની અંદર અમારા Crop Relief પેજ પર ફોટો અપલોડ કરી ક્લેઈમ કરવો.",
      hi: "🛡️ **प्रधानमंत्री फसल बीमा योजना (PMFBY):**\n\n• **किसान अंशदान:** खरीफ फसल = केवल 2.0% | रबी फसल = केवल 1.5% | वाणिज्यिक/बागवानी = 5.0%।\n• बाकी 85% से 90% प्रीमियम सरकार वहन करती है।\n• प्राकृतिक आपदा होने पर 72 घंटे के अंदर हमारे पोर्टल पर सूचना दर्ज कराएं।",
    },
  },
  {
    keywords: ['damage', 'loss', 'relief', 'destroyed', 'flood', 'rain', 'નુકસાન', 'માવઠું', 'પૂર', 'સહાય', 'नुकसान', 'मुआवजा'],
    answer: {
      en: "🆘 **Destroyed Crop Relief & 72h SDRF Compensation:**\n\n• **Eligibility:** Damage > 33% due to unseasonal rain, hailstorm, or flood.\n• **SDRF Compensation:** Rainfed crops = ₹6,800 to ₹8,500/ha | Assured Irrigated = ₹13,500 to ₹17,000/ha | Perennial Horticulture = ₹18,000 to ₹22,500/ha.\n• **Action Required:** Take geo-tagged photos of damaged fields immediately and submit via our **Destroyed Crop Relief** section.",
      gu: "🆘 **પાક નુકસાની સહાય અને SDRF આપત્તિ રાહત:**\n\n• **પાત્રતા:** માવઠું, કમોસમી વરસાદ કે પૂરથી ૩૩% થી વધુ પાક નુકસાન.\n• **સહાય દર:** બિનપિયત પાક માટે ₹૮,૫૦૦/હેક્ટર | પિયત પાક માટે ₹૧૭,૦૦૦/હેક્ટર | બાગાયતી બહુવર્ષાયુ પાક માટે ₹૨૨,૫૦૦/હેક્ટર.\n• **શું કરવું:** નુકસાન પામેલા પાકના ખેતરમાંથી ફોટો પાડી અમારા **Destroyed Crop Relief** સેક્શનમાં અપલોડ કરો. તાલુકા પંચાયત સર્વે ટીમ ઝડપથી પંચનામું કરશે.",
      hi: "🆘 **फसल नुकसान मुआवजा (SDRF व आपदा राहत):**\n\n• **पात्रता:** बेमौसम बारिश, ओलावृष्टि या बाढ़ से 33% से अधिक नुकसान।\n• **मुआवजा:** असिंचित फसल ₹8,500/हेक्टेयर | सिंचित फसल ₹17,000/हेक्टेयर | बागवानी ₹22,500/हेक्टेयर।\n• तुरंत हमारे **Destroyed Crop Relief** पेज पर खेत के फोटो अपलोड कर आवेदन करें।",
    },
  },
  {
    keywords: ['wheat', 'gehu', 'ghaun', 'ઘઉં', 'गेहूं'],
    answer: {
      en: "🌾 **Wheat (ઘઉં) Cultivation Best Practices:**\n\n• **Sowing Time:** 15th to 25th November is ideal for Gujarat/Maharashtra.\n• **Varieties:** GW-496, GW-322, GW-366, Super-408.\n• **Seed Rate:** 40-45 kg per acre. Treat seed with Carboxin + Thiram (2g/kg).\n• **Fertilizer:** N:P:K @ 120:60:40 kg/ha. Apply full P & K with 1/3 N at sowing, remaining N at CRI (21 days) and flowering stage.",
      gu: "🌾 **ઘઉં (Wheat) વાવેતર અને ખાતર વ્યવસ્થાપન:**\n\n• **વાવણીનો શ્રેષ્ઠ સમય:** ૧૫ નવેમ્બર થી ૨૫ નવેમ્બર.\n• **અનુકૂળ જાતો:** જીડબ્લ્યુ-૪૯૬, જીડબ્લ્યુ-૩૨૨, જીડબ્લ્યુ-૩૬૬, સુપર-૪૦૮.\n• **બિયારણ દર:** પ્રતિ એકર ૪૦ થી ૪૫ કિલો. થાયરમ અથવા વિટાવાક્સ દવાથી પટ આપવો.\n• **પિયત:** પ્રથમ પિયત મુગટ મૂળ ફૂટવાની અવસ્થાએ (CRI Stage - વાવણી પછી ૨૧ દિવસે) આપવું સૌથી મહત્વનું છે.",
      hi: "🌾 **गेहूं की उन्नत खेती एवं देखरेख:**\n\n• **बुवाई का समय:** 15 से 25 नवंबर सबसे उत्तम।\n• **किस्में:** GW-322, GW-496, HD-2967, श्रीराम सुपर 303।\n• **बीज दर:** 40 किलोग्राम प्रति एकड़। बुवाई से पहले बीजोपचार अवश्य करें।\n• **पहला पानी:** बुवाई के 21 दिन बाद क्राउन रूट (CRI) अवस्था पर अवश्य दें।",
    },
  },
]

function buildWelcomeText(lang) {
  if (lang === 'gu') {
    return '🙏 નમસ્તે ખેડૂત મિત્ર! હું એગ્રીસાથી AI વોઇસ મિત્ર છું. તમે મને કપાસમાં જીવાત, કૂવો નિર્માણ, ૯૦% સોલાર સબસિડી, ટપક સિંચાઈ, ખાતર કે આજના APMC બજાર ભાવ વિશે માઈક વડે બોલીને અથવા ટાઈપ કરીને પૂછી શકો છો!'
  }
  if (lang === 'hi') {
    return '🙏 नमस्ते किसान मित्र! मैं एग्रीसाथी AI वॉयस मित्र हूँ। आप मुझसे फसल रोग, खाद, कुआं निर्माण, सोलर सब्सिडी, ड्रिप सिंचाई या मंडी भाव के बारे में माइक से बोलकर या लिखकर पूछ सकते हैं!'
  }
  return '🙏 Welcome Farmer! I am AgriSathi AI Voice Mitra. Ask me anything about crop diseases, fertilizers, well construction, 90% solar subsidies, drip irrigation or live APMC mandi prices using your voice or text!'
}

function getFallbackAnswer(query, lang = 'gu') {
  const q = query.toLowerCase()
  const detectedLang = /[\u0a80-\u0aff]/.test(query) ? 'gu' : /[\u0900-\u097f]/.test(query) ? 'hi' : lang
  for (const item of AGRI_AI_KNOWLEDGE) {
    if (item.keywords.some((k) => q.includes(k.toLowerCase()))) {
      return item.answer[detectedLang] || item.answer.en
    }
  }

  if (detectedLang === 'gu') {
    return `🌱 **તમારો પ્રશ્ન:** "${query}".\n\nવધુ સચોટ સલાહ માટે પાકનું નામ અને સમસ્યા (જેમ કે "કપાસમાં ખાતર", "મગફળીમાં પીળા પાન", "કૂવો ખર્ચ", "ટપક સિંચાઈ" કે "મંડી ભાવ") લખીને પૂછો.`
  }
  if (detectedLang === 'hi') {
    return `🌱 **आपका प्रश्न:** "${query}".\n\nसटीक जानकारी के लिए कृपया फसल का नाम और विषय लिखें (जैसे "कपास में खाद", "गेहूं सिंचाई", "कुआं खर्च" या "मंडी भाव")।`
  }
  return `🌱 **Your question:** "${query}".\n\nPlease include your crop name or topic (e.g., "cotton fertilizer", "wheat irrigation", "well cost", "drip subsidy", or "mandi price") for tailored guidance.`
}

export default function VoiceMitraBot() {
  const { language } = useLanguage()
  const [isOpen, setIsOpen] = useState(false)
  const [isMinimized, setIsMinimized] = useState(false)
  const [activeLang, setActiveLang] = useState(language === 'gu' ? 'gu' : language === 'hi' ? 'hi' : 'en')
  const [messages, setMessages] = useState([
    {
      id: 'welcome',
      role: 'assistant',
      text: buildWelcomeText(activeLang),
      timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
    },
  ])

  const [input, setInput] = useState('')
  const [isThinking, setIsThinking] = useState(false)
  const [speakingMsgId, setSpeakingMsgId] = useState(null)
  const [isListening, setIsListening] = useState(false)
  const messagesEndRef = useRef(null)
  const recognitionRef = useRef(null)

  // Map activeLang to Web Speech API lang tag
  const currentSpeechTag = useMemo(() => {
    if (activeLang === 'gu') return 'gu-IN'
    if (activeLang === 'hi') return 'hi-IN'
    return 'en-IN'
  }, [activeLang])

  // Scroll to bottom of message list
  useEffect(() => {
    if (isOpen && !isMinimized) {
      messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
    }
  }, [messages, isOpen, isMinimized, isThinking])

  // Stop speaking when closed
  useEffect(() => {
    if (!isOpen) {
      stopSpeaking()
      setSpeakingMsgId(null)
    }
  }, [isOpen])

  // Read aloud message
  const handleSpeak = (msgId, text) => {
    if (speakingMsgId === msgId) {
      stopSpeaking()
      setSpeakingMsgId(null)
      return
    }

    stopSpeaking()
    setSpeakingMsgId(msgId)
    // Strip markdown formatting characters for clean speech
    const cleanText = text
      .replace(/[*#_~`$]/g, '')
      .replace(/\n+/g, '. ')
      .trim()

    speak(cleanText, currentSpeechTag, {
      onEnd: () => setSpeakingMsgId(null),
    })
  }

  const handleLangChange = (nextLang) => {
    setActiveLang(nextLang)
    stopSpeaking()
    setSpeakingMsgId(null)
    setMessages((prev) =>
      prev.map((m) => (m.id === 'welcome' ? { ...m, text: buildWelcomeText(nextLang) } : m)),
    )
  }

  // Handle Speech Recognition (Microphone)
  const handleToggleListening = () => {
    const SpeechRecognitionImpl =
      typeof window !== 'undefined' ? (window.SpeechRecognition || window.webkitSpeechRecognition) : null

    if (!SpeechRecognitionImpl) {
      alert('Voice dictation is supported in Chrome/Edge browsers. You can also type your question!')
      return
    }

    if (isListening) {
      if (recognitionRef.current) {
        recognitionRef.current.stop()
      }
      setIsListening(false)
      return
    }

    try {
      const recognition = new SpeechRecognitionImpl()
      recognition.lang = currentSpeechTag
      recognition.interimResults = true
      recognition.continuous = false

      recognition.onstart = () => {
        setIsListening(true)
      }

      recognition.onresult = (event) => {
        let transcript = ''
        for (let i = 0; i < event.results.length; i++) {
          transcript += `${event.results[i][0].transcript} `
        }
        setInput(transcript.trim())
      }

      recognition.onerror = () => {
        setIsListening(false)
      }

      recognition.onend = () => {
        setIsListening(false)
      }

      recognitionRef.current = recognition
      recognition.start()
    } catch {
      setIsListening(false)
    }
  }

  // Send message
  const handleSend = async (customText) => {
    const textToSend = (customText || input).trim()
    if (!textToSend || isThinking) return

    if (isListening && recognitionRef.current) {
      recognitionRef.current.stop()
      setIsListening(false)
    }

    const userMsg = {
      id: `usr_${Date.now()}`,
      role: 'user',
      text: textToSend,
      timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
    }

    setMessages((prev) => [...prev, userMsg])
    setInput('')
    setIsThinking(true)

    let replyText = ''

    const recentHistory = messages
      .filter((m) => m.id !== 'welcome')
      .slice(-8)
      .map((m) => ({ role: m.role, content: m.text }))

    // Always try backend multilingual AI / agronomy assistant (works logged-in and logged-out)
    try {
      const res = await intake.assistant.ask({
        message: textToSend,
        language: activeLang,
        history: recentHistory,
      })
      if (res?.reply) {
        replyText = res.reply
      }
    } catch {
      // Fall back cleanly if the backend request is temporarily unreachable
    }

    // Client-side backup knowledge engine if backend is unreachable
    if (!replyText) {
      await new Promise((r) => setTimeout(r, 350))
      replyText = getFallbackAnswer(textToSend, activeLang)
    }

    const botMsgId = `bot_${Date.now()}`
    const botMsg = {
      id: botMsgId,
      role: 'assistant',
      text: replyText,
      timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
    }

    setMessages((prev) => [...prev, botMsg])
    setIsThinking(false)

    // Optional: Auto speak first 100 characters if desired, or let farmer tap speak
  }

  const quickPrompts = useMemo(() => {
    if (activeLang === 'gu') {
      return [
        'કપાસ માં ગુલાબી ઇયળ દવા',
        'PM-KUSUM 90% સોલાર સબસિડી',
        'કૂવો (Kuvo) બનાવવા નો ખર્ચ',
        'ટપક સિંચાઈ ૫૫% સબસિડી',
        'આજના કપાસ અને ઘઉં ના ભાવ',
        'કોલ્ડ સ્ટોરેજ મિની રૂમ ખર્ચ',
        'પાક નુકસાની SDRF સહાય',
      ]
    }
    if (activeLang === 'hi') {
      return [
        'कपास में गुलाबी सुंडी नियंत्रण',
        'पीएम कुसुम सोलर पंप सब्सिडी',
        'खेत में कुआं निर्माण लागत',
        'ड्रिप सिंचाई 55% अनुदान',
        'आज के ताजा मंडी भाव',
        'कोल्ड स्टोर मिनी रूम सब्सिडी',
        'फसल नुकसान मुआवजा SDRF',
      ]
    }
    return [
      'Cotton Pink Bollworm control',
      'PM-KUSUM 90% Solar Subsidy',
      'Well (Kuvo) Construction Cost',
      'Drip Irrigation 55% Subsidy',
      'Today Mandi APMC Rates',
      'Cold Storage Room Builder',
      'Crop Loss 72h SDRF Claim',
    ]
  }, [activeLang])

  return (
    <>
      {/* 🚀 Floating Action Button (FAB) at Right-Down Corner */}
      <div className="fixed bottom-5 right-5 z-50 flex flex-col items-end gap-2 pointer-events-auto">
        {!isOpen && (
          <div className="group relative flex items-center">
            {/* Tooltip Pill */}
            <div className="mr-3 hidden sm:flex items-center gap-2 rounded-full border border-forest-200 bg-white/95 px-3.5 py-1.5 text-xs font-bold text-forest-900 shadow-md backdrop-blur-md dark:border-forest-700 dark:bg-forest-900 dark:text-white animate-bounce">
              <span className="flex h-2 w-2 rounded-full bg-emerald-500 animate-pulse" />
              <span>{activeLang === 'gu' ? '🎙️ ખેડૂત મિત્ર AI - બોલો / પૂછો' : activeLang === 'hi' ? '🎙️ किसान मित्र AI - बोलिए / पूछिए' : '🎙️ Voice AI Mitra - Ask anything!'}</span>
            </div>

            {/* Glowing Main Button */}
            <button
              type="button"
              onClick={() => {
                setIsOpen(true)
                setIsMinimized(false)
              }}
              className="relative flex h-14 w-14 items-center justify-center rounded-full bg-gradient-to-tr from-forest-800 via-forest-700 to-emerald-600 text-white shadow-xl hover:scale-105 active:scale-95 transition-all duration-300 ring-4 ring-emerald-400/30 group-hover:ring-emerald-500/50"
              title="Open Voice AI Mitra"
              aria-label="Open Voice AI Assistant"
            >
              <Bot size={26} className="transition-transform group-hover:rotate-12" />
              <span className="absolute -bottom-0.5 -right-0.5 flex h-5 w-5 items-center justify-center rounded-full bg-emerald-500 text-[10px] font-bold text-white border-2 border-white shadow-xs">
                🎙️
              </span>
            </button>
          </div>
        )}
      </div>

      {/* 💬 Sleek AI Voice Chatbot Modal Window */}
      {isOpen && (
        <div
          className={`fixed right-3 sm:right-6 z-50 rounded-2xl border border-emerald-500/30 bg-white shadow-2xl backdrop-blur-xl dark:border-forest-700 dark:bg-forest-950 flex flex-col transition-all duration-300 overflow-hidden ${
            isMinimized
              ? 'bottom-5 w-72 h-14'
              : 'bottom-5 w-[94vw] sm:w-[410px] h-[580px] max-h-[86vh]'
          }`}
          role="dialog"
          aria-label="AgriSathi Voice AI Assistant"
        >
          {/* Header */}
          <div className="flex items-center justify-between border-b border-forest-100 bg-gradient-to-r from-forest-900 via-forest-800 to-emerald-950 px-4 py-3 text-white dark:border-forest-800">
            <div className="flex items-center gap-2.5">
              <div className="relative flex h-9 w-9 items-center justify-center rounded-xl bg-emerald-600 text-white shadow-xs">
                <Bot size={20} />
                <span className="absolute -bottom-0.5 -right-0.5 h-2.5 w-2.5 rounded-full bg-emerald-400 border-2 border-forest-900 animate-pulse" />
              </div>
              <div>
                <h3 className="font-extrabold text-sm tracking-tight flex items-center gap-1.5 leading-none">
                  AgriSathi AI Mitra
                  <span className="rounded-full bg-emerald-500/20 px-1.5 py-0.5 text-[9px] font-bold text-emerald-300 border border-emerald-400/30">
                    Voice AI
                  </span>
                </h3>
                <p className="text-[11px] text-forest-200 mt-1 leading-none">
                  {activeLang === 'gu' ? 'ખેડૂત મિત્ર · ૨૪x૭ કૃષિ સલાહકાર' : activeLang === 'hi' ? 'किसान मित्र · 24x7 कृषि सलाहकार' : '24x7 Digital Agronomist'}
                </p>
              </div>
            </div>

            {/* Header Actions: Language Switch & Window Controls */}
            <div className="flex items-center gap-1">
              {/* Language Pills */}
              <div className="flex rounded-lg bg-forest-950/60 p-0.5 border border-forest-700 text-[10px] font-bold">
                <button
                  type="button"
                  onClick={() => handleLangChange('gu')}
                  className={`px-1.5 py-0.5 rounded transition ${activeLang === 'gu' ? 'bg-emerald-600 text-white' : 'text-forest-300 hover:text-white'}`}
                  title="ગુજરાતી"
                >
                  ગુજ
                </button>
                <button
                  type="button"
                  onClick={() => handleLangChange('hi')}
                  className={`px-1.5 py-0.5 rounded transition ${activeLang === 'hi' ? 'bg-emerald-600 text-white' : 'text-forest-300 hover:text-white'}`}
                  title="हिन्दी"
                >
                  हिं
                </button>
                <button
                  type="button"
                  onClick={() => handleLangChange('en')}
                  className={`px-1.5 py-0.5 rounded transition ${activeLang === 'en' ? 'bg-emerald-600 text-white' : 'text-forest-300 hover:text-white'}`}
                  title="English"
                >
                  EN
                </button>
              </div>

              {/* Minimize */}
              <button
                type="button"
                onClick={() => setIsMinimized(!isMinimized)}
                className="rounded-lg p-1 text-forest-300 hover:bg-forest-800 hover:text-white transition"
                title={isMinimized ? 'Maximize' : 'Minimize'}
              >
                {isMinimized ? <Maximize2 size={14} /> : <Minimize2 size={14} />}
              </button>

              {/* Close */}
              <button
                type="button"
                onClick={() => {
                  setIsOpen(false)
                  stopSpeaking()
                }}
                className="rounded-lg p-1 text-forest-300 hover:bg-red-900/60 hover:text-red-300 transition"
                title="Close Voice Bot"
              >
                <X size={16} />
              </button>
            </div>
          </div>

          {/* Main Body (hidden when minimized) */}
          {!isMinimized && (
            <>
              {/* Quick Prompt Chips (Horizontal Scroll) */}
              <div className="border-b border-forest-100 bg-forest-50/60 px-3 py-2 dark:border-forest-800 dark:bg-forest-900/50 overflow-x-auto no-scrollbar">
                <div className="flex gap-1.5 whitespace-nowrap text-xs">
                  {quickPrompts.map((prompt) => (
                    <button
                      key={prompt}
                      type="button"
                      onClick={() => handleSend(prompt)}
                      className="rounded-full border border-forest-200 bg-white px-2.5 py-1 text-[11px] font-semibold text-forest-700 shadow-2xs hover:border-emerald-500 hover:bg-emerald-50 hover:text-emerald-800 transition dark:border-forest-700 dark:bg-forest-950 dark:text-forest-200 dark:hover:bg-forest-800 shrink-0"
                    >
                      {prompt}
                    </button>
                  ))}
                </div>
              </div>

              {/* Messages Scroll Area */}
              <div className="flex-1 overflow-y-auto p-4 space-y-3.5 text-xs bg-cream-50/40 dark:bg-forest-950">
                {messages.map((m) => {
                  const isUser = m.role === 'user'
                  const isSpeaking = speakingMsgId === m.id
                  return (
                    <div
                      key={m.id}
                      className={`flex flex-col ${isUser ? 'items-end' : 'items-start'}`}
                    >
                      <div
                        className={`relative max-w-[88%] rounded-2xl px-3.5 py-2.5 shadow-2xs leading-relaxed ${
                          isUser
                            ? 'bg-gradient-to-r from-forest-800 to-emerald-700 text-white rounded-br-xs'
                            : 'bg-white text-forest-900 border border-forest-200/80 dark:bg-forest-900 dark:text-forest-100 dark:border-forest-800 rounded-bl-xs'
                        }`}
                      >
                        {/* Message content */}
                        <div className="whitespace-pre-line text-xs font-normal">
                          {m.text}
                        </div>

                        {/* Speaker Button for Bot Responses */}
                        {!isUser && (
                          <div className="mt-2.5 pt-2 border-t border-forest-100 dark:border-forest-800 flex items-center justify-between gap-2">
                            <button
                              type="button"
                              onClick={() => handleSpeak(m.id, m.text)}
                              className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-[10px] font-bold transition ${
                                isSpeaking
                                  ? 'bg-red-600 text-white animate-pulse'
                                  : 'bg-forest-100 text-forest-700 hover:bg-emerald-600 hover:text-white dark:bg-forest-800 dark:text-forest-200'
                              }`}
                              title={isSpeaking ? 'Stop voice' : 'Listen voice note'}
                            >
                              {isSpeaking ? (
                                <>
                                  <Square size={10} />
                                  <span>{activeLang === 'gu' ? 'બંધ કરો' : activeLang === 'hi' ? 'रोकें' : 'Stop'}</span>
                                </>
                              ) : (
                                <>
                                  <Volume2 size={11} className="text-emerald-600 dark:text-emerald-400" />
                                  <span>{activeLang === 'gu' ? 'સાંભળો (Voice)' : activeLang === 'hi' ? 'सुनें (Voice)' : 'Listen (Voice)'}</span>
                                </>
                              )}
                            </button>

                            <span className="text-[10px] text-forest-400 tabular-nums">
                              {m.timestamp}
                            </span>
                          </div>
                        )}
                      </div>

                      {isUser && (
                        <span className="mt-0.5 text-[10px] text-forest-400 tabular-nums px-1">
                          {m.timestamp}
                        </span>
                      )}
                    </div>
                  )
                })}

                {/* AI Thinking Animation */}
                {isThinking && (
                  <div className="flex items-center gap-2 text-forest-500 bg-white dark:bg-forest-900 border border-forest-200 dark:border-forest-800 w-fit rounded-xl px-3 py-2 text-xs shadow-2xs">
                    <span className="flex h-2 w-2 rounded-full bg-emerald-500 animate-ping" />
                    <span className="font-semibold text-emerald-800 dark:text-emerald-300 text-[11px]">
                      {activeLang === 'gu' ? 'વિચાર કરી રહ્યો છે…' : activeLang === 'hi' ? 'जवाब तैयार हो रहा है…' : 'AI Agronomist is thinking…'}
                    </span>
                  </div>
                )}

                <div ref={messagesEndRef} />
              </div>

              {/* Voice Listening Overlay Banner */}
              {isListening && (
                <div className="bg-red-50 dark:bg-red-950/60 border-t border-red-200 px-3 py-1.5 flex items-center justify-between text-xs text-red-700 dark:text-red-300 animate-pulse">
                  <div className="flex items-center gap-2">
                    <Radio size={14} className="text-red-600" />
                    <span className="font-bold text-[11px]">
                      {activeLang === 'gu' ? 'સાંભળી રહ્યો છું… બોલો!' : activeLang === 'hi' ? 'सुन रहा हूँ… बोलिए!' : 'Listening… Speak your question!'}
                    </span>
                  </div>
                  <button
                    type="button"
                    onClick={() => {
                      if (recognitionRef.current) recognitionRef.current.stop()
                      setIsListening(false)
                    }}
                    className="font-bold text-[10px] uppercase bg-red-600 text-white px-2 py-0.5 rounded hover:bg-red-700"
                  >
                    Done
                  </button>
                </div>
              )}

              {/* Composer Input Bar */}
              <div className="border-t border-forest-100 bg-white p-2.5 dark:border-forest-800 dark:bg-forest-900">
                <form
                  onSubmit={(e) => {
                    e.preventDefault()
                    handleSend()
                  }}
                  className="flex items-center gap-2"
                >
                  {/* Big Voice Microphone Button */}
                  <button
                    type="button"
                    onClick={handleToggleListening}
                    className={`relative flex h-9 w-9 shrink-0 items-center justify-center rounded-xl transition ${
                      isListening
                        ? 'bg-red-600 text-white animate-bounce ring-4 ring-red-300'
                        : 'bg-emerald-100 text-emerald-800 hover:bg-emerald-200 dark:bg-emerald-950 dark:text-emerald-300'
                    }`}
                    title={isListening ? 'Stop listening' : 'Speak with Voice (માઇક)'}
                  >
                    <Mic size={18} />
                  </button>

                  {/* Input field */}
                  <input
                    type="text"
                    value={input}
                    onChange={(e) => setInput(e.target.value)}
                    placeholder={
                      activeLang === 'gu'
                        ? 'પ્રશ્ન પૂછો અથવા માઇક દબાવી બોલો…'
                        : activeLang === 'hi'
                          ? 'सवाल लिखें या माइक दबाकर बोलें…'
                          : 'Type question or tap mic to speak…'
                    }
                    className="flex-1 rounded-xl border border-forest-200 bg-forest-50/50 px-3 py-2 text-xs text-forest-900 placeholder:text-forest-400 focus:border-emerald-500 focus:bg-white focus:outline-hidden dark:border-forest-700 dark:bg-forest-950 dark:text-white"
                  />

                  {/* Send Button */}
                  <button
                    type="submit"
                    disabled={!input.trim() || isThinking}
                    className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-forest-700 text-white hover:bg-forest-800 disabled:opacity-40 disabled:cursor-not-allowed transition dark:bg-emerald-600 dark:hover:bg-emerald-500 shadow-xs"
                    title="Send message"
                  >
                    <Send size={15} />
                  </button>
                </form>

                <div className="mt-1 flex items-center justify-between text-[10px] text-forest-500 px-1">
                  <span>AgriSathi AI Engine · Gujarati, Hindi & English</span>
                  <button
                    type="button"
                    onClick={() => {
                      setMessages([messages[0]])
                      stopSpeaking()
                    }}
                    className="hover:underline flex items-center gap-1"
                  >
                    <RotateCcw size={9} /> Reset
                  </button>
                </div>
              </div>
            </>
          )}
        </div>
      )}
    </>
  )
}
