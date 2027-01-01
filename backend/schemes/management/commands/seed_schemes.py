"""Seed the public government-scheme catalogue with widely-known real schemes.

Every record keeps the honest framing used across the product: content is a summary of
official material, verified on the date of writing, and the farmer must confirm
eligibility with the issuing authority.
"""
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from schemes.models import DESCRIPTION_DISCLAIMER, Scheme

SUFFIX = " " + DESCRIPTION_DISCLAIMER


def _text(body):
    """Guarantee the seeded description always ends with the official-authority note."""
    body = " ".join(body.split())
    if body.endswith(DESCRIPTION_DISCLAIMER):
        return body
    return f"{body}{SUFFIX}"


SCHEMES = [
    {
        "name": "Pradhan Mantri Kisan Samman Nidhi (PM-KISAN)",
        "short_code": "PM-KISAN",
        "ministry": "Department of Agriculture and Farmers' Welfare, Government of India",
        "category": Scheme.Category.INCOME_SUPPORT,
        "description": _text(
            "PM-KISAN is a direct income support scheme that pays eligible landholding "
            "farmer families Rs 6,000 per year in three equal instalments of Rs 2,000 every "
            "four months, credited directly to their bank accounts through DBT. Exclusion "
            "categories, e-KYC requirements and the beneficiary list are revised from time to "
            "time by the Ministry, and several States add their own top-up or waiver support."
        ),
        "eligibility": (
            "Landholding farmer families living in rural India, as defined by the current "
            "guidelines. Institutional landholders and the notified higher-income exclusions "
            "(paying income-tax assessees, and professionals or pensioners in the notified "
            "categories) are left out; the family is counted as the husband, wife and minor "
            "children. Aadhaar, a seeded bank account and completed e-KYC are mandatory, and "
            "States may add exclusions."
        ),
        "benefits": (
            "Rs 6,000 per year in three four-monthly cash instalments, released to the "
            "Aadhaar-seeded bank account of every verified household in the beneficiary list."
        ),
        "required_documents": (
            "Aadhaar number, land records (khasra / khatauni / record-of-rights), bank account "
            "and IFSC with Aadhaar seeding, active mobile number, and the state application "
            "form or self-declaration where the State calls for one."
        ),
        "application_steps": (
            "1. Check whether the household is already in the beneficiary list on the PM-KISAN "
            "portal. 2. If the farmer is missing, submit the record through the State or "
            "village-level agriculture functionary / common service centre. 3. Complete e-KYC "
            "(Aadhaar-based) once prompted. 4. Track instalment status and raise a grievance in "
            "the farmer corner if a payment is not received."
        ),
        "official_url": "https://pmkisan.gov.in/",
        "state_scope": "all",
    },
    {
        "name": "Kisan Credit Card (KCC)",
        "short_code": "KCC",
        "ministry": "Ministry of Finance / NABARD, with State share on interest waivers",
        "category": Scheme.Category.CREDIT,
        "description": _text(
            "KCC gives farmers a revolving short-term credit limit for the seasonal costs of "
            "cropping - seed, fertiliser, plant protection, labour, maintenance of farm assets - "
            "and the facility has been extended to dairy, poultry and fisheries. The limit is "
            "worked out by the bank from the scale of finance for the crop and area, and the "
            "Government's interest subvention for short-term crop loans is passed on by "
            "lenders. Limits, rates and any additional State waiver are decided by the bank and "
            "the State, so the card terms must be read before signing."
        ),
        "eligibility": (
            "Cultivating farmers, including tenant farmers, oral lessees and sharecroppers, "
            "members of Self Help Groups or Joint Liability Groups, and farmers rearing animals "
            "or undertaking fisheries. A working-age farmer with a viable ploughing or husbandry "
            "plan can apply; banks may ask for collateral above the notified limit."
        ),
        "benefits": (
            "Timely seasonal credit with a simplified one-time limit endorsement, a RuPay KCC "
            "debit card usable at ATMs, low effective interest for prompt repayment where the "
            "subvention scheme is continued, and coverage for crop-loan-linked insurance where "
            "applicable."
        ),
        "required_documents": (
            "Aadhaar, PAN (where the sanction exceeds the limit notified by the bank), land "
            "records or tenancy/sharecropping proof, crop and area plan, bank account details, "
            "and passport-size photographs."
        ),
        "application_steps": (
            "1. Apply at any commercial bank, regional rural bank or cooperative bank branch, "
            "or through the online KCC link on the PM-KISAN / myScheme portal. 2. Submit the "
            "one-page KCC application with land and crop details. 3. Complete simplified KYC "
            "and, if required, collateral or guarantee formalities. 4. Collect the sanctioned "
            "limit slip and RuPay card, and draw and repay within the crop cycle to keep the "
            "subvention benefit."
        ),
        "official_url": "https://www.myscheme.gov.in/schemes/kcc",
        "state_scope": "all",
    },
    {
        "name": "Pradhan Mantri Fasal Bima Yojana (PMFBY)",
        "short_code": "PMFBY",
        "ministry": "Department of Agriculture and Farmers' Welfare, Government of India",
        "category": Scheme.Category.INSURANCE,
        "description": _text(
            "PMFBY is the national crop insurance scheme. It protects farmers against yield loss "
            "from prevented sowing and planting risks, named weather and pest perils, and "
            "post-harvest losses, and it settles claims on the basis of area-based yield "
            "assessment for the notified unit. The farmer's premium share is capped at a low "
            "percentage of the sum insured - historically 2% for Kharif food and oilseed crops, "
            "1.5% for Rabi food and oilseed crops and around 5% for annual commercial and "
            "horticultural crops - with the balance borne by the Centre and States. Notified "
            "crops, cut-off dates and sum insured change every season on the State calendar."
        ),
        "eligibility": (
            "Farmers (including tenant farmers and sharecroppers) growing the crops notified for "
            "their area in the season. Farmers who have taken a central or state share crop "
            "loan for the season are enrolled compulsorily; all others may enrol voluntarily "
            "before the notified cut-off. An insurable interest in the crop and a valid "
            "record-of-rights or tenancy entry are required."
        ),
        "benefits": (
            "Indemnity for crop failure paid through DBT against the notified sum insured, "
            "covering widespread pest and disease damage, hail and unseasonal rain where "
            "assessed, localised loss after joint survey, and prevented-sowing or post-harvest "
            "claims, with the low farmer premium share."
        ),
        "required_documents": (
            "Aadhaar, bank account with DBT details, land records (khasra / girdawari / "
            "record-of-rights), proof of sowing for the season, and consent for the policy bond; "
            "loanee farmers are enrolled with their loan application."
        ),
        "application_steps": (
            "1. Check the season's notified crop list, cut-off date and area on the PMFBY "
            "portal or with the block agriculture office. 2. Buy the policy at a bank, "
            "Common Service Centre, insurance company agent or the online portal before the "
            "cut-off and pay the farmer premium share. 3. Keep the policy bond and sow / transplant "
            "in the notified window. 4. Report localised damage to the insurer or gram panchayat "
            "so a joint survey and cut can be arranged."
        ),
        "official_url": "https://pmfby.gov.in/",
        "state_scope": "all",
    },
    {
        "name": "Soil Health Card Scheme",
        "short_code": "SHC",
        "ministry": "Department of Agriculture and Farmers' Welfare, Government of India",
        "category": Scheme.Category.SOIL,
        "description": _text(
            "Under the Soil Health Card scheme, government soil-testing laboratories analyse a "
            "farmer's soil for pH, electrical conductivity, organic carbon, the major nutrients "
            "and selected micro-nutrients, then issue a printed card carrying a crop-wise "
            "nutrient and fertiliser recommendation for that field. Testing is provided free to "
            "the farmer and cards are reissued on a periodic cycle. The advice is only as good "
            "as the sample, so insist on trained sampling and retest the same field every two "
            "to three years."
        ),
        "eligibility": (
            "Any farmer who allows a soil sample from their field to be drawn and tested; there "
            "is no farm-size or crop restriction. Cards are issued field-wise, so each "
            "reasonably uniform plot should be sampled separately rather than the whole holding "
            "as one mixed sample."
        ),
        "benefits": (
            "Free laboratory analysis with a written fertiliser, lime and organic-manure "
            "recommendation for the crops of that field, which cuts unnecessary urea and DAP "
            "use, improves nutrient balance, and lowers input cost per quintal over time."
        ),
        "required_documents": (
            "Farmer name and village, block and district, field / survey-number identification, "
            "and the labelled sample collected in the kit carrier bag by trained staff; no fee "
            "or application form is charged to the farmer."
        ),
        "application_steps": (
            "1. Ask the Krishi Vigyan Kendra, block agriculture office or the visiting soil "
            "survey team to draw a sample from each field unit. 2. Wait for the laboratory "
            "analysis. 3. Collect the printed card from the camp or download it from the Soil "
            "Health Card portal. 4. Follow the recommended fertiliser dose and organic-manure "
            "plan for the crop, and retest at the advised interval."
        ),
        "official_url": "https://www.soilhealth.dac.gov.in/",
        "state_scope": "all",
    },
    {
        "name": "PM Formalisation of Micro Food Processing Enterprises (PMFME)",
        "short_code": "PMFME",
        "ministry": "Ministry of Food Processing Industries, Government of India",
        "category": Scheme.Category.SUBSIDY,
        "description": _text(
            "PMFME helps micro food processing enterprises formalise by giving a credit-linked "
            "capital subsidy on a sanctioned term loan (presently 35% of the eligible project "
            "cost), along with skill training, technology, branding and One District One Product "
            "support. It also funds producer-organisation and cluster projects and works with "
            "implementing agencies that help applicants prepare project reports. The subsidy cap, "
            "eligible heads and the application window are notified by each State's nodal "
            "agency, so verify the local circular before investing."
        ),
        "eligibility": (
            "Existing and new micro food processing enterprises - individual artisans and sole "
            "proprietors, partnership firms, companies, farmer producer organisations and "
            "self-help groups - that can arrange the project cost through a bank loan and, where "
            "the product category requires it, hold FSSAI registration and Udyam registration."
        ),
        "benefits": (
            "Margin money on plant and machinery, civil work, processing and packaging "
            "infrastructure, working-carrying support, plus training in food safety, packaging, "
            "accounting and market linkage through the ODOP ecosystem."
        ),
        "required_documents": (
            "Aadhaar, Udyam / enterprise registration, land or premises documents, project "
            "estimate with vendor quotations, sanctioned term-loan and bank account details, "
            "FSSAI registration, and GSTIN where applicable."
        ),
        "application_steps": (
            "1. Register on the PMFME portal or approach the State nodal agency / implementing "
            "agency. 2. Prepare and upload the digital project report with cost estimates. "
            "3. Get the term loan sanctioned by a bank. 4. Complete installation and record asset "
            "creation, then apply for release of the capital subsidy as per the State guideline."
        ),
        "official_url": "https://pmfme.mofpi.gov.in/",
        "state_scope": "all",
    },
    {
        "name": "Agriculture Infrastructure Fund (AIF / Agri Infra Fund)",
        "short_code": "AIF",
        "ministry": "Department of Agriculture and Farmers' Welfare with NABARD",
        "category": Scheme.Category.CREDIT,
        "description": _text(
            "AIF is a pan-India financing facility for community-managed post-harvest management "
            "infrastructure and farming assets - primary agricultural markets, sorting and "
            "grading units, pack-houses, cold chains, silos and warehouses, custom hiring "
            "centres, and drone or farm-mechanisation services. Loans from eligible lenders "
            "carry an interest subvention of 3% per annum and credit guarantee cover up to "
            "Rs 2 crore per project in a location, though the loan itself can be larger. NABARD "
            "administers the facility with States and lending banks, and appraisal committees "
            "decide viability, so apply with a proper detailed project report."
        ),
        "eligibility": (
            "Farmer producer organisations and FPOs, primary agricultural credit societies, "
            "cooperative and agricultural marketing boards, APMC or market committees, self-help "
            "groups, registered companies and startups, sole proprietors, processors and sellers, "
            "farmers, agri-entrepreneurs and panchayati raj institutions who can arrange the "
            "project cost through a bank loan."
        ),
        "benefits": (
            "Long-tenure debt at a subvented effective interest rate, guarantee cover on loans "
            "up to Rs 2 crore, and support to build revenue-earning storage, cooling and "
            "mechanisation assets that reduce post-harvest loss."
        ),
        "required_documents": (
            "Detailed project report with Techno-economic assumptions, incorporation or "
            "registration documents, land ownership or allotment and technical clearances, bank "
            "account, and the implementation timeline with projected cash flows."
        ),
        "application_steps": (
            "1. Submit the project through the AIF portal's online project management system. "
            "2. Clear State-level screening and bank appraisal and sanction. 3. Implement the "
            "asset and get it operational. 4. Claim the interest subvention on the sanctioned "
            "loan as per the AIF guidelines and the lender's process."
        ),
        "official_url": "https://agriinfra.dac.gov.in/",
        "state_scope": "all",
    },
    {
        "name": "National Mission on Natural Farming",
        "short_code": "NMNF",
        "ministry": "Department of Agriculture and Farmers' Welfare, Government of India",
        "category": Scheme.Category.SUBSIDY,
        "description": _text(
            "The National Mission on Natural Farming promotes chemical-free, livestock-integrated "
            "farming. It trains farmers to prepare on-farm bio-inputs such as jeevamrit and "
            "bijamrit, to use mulching and live-root cover, and to build input production centres "
            "and cluster-level market channels instead of buying purchased synthetic inputs. "
            "Support amounts, training slots and the certification or branding help are announced "
            "State by State by the implementing agencies."
        ),
        "eligibility": (
            "Farmers who are willing to organise into clusters or groups and follow the notified "
            "natural farming practice protocol for their plot. Small and marginal farmers, tribal "
            "and rain-fed areas and interested farmer producer organisations are usually given "
            "priority, and the farmer must keep the farm practice record."
        ),
        "benefits": (
            "Free training and hand-holding, help with on-farm bio-input production units, "
            "cluster-level infrastructure support, and aggregation, branding and market linkage "
            "for the group's produce, with a steady fall in purchased input cost."
        ),
        "required_documents": (
            "Aadhaar and bank account details, land records for the plot, group or cluster "
            "membership details, and the farm plot and crop information needed for mapping."
        ),
        "application_steps": (
            "1. Enrol with the State agriculture department, a Krishi Vigyan Kendra or a partner "
            "agency. 2. Join the training programme and prepare the bio-inputs on the farm. "
            "3. Follow the practice protocol and get the plot mapped and monitored. 4. Sell "
            "through the cluster's aggregation and market channel."
        ),
        "official_url": "https://naturalfarming.dac.gov.in/",
        "state_scope": "all",
    },
    {
        "name": "Paramparagat Krishi Vikas Yojana (organic farming clusters)",
        "short_code": "PKVY",
        "ministry": "Department of Agriculture and Farmers' Welfare (under National Mission for Sustainable Agriculture)",
        "category": Scheme.Category.SUBSIDY,
        "description": _text(
            "PKVY promotes organic farming by farmer clusters and farmer producer organisations. "
            "Assistance covers organic input production, the Participatory Guarantee System for "
            "Certification (PGS-India) registration and inspection costs, and post-harvest and "
            "marketing support. Financial help is generally limited per farmer to about two "
            "hectares, and the per-hectare assistance, funding pattern and cluster norms follow "
            "the guidelines issued for the year, which each State implements."
        ),
        "eligibility": (
            "Farmers who join an organic farming cluster or FPO and commit to chemical-free "
            "practice with a documented input register. The plot is registered in the PGS-India "
            "database; farmers already covered by another scheme for the same activity may be "
            "excluded by the State."
        ),
        "benefits": (
            "Assistance for compost, bio-input and vermicompost infrastructure, certification and "
            "inspection support, and marketing help so the cluster can sell tagged organic "
            "produce at a better price."
        ),
        "required_documents": (
            "Aadhaar, land records, cluster or FPO registration and member list, the undertaking "
            "to follow the organic practice plan, and the maintained farm input register."
        ),
        "application_steps": (
            "1. Form or join an organic cluster in the block. 2. Register the cluster and the "
            "members with the district agriculture office through the PGS-India process. "
            "3. Implement the organic practice plan and keep input and yield records. "
            "4. Complete inspection and certification, then use the scheme's marketing support."
        ),
        "official_url": "https://www.myscheme.gov.in/schemes/pkvy",
        "state_scope": "all",
    },
    {
        "name": "Per Drop More Crop - Micro Irrigation (drip and sprinkler assistance)",
        "short_code": "PDMC",
        "ministry": "Department of Agriculture and Farmers' Welfare (component of PM-KSY)",
        "category": Scheme.Category.IRRIGATION,
        "description": _text(
            "Per Drop More Crop is the micro-irrigation component of the Pradhan Mantri Krishi "
            "Sinchayee Yojana and provides capital assistance for drip and sprinkler systems, "
            "including laterals, filters, fertigation kits and the source-side works. Recent "
            "guidelines assist a share of the system cost, higher for small and marginal farmers "
            "and lower for other farmers, with State top-ups and special 100% assistance "
            "announcements for small and marginal women farmers in several States. Because the "
            "per-hectare rates, area caps and the application window are fixed by State circulars, "
            "farmers should apply through the block horticulture or agriculture office."
        ),
        "eligibility": (
            "Farmers installing a drip or sprinkler system on a plot they own or legally lease, "
            "with a dependable water source (borewell, canal, pond, recycled water or rainwater "
            "harvesting structure). The same field is normally not eligible again until the "
            "useful life of the installed system is over, and the land record must match the "
            "applicant."
        ),
        "benefits": (
            "A subsidy on the cost of the micro-irrigation system, fertiliser saving through "
            "fertigation, more uniform water delivery in sandy or water-scarce soils, and "
            "labour saving on irrigation."
        ),
        "required_documents": (
            "Aadhaar, land record showing ownership or registered lease, proof of the water "
            "source, bank passbook, quotation for the system from an approved vendor, and the "
            "state application or portal registration number."
        ),
        "application_steps": (
            "1. Apply through the State micro-irrigation portal, the block horticulture or "
            "agriculture office, or an approved vendor working with the department. 2. Get the "
            "field and source verified and the sanction order issued. 3. Install the system with "
            "the approved vendor. 4. Submit the completion and invoice documents so the subsidy "
            "is released to the bank account."
        ),
        "official_url": "https://www.myscheme.gov.in/schemes/pmksypdmc",
        "state_scope": "all",
    },
]


class Command(BaseCommand):
    help = "Insert widely-known, officially documented government schemes (idempotent)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--update",
            action="store_true",
            help="Refresh the content of schemes that already exist instead of skipping them.",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        verified_on = timezone.localdate()
        created_count = 0
        updated_count = 0
        skipped_count = 0

        for payload in SCHEMES:
            record = dict(payload)
            record["source_verified_on"] = verified_on
            record["is_active"] = True
            name = record.pop("name")
            scheme, created = Scheme.objects.get_or_create(name=name, defaults=record)
            if created:
                created_count += 1
                continue
            if options["update"]:
                for field, value in record.items():
                    setattr(scheme, field, value)
                scheme.save()
                updated_count += 1
            else:
                skipped_count += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Schemes seeded: {created_count} created, {updated_count} updated, "
                f"{skipped_count} already present (total {len(SCHEMES)} known schemes)."
            )
        )
