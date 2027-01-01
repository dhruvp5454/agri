"""Offline knowledge base for the farming assistant.

Used whenever `settings.OPENAI_API_KEY` is not configured, so the assistant always
answers something honest instead of failing. Every reply is prefixed with
`FALLBACK_PREFIX` and the API reports `mode: "fallback"`; the client can therefore
never confuse these curated answers with AI-generated text.

Matching is plain keyword scoring (no NLP dependency): each entry lists synonyms in
English plus common Hindi/Gujarati/Marathi transliterations, the highest-scoring
entry wins, and a low-confidence match returns the general guidance answer instead of
an unrelated topic.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

FALLBACK_PREFIX = "[Offline knowledge base - not AI-generated]"
MIN_SCORE = 2  # below this we return general guidance rather than a wrong topic

STOPWORDS = {
    "a", "an", "and", "the", "for", "to", "of", "in", "on", "is", "are", "what", "how",
    "why", "my", "i", "we", "you", "it", "this", "that", "with", "can", "could", "please",
    "tell", "me", "do", "does", "should", "want", "have", "has", "not", "about",
}


@dataclass(frozen=True)
class KnowledgeEntry:
    id: str
    category: str
    question: str
    keywords: tuple[str, ...]
    answer: str
    # extra phrases worth boosting when they appear verbatim
    phrases: tuple[str, ...] = field(default=())


KNOWLEDGE: list[KnowledgeEntry] = [
    KnowledgeEntry(
        "soil-health", "soil", "How do I improve degraded soil?",
        ("soil", "health", "improve", "degraded", "fertile", "structure", "organic matter", "khad"),
        (
            "Rebuild soil biology and organic matter rather than only adding fertiliser:\n"
            "1. Add 4-6 tonnes/ha of well-rotted farmyard manure or compost every season and mix "
            "into the top 10-15 cm.\n"
            "2. Keep the soil covered: mulch crop residue 5-8 cm thick, or grow a green-manure "
            "crop (dhainchain/sunhamp, sanai/sesbania, guar) and plough it in before flowering.\n"
            "3. Rotate cereals with legumes so roots differ each season and nitrogen is fixed naturally.\n"
            "4. Stop standing/pumping water on hard soil; rip the plough pan once every 2-3 years.\n"
            "5. Get a soil test every 2 years (KVK/soil health card) and correct pH before chasing yield.\n"
            "Expect visible improvement in water-holding and earthworm activity within 2-3 seasons."
        ),
        ("soil health", "improve soil"),
    ),
    KnowledgeEntry(
        "npk", "fertiliser", "What do N, P and K mean and how much should I apply?",
        ("npk", "nitrogen", "phosphorus", "potassium", "fertilizer", "fertiliser", "dose",
         "urea", "dap", "mop", "potash", "khad", "nutrient"),
        (
            "N (nitrogen) drives leaf and shoot growth, P (phosphorus) drives roots, flowering and "
            "grain filling, K (potassium) drives grain/fruit filling, strength and disease tolerance.\n"
            "Typical basal doses per acre for field crops (always confirm with your soil test card):\n"
            "- Cereals (wheat/rice): 40-50 kg N, 20-25 kg P2O5, 20-25 kg K2O\n"
            "- Cotton: 45-60 kg N, 20-25 kg P2O5, 20-25 kg K2O\n"
            "- Vegetables (tomato/chilli): 60-80 kg N, 40-50 kg P2O5, 40-50 kg K2O with heavy FYM\n"
            "Split nitrogen into 2-3 doses (basal, tillering, pre-flowering); apply P and K fully as basal. "
            "Never broadcast urea on standing water - place it 5-8 cm deep and irrigate lightly.\n"
            "These are indicative ranges for Indian smallholder plots, not a substitute for a lab report."
        ),
        ("npk", "fertilizer dose", "urea dose"),
    ),
    KnowledgeEntry(
        "composting", "soil", "How do I make good compost / vermicompost?",
        ("compost", "composting", "vermicompost", "manure", "decompose", "farmyard", "gobar",
         "heap", "rot", "organic"),
        (
            "Compost (heap method, 60-90 days):\n"
            "1. Mix carbon : nitrogen roughly 30:1 - about 3 buckets dry residue/stubble to "
            "1 bucket fresh green + dung.\n"
            "2. Build a 1.5 m wide, 1.2 m high pile on level ground; each layer gets a light watering "
            "and a thin soil dusting.\n"
            "3. Keep it moist like a squeezed sponge, turn the pile every 12-15 days, and shade it.\n"
            "4. Ready when dark, crumbly, earthy-smelling, and original materials are unrecognisable.\n"
            "Vermicompost: use an upper layer of 15-20 cm damp bedding, add Eisenia fetida (tata band) "
            "at ~1 kg per 3 m2, feed 2-3 kg wilted green/dung per week, never raw acidic greens, and "
            "harvest from one side every 45-60 days. Use at 1-2 tonnes/ha or a handful per pit."
        ),
        ("vermicompost", "compost heap"),
    ),
    KnowledgeEntry(
        "drip", "irrigation", "Is drip irrigation worth it and how do I set it up?",
        ("drip", "irrigation", "dripline", "emitter", "micro", "sprinkler", "fertigation",
         "water saving", "subsidy"),
        (
            "Drip saves 40-60% of irrigation water and usually lifts fruit/vegetable yield 20-40% "
            "because water and fertiliser go to the root zone together (fertigation).\n"
            "Sizing checklist:\n"
            "1. Test your source: safe continuous flow = 70% of the pump's measured discharge.\n"
            "2. Choose emitters by soil: 2 L/h for sandy soil, 1 L/h for heavy clay/loam; spacing "
            "30-45 cm for row crops and 60 cm for vegetables.\n"
            "3. Keep lateral runs under 60-70 m on flat land; a filter (120-mesh screen or sand media) "
            "is mandatory, plus a pressure regulator and air/vacuum relief valve.\n"
            "4. Flush laterals monthly; acidify (1-2 ml/l phosphoric acid) if emitters clog white.\n"
            "5. Subsidy: check your state horticulture/agriculture mission rate (commonly 55-75% for "
            "smallholders) with the district office - rates change, so verify before you spend."
        ),
        ("drip irrigation", "fertigation"),
    ),
    KnowledgeEntry(
        "irrigation-schedule", "irrigation", "How often should I irrigate my crop?",
        ("irrigate", "irrigation", "watering", "how often", "schedule", "moisture", "critical",
         "water stress", "sinchai"),
        (
            "Irrigate on the crop's critical stages and the soil's feel, not a fixed calendar:\n"
            "- Critical stages: rice - transplanting, tillering, panicle initiation, flowering, grain "
            "filling (never let it dry at flowering); wheat - CRI, tillering, jointing, flowering, grain "
            "filling; cotton - squaring to boll development; maize - knee-high, tasseling, grain fill.\n"
            "- Check soil: take a handful from 15 cm depth; if it forms a ribbon that breaks when dropped, "
            "moisture is fine; if it crumbles and will not bind, irrigate.\n"
            "- General needs: light sandy soil every 4-6 days in summer, loam 7-10 days, heavy clay 10-14 "
            "days; adjust with rain.\n"
            "- Evening/early morning is best. Avoid irrigating at midday sun and never flood vegetables "
            "close to harvest (also cut irrigation 7-10 days before potato/tomato harvest to avoid rot)."
        ),
        ("how often irrigate", "irrigation schedule"),
    ),
    KnowledgeEntry(
        "water-management", "irrigation", "How do I conserve water / manage drought?",
        ("water", "conservation", "drought", "scarcity", "rainwater", "harvesting", "mulch",
         "saving", "paani", "pani"),
        (
            "Conserve every millimetre:\n"
            "1. Mulch 5-8 cm with crop residue/plastic; cuts evaporation 25-35% and weeds.\n"
            "2. Broad-bed-and-furrow or contour bunds hold rain on the field; level the field so water "
            "does not pond in one corner.\n"
            "3. Farm pond / contour trench / rooftop collection for life-saving irrigation at flowering.\n"
            "4. Choose short-duration, drought-tolerant varieties and sow immediately after the break "
            "of monsoon; intercrop millets with legumes in risky rainfall areas.\n"
            "5. Shade-net or kaolin clay (5-10% spray) protects fruit/vegetables from heat stress.\n"
            "6. Keep weeds out - 1 kg of weed can transpire 2-4 kg of your scarce water."
        ),
        ("water conservation", "drought"),
    ),
    KnowledgeEntry(
        "ipm", "pest", "What is integrated pest management (IPM)?",
        ("ipm", "pest", "management", "integrated", "insect", "worm", "bollworm", "sucker",
         "jassid", "borer", "thrips", "mite", "damage"),
        (
            "IPM = monitor first, act on thresholds, and use chemicals last.\n"
            "1. Scout twice a week: check 10 random plants x 4 rows; count pests, damage and beneficials.\n"
            "2. Cultural: clean cultivation, remove weed hosts, deep summer ploughing to expose pupae, "
            "crop residue destruction within 15 days of harvest.\n"
            "3. Mechanical: yellow sticky traps 8-10/acre for sucking pests, pheromone traps 5/acre for "
            "stem borer/bollworm, light trap for noctuid moths, hand-pick large larvae.\n"
            "4. Biological: release Trichogramma cards (3-4 releases at 1.5 lakh/ha from egg stage), "
            "conserve spiders, ladybird beetles, wasps; use Bt / NPV sprays before chemicals.\n"
            "5. Chemical only above threshold (e.g. 2 bollworm/large plant in cotton, 5 hoppers/hill in "
            "rice) - rotate molecule groups, respect the pre-harvest interval, spray in the evening, and "
            "always wear protection."
        ),
        ("ipm", "pest management"),
    ),
    KnowledgeEntry(
        "neem", "pest", "How do I use neem oil / botanical sprays?",
        ("neem", "azadirachtin", "botanical", "organic spray", "nimbul", "oil", "soap",
         "natural", "spray"),
        (
            "Neem oil (cold-pressed, azadirachtin >1500 ppm) works as an anti-feedant and growth "
            "disruptor on aphids, jassids, whitefly, thrips, mites and young caterpillars.\n"
            "Mix: 3-5 ml neem oil + 1 ml liquid soap/emulsifier per litre of water; spray 15-20 ml per "
            "plant or 400-500 l/ha covering the leaf underside, in the evening, repeat every 7-10 days "
            "and after rain.\n"
            "Do not spray on hot sunny middays or on flowering crops attracting bees; do not tank-mix "
            "with strongly alkaline products. Botanical sprays kill slowly (2-5 days) - judge results "
            "after 3 days, not 3 hours.\n"
            "For leaf-eating caterpillar outbreaks above threshold, botanicals alone are not enough; "
            "use Bt or a recommended insecticide."
        ),
        ("neem oil", "botanical spray"),
    ),
    KnowledgeEntry(
        "crop-rotation", "agronomy", "Which crop rotation should I follow?",
        ("rotation", "crop rotation", "rotate", "sequence", "legume", "next crop", "fallow",
         "bari"),
        (
            "Rotate by family, not just by name: cereal -> legume -> broadleaf/oilseed -> root crop, "
            "and never repeat the same family two seasons in a row.\n"
            "Workable Indian examples:\n"
            "- Rice (kharif) -> wheat or mustard (rabi) -> green gram / cowpea (summer) with a summer fallow "
            "every 3rd year.\n"
            "- Cotton (kharif) -> wheat/chana (rabi) -> maize + sesbania green manure.\n"
            "- Groundnut (kharif) -> rapeseed-mustard (rabi) -> maize (summer).\n"
            "Benefits: legumes leave 20-40 kg N/ha, break nematode and soil-borne disease cycles, and "
            "spread market risk. Avoid rice -> rice and cotton -> cotton/cotton -> brinjal (shared "
            "pink bollworm and wilt pressure), and groundnut -> groundnut (Sclerotium rot)."
        ),
        ("crop rotation", "rotation"),
    ),
    KnowledgeEntry(
        "green-manure", "soil", "What is green manuring and when do I plough it in?",
        ("green manure", "green-manure", "sunhamp", "dhainchain", "sesbania", "dhainwancha",
         "plough", "biomass", "legume"),
        (
            "Grow a fast legume and bury it while still succulent: it adds 40-60 kg N/ha, organic matter "
            "and improves water holding.\n"
            "Sow 20-25 kg/ha sunhamp (Crotalaria) or 25-30 kg/ha sanai/dhainchain (Sesbania aculeata) "
            "30-35 days before main-crop sowing, or broadcast on rice 20-25 days before harvest.\n"
            "Plough in at 45-60 days / before flowering - maximum biomass, lowest C:N ratio. Chope it "
            "into 8-10 cm of soil, keep field moist (not flooded), and wait 10-15 days before sowing the "
            "next crop.\n"
            "Never let it set pods - fibre then takes a season to rot. A second ploughing 2 weeks later "
            "helps incorporation."
        ),
        ("green manure", "sesbania"),
    ),
    KnowledgeEntry(
        "soil-ph", "soil", "My soil is acidic / alkaline - how do I correct pH?",
        ("ph", "acidic", "alkaline", "lime", "gypsum", "sour soil", "usar", "kathoda", "correct",
         "sweeten"),
        (
            "Acidic soil (pH below 5.5): agricultural lime (CaCO3) or dolomite at 1.5-2.5 t/ha for pH 5.0, "
            "4-5 t/ha below 4.5; spread before the last ploughing, mix into 15 cm, and repeat every 3-4 "
            "years. Organic matter also buffers acidity.\n"
            "Alkaline/saline (pH above 8.0, white crust): gypsum 2-2.5 t/ha worked in, plus good drainage "
            "and leaching with the best available water; add 5 t/ha FYM + green manure; grow salt-tolerant "
            "starter crops (dhainchain, barley, dhaincha, sugarcane, berseem).\n"
            "pH only moves slowly - retest after 2 seasons. Note most crops prefer 6.0-7.5; if your pH is "
            "outside it, correcting pH often pays back more than extra fertiliser."
        ),
        ("soil ph", "gypsum", "lime"),
    ),
    KnowledgeEntry(
        "micronutrients", "fertiliser", "Leaves are yellowing - what deficiency is this?",
        ("yellow", "yellowing", "chlorosis", "deficiency", "micronutrient", "zinc", "iron",
         "pale", "leaf", "tip burn", "nutrient", "curl"),
        (
            "Read the pattern (indicative only - a leaf/soil test confirms):\n"
            "- Older leaves yellow between veins, plant stunted, rosette leaves in rice = zinc "
            "deficiency: 10 kg ZnSO4 (monohydrate)/ha basal, or 0.5% ZnSO4 + 0.25% lime spray.\n"
            "- Youngest leaves yellow, veins stay green, high pH soil = iron deficiency: chelated Fe-EDDHA "
            "2-5 g/l soil drench or 0.5% ferrous sulphate foliar.\n"
            "- Uniform pale yellow, oldest first, poor tillering = nitrogen: top-dress urea in splits.\n"
            "- Leaf margin scorch/purple underside in potatoes = potash: 20-25 kg K2O/ha.\n"
            "- interveinal yellowing of older leaves with stunted stems = magnesium: 10 kg MgSO4/ha.\n"
            "- tiny white spots and deformed young leaves = boron: 0.5-1 kg borax/ha (never over-apply).\n"
            "Waterlogging, root damage and drought also cause yellowing. Before buying micronutrients, "
            "check drainage and get the soil tested."
        ),
        ("yellowing leaves", "deficiency", "chlorosis"),
    ),
    KnowledgeEntry(
        "seed-treatment", "sowing", "Should I treat seed before sowing?",
        ("seed", "treatment", "trichoderma", "fungicide", "sowing", "germination", "beej shodhan",
         "biocontrol", "storage"),
        (
            "Yes - seed treatment is the cheapest disease insurance you can buy.\n"
            "1. Sort: brine/water select (remove floating light seeds), dry in shade to 9-11% moisture.\n"
            "2. Biological: Trichoderma viride / Pseudomonas fluorescens at 5 g/kg seed - improves "
            "root health, works with mycorrhiza.\n"
            "3. Chemical (soil-borne/fungus-borne risk crops): carbendazim + thiram 2+2 g/kg, or "
            "recommended systemic for the crop; for Bt cotton the mandated package includes imidacloprid "
            "for early aphids.\n"
            "4. Always apply biologicals first, dry in shade 30-45 minutes, treat only what you sow the "
            "same season, and never use treated seed for food/fodder or without gloves."
        ),
        ("seed treatment", "trichoderma"),
    ),
    KnowledgeEntry(
        "weeds", "agronomy", "How do I control weeds cheaply?",
        ("weed", "weeding", "gahaai", "grass", "herbicide", "pre emergence", "post emergence",
         "hand weeding", "control"),
        (
            "Weed-free for the first 30-45 days protects 70-90% of your yield.\n"
            "1. Prevent: clean seed, harvest before weed seeding, burn/clear field bunds, stale seedbed "
            "(prepare, wait 7-10 days, light harrow before sowing).\n"
            "2. Cultural: correct row spacing, narrow rows 20-22 cm in cereals, intercrop, mulch, "
            "competitive varieties.\n"
            "3. Mechanical: hand hoe/wheel weeder at 15 and 30 days; conoweeder in dry soils.\n"
            "4. Chemical where affordable and crop-safe: pre-emergence (pendimethalin 1.0 l/ha in wheat, "
            "butachlor in rice/transplanted) and post-emergence (isoproturon wheat, 2,4-D broadleaf in "
            "rice, quizalofop grasses). Always read the label crop + dose + timing and do not spray in "
            "wind above 10 km/h."
        ),
        ("weed control", "herbicide"),
    ),
    KnowledgeEntry(
        "storage", "post-harvest", "How do I store grain safely after harvest?",
        ("storage", "godown", "granary", "weevil", "drying", "moisture", "fungus", "mould",
         "preservation", "anaaj"),
        (
            "Dry first, then seal - most storage loss is moisture, not insects.\n"
            "1. Sun-dry to safe moisture: cereals 12%, pulses 10-11%, oilseeds 8%; cool before bagging "
            "(hot grain condenses and moulds).\n"
            "2. Store in clean, dry, raised wooden/steel bins with lids; never on bare floor or against "
            "walls; keep 10 cm gap from wall, cover with polythene.\n"
            "3. Botanical protectant: dried neem leaves 5% of grain weight, or neem seed kernels "
            "powder 2 kg/tonne.\n"
            "4. For commercial stacks use only registered protectants (malathion dust as directed by the "
            "storage officer); never mix food grains with pesticide bags.\n"
            "5. Check every 2-3 weeks for heating, smell and weevil; solar-disinfest small lots in a "
            "black poly bag for 45-60 minutes."
        ),
        ("grain storage", "moisture"),
    ),
    KnowledgeEntry(
        "organic", "agronomy", "How do I start organic / natural farming?",
        ("organic", "natural farming", "zero budget", "jeevamrit", "bijamrit", "nejasht",
         "certification", "chemical free", "desi"),
        (
            "Transition over 2-3 seasons, do not go zero-input overnight:\n"
            "1. Year 1: build compost/vermicompost 5 t/ha, start green manuring, remove standing water "
            "and pesticide calendar sprays, keep scouting.\n"
            "2. Inputs you can make: jeevamrit (dung + urine + jaggery + pulse flour + soil, 200 l/ha "
            "weekly with irrigation), bijamrit for seed treatment, nejasht for pests.\n"
            "3. Yield usually dips 10-25% in years 1-2, then stabilises with much lower cost; marketing "
            "premium is what makes it pay.\n"
            "4. Certification (NPOP/PGS-India) needs a 3-year conversion record; PGS is group-based for "
            "smallholders - talk to your district agriculture office before claiming 'organic' in the market."
        ),
        ("organic farming", "jeevamrit", "natural farming"),
    ),
    KnowledgeEntry(
        "weather", "planning", "When should I sow for the best monsoon / frost risk?",
        ("sow", "sowing time", "monsoon", "rain", "kharif", "rabi", "frost", "weather", "calendar",
         "insurance"),
        (
            "Sowing calendar rules of thumb:\n"
            "- Kharif: sow after 100-150 mm of cumulative rain and when the top 15 cm is moist and "
            "warmed; late sowing past 25-30 June in central India raises pest and drought risk.\n"
            "- Rabi: wheat 20 Nov - 10 Dec (timed sowing keeps 1.5-2.0 t/ha); must 20 Oct - 10 Nov; "
            "chana 10-30 Oct.\n"
            "- Frost protection in Dec-Jan: light evening irrigation (highest specific heat), smoke screens "
            "or residue mulch, and avoid top-dressing nitrogen after mid-Dec.\n"
            "- Enrol in PM-KISAN crop insurance with your seed/fertiliser receipt and block-level "
            "cut-assessment date, and check your district's sowing advisory from the agromet office - "
            "these are public services whose names/rules change; verify locally."
        ),
        ("sowing time", "monsoon", "frost"),
    ),
    KnowledgeEntry(
        "records", "planning", "How do I keep farm records and work out cost/profit?",
        ("record", "records", "cost", "profit", "budget", "accounts", "margin", "kharch",
         "book", "expense", "income"),
        (
            "Write down one page per plot per season; you cannot improve what you do not measure.\n"
            "Track: (a) receipts - seed, fertiliser, crop protection, fuel/electricity, hired labour "
            "(days and rate), irrigation hours, rent/interest; (b) outputs - saleable yield, grade, price, "
            "and the value of straw/fodder (usually 20-30% of gross);\n"
            "(c) your own family labour days at local wage rate - it is a real cost.\n"
            "Gross margin = total value - variable costs; cost A2 includes rent and interest; C2 adds "
            "family labour + rent. Compute margin per acre and per litre of water - it makes the next "
            "season's choices obvious (e.g. drip + intercrop vs plain cereal).\n"
            "Keep every bill/photo: needed for insurance claims, subsidy and certification."
        ),
        ("farm records", "cost of cultivation"),
    ),
    KnowledgeEntry(
        "intercrop", "agronomy", "Which intercrops or mixed crops give more income?",
        ("intercrop", "intercropping", "mixed", "strip", "intercrop", "orchard", "shade",
         "coconut", "maize"),
        (
            "Choose pairings with different heights, root depths and harvest dates:\n"
            "- Coconut / fruit orchard + turmeric, ginger, black pepper, cowpea, forage (a second "
            "crop from the same land in years 1-5 of the orchard).\n"
            "- Maize + pigeonpea (2:1 rows) or maize + bean/cluster bean: stalks replace sticks, "
            "legume supplies N.\n"
            "- Sugarcane + onion/potato/mustard in the inter-spaces before earthing up.\n"
            "- Cotton + moong or onion strips (1:2), which also pulls beneficial insects.\n"
            "Keep 25-30% more spacing on the main crop, plant the intercrop 15-20 days after the "
            "main crop, and never intercrop when you cannot weeding both at the same time. "
            "Economics first: intercropping only pays if you have a market for the second crop."
        ),
        ("intercropping", "mixed cropping"),
    ),
    KnowledgeEntry(
        "fodder", "livestock", "How do I grow fodder for my animals?",
        ("fodder", "green fodder", "berseem", "napier", "maize fodder", "cattle", "goat",
         "silage", "pashu", "hay"),
        (
            "Plan fodder as a crop, not as leftovers:\n"
            "- Green fodder per 500 kg animal: about 10-12 kg/day plus 1.5-2 kg dry fodder and minerals.\n"
            "- Kharif: Napier/CO-3 or multi-cut maize (sow 22-30 cm rows, cut at 90-120 cm, 4-5 cuts); "
            "subabul (sesbania) + berseem in rabi.\n"
            "- Rabi: berseem 25-30 kg/ha (3-4 cuts), oat + vetch mix, wheat/rye.\n"
            "- Preserve surplus as silage in a drum/trench pit (chopped 2-3 cm, 65-70% moisture, "
            "jaggery or 1% molasses water, sealed airtight 45+ days) or as hay dried in shade.\n"
            "Legume fodder improves milk yield and leaves nitrogen behind; avoid fresh green "
            "fodder on wet/pesticide-sprayed fields and don't feed sorghum stubble after frost (HCN risk)."
        ),
        ("fodder", "silage"),
    ),
]

GENERIC_ANSWER = (
    "I could not match your question to a specific topic in AgriSathi's offline knowledge base.\n"
    "This offline library currently covers: soil health and organic matter, NPK and fertiliser dosing, "
    "composting/vermicompost, green manuring, pH correction, micronutrient yellowing patterns, "
    "drip irrigation and watering schedules, water conservation, IPM and neem/botanical sprays, "
    "weed control, seed treatment, crop rotation and intercropping, sowing calendar/frost, grain "
    "storage, organic transition, farm records/costs, and fodder.\n"
    "For anything site-specific - especially a disease or pest you can photograph - please use "
    "Photo disease detection (which needs a trained model) or consult your local agriculture "
    "officer / KVK plant clinic. An AgriSathi AI key is not configured, so I cannot answer "
    "free-form questions creatively right now."
)


def normalize(text: str) -> str:
    lowered = (text or "").lower()
    return re.sub(r"[^a-z0-9ऀ-ॿ\u0a80-\u0aff\u0900-\u097f ]+", " ", lowered)


def _tokens(text: str) -> set[str]:
    return {token for token in normalize(text).split() if token and token not in STOPWORDS}


def score_entry(text: str, entry: KnowledgeEntry) -> int:
    """Keyword hits + 3 points per full phrase match."""
    normalized = normalize(text)
    tokens = _tokens(text)
    score = 0
    for keyword in entry.keywords:
        key = normalize(keyword)
        if not key:
            continue
        if " " in key:
            if key in normalized:
                score += 3
        elif key in tokens:
            score += 2
    for phrase in entry.phrases:
        if normalize(phrase) in normalized:
            score += 3
    return score


def find_best(text: str) -> KnowledgeEntry | None:
    """Highest-scoring entry, or None when nothing clears MIN_SCORE."""
    scores = sorted(((score_entry(text, entry), entry) for entry in KNOWLEDGE),
                    key=lambda row: (-row[0], row[1].id))
    if not scores or scores[0][0] < MIN_SCORE:
        return None
    return scores[0][1]


def format_answer(answer: str, entry: KnowledgeEntry | None) -> str:
    header = f"{FALLBACK_PREFIX}"
    if entry is not None:
        header = f"{FALLBACK_PREFIX} {entry.question}"
    return f"{header}\n\n{answer}"


def answer_for(question: str) -> tuple[str, str | None]:
    """Return `(prefixed_answer, entry_id)`; entry_id is None for general guidance."""
    entry = find_best(question)
    if entry is None:
        return format_answer(GENERIC_ANSWER, None), None
    return format_answer(entry.answer, entry), entry.id


def entry_ids() -> list[str]:
    return [entry.id for entry in KNOWLEDGE]
