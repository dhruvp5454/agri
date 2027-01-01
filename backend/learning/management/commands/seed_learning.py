"""Seed the Learning Centre with practical extension articles.

The guidance below is deliberately general and non-prescriptive: rates, varieties and
calendar dates must come from the farmer's own soil test, seed replacement norms and the
local Krishi Vigyan Kendra / State agriculture department advisory.
"""
from django.core.management.base import BaseCommand
from django.db import transaction

from learning.models import Article, build_unique_slug

ARTICLES = [
    {
        "title": "Reading Your Soil Health Card",
        "category": Article.Category.SOIL,
        "difficulty": Article.Difficulty.BEGINNER,
        "crop": "",
        "language": Article.Language.EN,
        "source_reference": "https://soilhealth.dacnet.gov.in/",
        "body_markdown": """# Reading Your Soil Health Card

A soil test tells you what is already in the soil, so you buy less fertiliser and apply it
where it works.

## How the sample should be taken
- Sample the root zone, roughly the top 15 cm, after the crop is removed and before the next
  sowing.
- Walk the field and take several sub-samples (commonly 8-10 per field of about one hectare),
  avoid bunds, low spots, ash heaps and recently fertilised patches.
- Mix the sub-samples in a clean plastic bucket, remove stones and roots, and submit the
  composite sample in the labelled bag.
- Treat fields with visibly different soil colour or texture as separate sampling units.

## What the card reports
- **pH** - most field crops grow best in slightly acid to slightly alkaline soil; strong acid
  or alkaline soil limits nutrient availability and may need lime or gypsum as advised.
- **EC** - a salt measure; high EC warns against more salty fertiliser or poor drainage.
- **Organic carbon (OC)** - the humus store; low OC means manure or residue return matters more
  than any bag of fertiliser.
- **Nitrogen, phosphorus, potassium** - reported as low / medium / high with the crop-wise
  kilogram-per-hectare recommendation.
- **Sulphur, zinc, iron, copper, manganese, boron** where the laboratory tests them.

## Using the advice
1. Split the recommended dose: part as basal, rest top-dressed in splits for the crop.
2. Do not "improve" on the card by adding extra urea on the tallest-looking strip; that strip
   is usually a sampling artefact.
3. Retest on the interval the card prints - commonly every two to three years, sooner if you
   change the cropping system or add irrigation.

> General guidance. Follow the fertiliser recommendation printed on your own card and confirm
> any corrective treatment with your Krishi Vigyan Kendra.
""",
    },
    {
        "title": "मिट्टी की स्वास्थ्य कार्ड को कैसे पढ़ें",
        "category": Article.Category.SOIL,
        "difficulty": Article.Difficulty.BEGINNER,
        "crop": "",
        "language": Article.Language.HI,
        "source_reference": "https://soilhealth.dacnet.gov.in/",
        "body_markdown": """# मिट्टी की स्वास्थ्य कार्ड को कैसे पढ़ें

मिट्टी परीक्षण आपको बताता है कि मिट्टी में पोषक तत्व पहले से कितने उपलब्ध हैं, जिससे
खरच कम होती है और खाद सही जगह लगती है.

## नमूना कैसे लें
- पिछली फसल हटाने के बाद, अगली बुवाई से पहले लगभग 15 सेमी गहराई से नमूना लें.
- एक हेक्टेयर के खेत के लिए आमतौर पर 8-10 उप-नमूने लेकर साफ प्लास्टिक बाल्टी में मिलाएं.
- मेड़, गड्ढा, राख का ढेर और हाल ही में खाद डाली गई जगह से बचें.
- अलग रंग या बनावट वाली धारियों को अलग इकाई मानकर नमूना लें.

## कार्ड क्या बताता है
- **pH (अम्लता/क्षारता)** - अधिकांश फसलें हल्के अम्लीय से हल्के क्षारीय मिट्टी में अच्छी होती हैं.
- **EC (लवणीयता)** - अधिक EC से चेतावनी मिलती है; जल निकासी और खाद का चुनाव सावधानी से करें.
- **जैव कार्बन (OC)** - कम OC का अर्थ है कि गोबर की खाद और फसल अवशेष वापस लौटाना ज़रूरी है.
- **N, P, K** - कम/मध्यम/उच्च श्रेणी के साथ प्रति हेक्टेयर सिफारिश दी जाती है.

## सलाह का उपयोग
1. अनुशंसित मात्रा को आधा बेसल और बाकी टॉप ड्रेसिंग में बांटें.
2. कार्ड की सिफारिश से अधिक यूरिया स्वयं से न डालें.
3. कार्ड पर छपी अवधि पर दोबारा परीक्षण करें, आमतौर पर दो से तीन साल में.

> यह सामान्य मार्गदर्शन है. अपने कार्ड पर छपी सिफारिश और कृषि विज्ञान केंद्र की सलाह ही मान्य है.
""",
    },
    {
        "title": "Seed Rate, Spacing and a Good Plant Stand",
        "category": Article.Category.CROP_MANAGEMENT,
        "difficulty": Article.Difficulty.BEGINNER,
        "crop": "wheat",
        "language": Article.Language.EN,
        "source_reference": "https://agritech.tnau.ac.in/",
        "body_markdown": """# Seed Rate, Spacing and a Good Plant Stand

Establishment decides yield more than any later spray. Too much seed lodging and poor tillering;
too little leaves gaps for weeds.

## Before sowing
- Buy seed of a recommended variety for your zone, at the recommended seed-cum-treatment agent;
  check the tag for lot number, germination percentage and packing date.
- A simple germination test: soak 100 seeds, count how many put out a normal radicle in the
  conditions of your season, and use that to adjust the rate.
- Treat seed with the recommended fungicide / bio-agent for the crop to check seed-borne and
  soil-borne disease.

## Field preparation
- Level the seedbed; waterlogging at establishment reduces stand as much as a poor seed lot.
- Sow at the depth the crop needs - small-seeded crops shallow, larger seed deeper - and keep
  the moisture profile consistent.
- Maintain the row spacing recommended for the variety and your irrigation method; drilled rows
  allow weeding, broadcasting does not.

## Judging the stand
- Count plants in a known length of row a week or two after sowing and compare with the target
  plant population; re-sow gaps rather than compensating with extra fertiliser later.
- Thinning of dense patches should be done early so the remaining plants are not etiolated.

> General guidance. Variety-specific seed rate and spacing must come from your seed tag, State
> variety trial results or your Krishi Vigyan Kendra advisory.
""",
    },
    {
        "title": "Water Your Crop at Its Critical Stages",
        "category": Article.Category.IRRIGATION,
        "difficulty": Article.Difficulty.INTERMEDIATE,
        "crop": "",
        "language": Article.Language.EN,
        "source_reference": "https://www.icar.org.in/",
        "body_markdown": """# Water Your Crop at Its Critical Stages

Crops do not drink evenly. A few stages decide yield, and a short water stress there cannot be
bought back later.

## Stages that rarely forgive stress
- Tillering / branch development in cereals and pulses.
- Flowering and grain or fruit setting.
- Grain filling, pod swelling or bulb/tuber bulking.
- Establishment from sowing to early root development.

## Practical scheduling
1. Prefer fewer, well-timed irrigations over frequent light ones; light sprinkling keeps roots
   shallow and increases evaporation loss.
2. Check the soil, not the calendar: squeeze a handful from the root zone - if it crumbles to
   powder at the depth the roots are feeding, the field needs water.
3. Avoid stress at flowering; the same volume of water protects yield better at booting or
   anthesis than a week earlier.
4. On slope or sandy soil, split the dose rather than applying a heavy single irrigation.
5. Keep the last irrigation timed to the harvest plan so that grain moisture and machinery
   access stay workable.

## Measuring what you applied
- Note each irrigation date, method and approximate duration or volume in the farm register; a
  borewell pump's hour count is a usable proxy.
- Compare seasons with yield per unit of water applied rather than per hectare alone.

> General guidance. Crop- and region-specific irrigation norms, including scheduled critical
> stages, must come from your university or ICAR institute advisory.
""",
    },
    {
        "title": "Scout First, Spray Later: Basic Integrated Pest Management",
        "category": Article.Category.PEST_MANAGEMENT,
        "difficulty": Article.Difficulty.INTERMEDIATE,
        "crop": "",
        "language": Article.Language.EN,
        "source_reference": "https://www.plantprotection.org.in/",
        "body_markdown": """# Scout First, Spray Later: Basic Integrated Pest Management

Calendar spraying of insecticides is the fastest known route to resurgence of the same pest,
and it costs money that does not return.

## Walk the field properly
- Enter from four corners and zig-zag through the centre; pests and diseases start at the edge.
- Look at the underside of leaves, the whorl, the growing tip and the soil near the base.
- Count damaged hills or plants per fixed length and note the natural enemies you see.
- Compare with the action threshold published for the crop by your plant protection unit, and
  spray only when the pest - not the bird or the weather - is the cause.

## Non-chemical tools that keep working
- Use tolerant varieties and correct sowing time; early or late sowing often escapes the peak
  insect generation.
- Install pheromone and light traps for monitoring and mass trapping as advised for the pest.
- Keep the field weed-free; many pests breed on weed hosts before the crop appears.
- Hand-pick egg masses and chewed tips in small holdings; install bird perches where the
  literature recommends them.
- Rotate or alternate chemical groups so that a single mode of action is not used repeatedly.

## If you must spray
- Identify the pest first and choose the registered product and dose for that crop and pest.
- Calibrate the knapsack: correct nozzle, water volume and a tank cleaned of the previous
  product.
- Spray in the evening or at low wind, cover the leaf underside, and respect the pre-harvest
  interval.
- Wear protection, never mix by hand, and return empty packs to the collection point.

> General guidance. Thresholds, registered products and doses come from the State plant
> protection advisories and the product label; never improvise rates.
""",
    },
    {
        "title": "Compost, Green Manure and Earthworms: Feeding the Soil",
        "category": Article.Category.SUSTAINABLE_FARMING,
        "difficulty": Article.Difficulty.BEGINNER,
        "crop": "",
        "language": Article.Language.EN,
        "source_reference": "https://www.pau.edu/",
        "body_markdown": """# Compost, Green Manure and Earthworms: Feeding the Soil

Organic matter is the cheapest input that fixes several problems at once: water holding,
nutrient release, structure and the food for soil life.
## Farmyard compost
- Layer bulky residue with animal manure and soil, keep it moist like a squeezed sponge, and
  turn the heap a few times so it heats and breaks down evenly.
- Cover the heap to prevent nutrient loss by rain and sun.
- Compost is ready when it is dark, crumbly and smells earthy, not when the calendar says so.

## Green manuring
- Grow a fast legume (dhaincha / sanai, sunhemp or cluster beans where they suit the season)
  and plough it in while still soft, at or before flowering.
- Plough when the biomass is succulent; wait a couple of weeks before the main crop so the
  decomposition flush does not burn the seedlings, and keep some soil moisture.

## Vermicompost
- Needs shade, moisture and feed; keep the bed cool and never let it dry or flood.
- Use as a starter or soil amendment along with, not instead of, the balanced manure plan.

## Residue return
- Return what you can safely, chop before ploughing, and add a small nitrogen source to speed
  decomposition when the carbon load is high.

> General guidance. Which green manure and which rate suits your season and crop sequence
> should be confirmed with your Krishi Vigyan Kendra.
""",
    },
    {
        "title": "Managing Crop Residue Without Burning",
        "category": Article.Category.SUSTAINABLE_FARMING,
        "difficulty": Article.Difficulty.ADVANCED,
        "crop": "rice",
        "language": Article.Language.EN,
        "source_reference": "https://www.icar.org.in/",
        "body_markdown": """# Managing Crop Residue Without Burning

Burning buys speed but sells the soil: the organic carbon and the surface biology that took a
season to build are gone, and the following crop usually needs more fertiliser to do the same job.

## Options that work on a real timetable
- **Chop and incorporate** with a residue chopper/cultivator, then add a small nitrogen dose to
  avoid temporary nitrogen lock-up; allow decomposition time before sowing.
- **Mulch instead of incorporate** where moisture conservation matters more; a standing or spread
  residue cover reduces evaporation and weed pressure.
- **Compost off-field** when the next crop must be sown immediately and the residue load is high.
- **Mushroom or vermi bed substrate** where a local market will collect or pay for the straw.
- **Removal to a baling/supply chain** where the district has an organised aggregator.

## Practical notes
- Wet residue chokes machines; dry, brittle residue shatters into dust. Time the operation for
  the moisture window your equipment handles.
- Even incorporation needs a healthy residue-soil contact; loose straw on a hard seedbed
  causes poor germination, which is why many farmers blame the machine.
- If you must burn, keep the windrow small, watch the fire break lines and never burn near
  trees, stored fodder or a neighbour's boundary.

> General guidance. Machine availability, subsidy on custom hiring, and residue rules vary by
> district; check the current State advisories before changing your practice.
""",
    },
    {
        "title": "Drying, Cleaning and Storing Grain at Home",
        "category": Article.Category.POST_HARVEST,
        "difficulty": Article.Difficulty.INTERMEDIATE,
        "crop": "",
        "language": Article.Language.EN,
        "source_reference": "https://www.mofpi.gov.in/",
        "body_markdown": """# Drying, Cleaning and Storing Grain at Home

A farmer who stores well can sell when the price is right; a farmer who stores badly sells
early at any price.

## Dry it properly
- Harvest at the right maturity and dry on a clean, dry surface - a concrete platform, tarpaulin
  or raised rack, never bare earth.
- Thin layers, turned often, dry faster and crack less than a thick heap.
- Grain is dry enough when it is hard to bite, snaps rather than dents, and a moisture meter on
  the batch reads the safe storage level for that crop; do not judge by the outside of the kernel.
- Cool the grain before bagging; hot grain sealed in a bag develops caking and mould.

## Clean before storage
- Remove chaff, broken and discoloured grains and dust; insects attack broken kernels first.
- Store only whole, undamaged produce; sieving is a cheap quality upgrade.

## Store it right
- Use clean, dry, sound bags kept off the floor on wooden pallets and away from the wall.
- Keep the store dark, ventilated and dry; a wet wall or a leaky roof ruins a whole stack.
- Segregate seed stock from market stock, label each stack with the date and lot, and follow a
  first-in-first-out order.
- For small quantities of seed, airtight containers with approved protectant as per the label do
  better than repeated sun drying.

> General guidance. Crop-specific safe moisture limits and storage treatments are published by
> ICAR / State processing and storage institutes; follow the label for any protectant.
""",
    },
    {
        "title": "Cost of Cultivation: Records That Change Decisions",
        "category": Article.Category.ECONOMICS,
        "difficulty": Article.Difficulty.INTERMEDIATE,
        "crop": "",
        "language": Article.Language.EN,
        "source_reference": "https://www.nabard.org/",
        "body_markdown": """# Cost of Cultivation: Records That Change Decisions

Most farm losses are not disasters but invisible leaks: one extra irrigation, one unneeded
spray, one bag of fertiliser applied to a strip that did not need it.

## What to write down for every field
- Crop, variety, area, sowing date, harvest date and the total weight sold, with grade.
- Seed: cost, source, rate and treatment.
- Fertiliser and manure: name, quantity, rate per hectare, cost, and which field got it.
- Plant protection: product, dose, target pest, water volume, cost.
- Labour: own and hired, days or hours by operation (tillage, sowing, weeding, protection,
  harvest, threshing, transport).
- Water: pump hours or per-irrigation cost, and the number of irrigations.
- Machinery / rent, land revenue, interest on working capital, and the sale price and mandi or
  trader deductions.

## Turn the record into a decision
- Cost per quintal per field is a better teacher than the season's average.
- Compare two fields that differ in only one operation - one more irrigation, one extra spray -
  and see whether the yield paid for it.
- Track the input-to-output ratio and the cash-out timing against the KCC instalment, so that
  the borrowing plan matches the actual expense calendar.
- Keep a five-year file; it is the evidence for a credit limit revision, a scheme claim or a
  crop change.

> General guidance. Cost concepts used for price policy and the standard cost frames are defined
> by the Commission for Agricultural Costs and Prices; your own numbers are the useful ones for
> decisions.
""",
    },
    {
        "title": "Selling at a Better Price: Grading, Timing and the Mandi",
        "category": Article.Category.ECONOMICS,
        "difficulty": Article.Difficulty.BEGINNER,
        "crop": "",
        "language": Article.Language.EN,
        "source_reference": "https://agmarknet.nic.in/",
        "body_markdown": """# Selling at a Better Price: Grading, Timing and the Mandi

The same quintal sold clean, at the right week, from the right platform earns more than the
hastiest sale at harvest.

## Before you sell
- Clean and grade your produce; traders pay for uniform, dry, unbroken material, and a graded
  load rarely gets mixed with the farmer's own poor-quality stock.
- Check the daily arrivals and price series for your commodity on the market information portal
  and the e-marketplace before choosing a mandi or a buyer.
- Know your rights at the yard: notice of rates, weighing on a verified scale, and the option to
  appeal; keep the sale slip, weighment slip and any agreement in writing.
- Compare a local trader's offer with the landed price of a neighbouring yard after freight,
  commission and labour.

## Choose the timing
- Farm-stored grain sold six to ten weeks after the harvest rush usually clears the cost of
  honest storage.
- Agreement/contract sale with a processor or exporter should be a written document with
  quality terms, rejection terms and payment days.
- Know the support price window and the registration process for procurement in your state so
  that you are not at the mercy of the yard on a heavy-arrival day.

> General guidance. Rates, platform rules and procurement calendars are notified by the State
> agricultural marketing board; verify before the transaction.
""",
    },
    {
        "title": "Using Weather Advisories for Spray and Irrigation Calls",
        "category": Article.Category.CROP_MANAGEMENT,
        "difficulty": Article.Difficulty.BEGINNER,
        "crop": "",
        "language": Article.Language.EN,
        "source_reference": "https://mausam.imd.gov.in/",
        "body_markdown": """# Using Weather Advisories for Spray and Irrigation Calls

A rain or heat alert two days ahead changes three decisions: whether to spray, whether to
irrigate heavily, and whether to harvest.

## Before spraying
- No rain for a few hours protects a contact spray; a forecast shower tomorrow usually wastes
  the tank and adds cost.
- Avoid spraying in strong wind or heat of the day - drift and evaporation loss, plus risk to
  the sprayer.
- Use the advisory for wind speed and humidity as well as rainfall.

## Before irrigating
- A forecast of good rain lets you skip an irrigation and save pump hours.
- Before a heat wave, a pre-irrigation cools the root zone and protects flowering crops; after
  heavy rain, check drainage at the low spots before the crop yellows.

## Harvest and post-harvest windows
- Unseasonal rain at harvest damages grain quality more than it damages yield - plan the
  harvest date around the dry spell, and have drying space ready.
- Store dried grain before the humid spell, not after.

## Where to get the warning
- The national weather service issues district-level nowcasts, and the State agriculture
  department sends crop-specific advisories to farmers; register your mobile number with the
  advisory service and keep the district warning number handy.

> General guidance. Local forecasts beat any app - cross-check the block-level weather sub-centre
> and the Krishi Meteorology advisories before a costly operation.
""",
    },
]


class Command(BaseCommand):
    help = "Insert the Learning Centre articles (idempotent)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--update",
            action="store_true",
            help="Refresh content of articles that already exist instead of skipping them.",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        created_count = 0
        updated_count = 0
        skipped_count = 0

        for payload in ARTICLES:
            title = payload["title"]
            fields = {k: v for k, v in payload.items() if k != "title"}
            article, created = Article.objects.get_or_create(title=title, defaults=fields)
            if created:
                created_count += 1
                continue
            if options["update"]:
                for field, value in fields.items():
                    setattr(article, field, value)
                article.slug = build_unique_slug(Article, article.title, article.pk)
                article.save()
                updated_count += 1
            else:
                skipped_count += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Learning articles seeded: {created_count} created, {updated_count} updated, "
                f"{skipped_count} already present (total {len(ARTICLES)} articles)."
            )
        )
