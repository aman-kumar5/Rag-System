"""
LawLens Centralized Legal Risk Taxonomy

Defines standardized risk items, categories, regex patterns, severities,
grounded legal rationales, and targeted recommendations across all legal contracts.
Used consistently by:
- Clause Risk Evaluator
- Red Flag Card Generator
- Risk Dimension Scorer
- Counterfactual Simulator
- Annotated Contract PDF Exporter
"""

import re
from dataclasses import dataclass
from typing import List, Optional, Dict, Any, Tuple

@dataclass
class TaxonomyItem:
    taxonomy_id: str
    title: str
    dimension: str          # financial_exposure, termination, liability, ambiguity, missing_protections, temporal_consistency
    severity: str           # CRITICAL, HIGH, MEDIUM, LOW
    base_score: int         # 10 to 60
    patterns: List[str]     # Compiled regex patterns for precise matching
    concern: str            # Grounded legal / commercial explanation
    recommendation: str     # Targeted, actionable drafting remedy
    what_to_check: str      # Practical audit instruction
    legal_context: str      # Statutory / common law reference under Indian Contract Law

TAXONOMY_REGISTRY: List[TaxonomyItem] = [
    # ── 1. Financial Exposure ──
    TaxonomyItem(
        taxonomy_id="unilateral_price_escalation",
        title="Unilateral Price Escalation Without Consent",
        dimension="financial_exposure",
        severity="HIGH",
        base_score=40,
        patterns=[
            r"\bincreas(?:e|ing)\s+(?:the\s+)?(?:total\s+)?(?:contract\s+value|price|fees?|amount|rates?)\s+(?:at\s+any\s+time\s+)?without\s+(?:prior\s+)?(?:notice|written\s+consent)\b",
            r"\bunilaterally\s+(?:increase|escalate|raise|change)\s+(?:the\s+)?(?:price|fees?|contract\s+value|rates?)\b",
            r"\bmay\s+increase\s+(?:the\s+)?total\s+contract\s+value\b",
            r"\bchange\s+prices?\s+without\s+(?:prior\s+)?(?:written\s+)?(?:notice|consent)\b",
            r"\bescalat(?:e|ion)\s+(?:of\s+)?(?:fees?|prices?)\s+at\s+(?:sole\s+discretion|will)\b",
            r"\bincreas(?:e|ing)\s+(?:the\s+)?(?:total\s+)?(?:contract\s+value|price|fees?|rates?)\b"
        ],
        concern="Counterparty retains the arbitrary power to escalate contract price or total value without client approval or advance written notice.",
        recommendation="Require mutual written consent and a formal contract amendment before any fee or contract value escalation can take effect.",
        what_to_check="Ensure price adjustments require at least 30 days advance written notice and bilateral execution, preserving termination rights if rejected.",
        legal_context="Contractual price variations require mutual assent under Section 62 of the Indian Contract Act, 1872."
    ),
    TaxonomyItem(
        taxonomy_id="accelerated_payment_demand",
        title="Accelerated Payment Demand Window",
        dimension="financial_exposure",
        severity="MEDIUM",
        base_score=30,
        patterns=[
            r"\bwithin\s+(?:24|48)\s+hours\b",
            r"\bpay\s+all\s+additional\s+amounts\s+within\s+(?:24|48)\s+hours\b",
            r"\bimmediate\s+payment\s+upon\s+demand\b",
            r"\bpayable\s+immediately\s+upon\s+demand\b",
            r"\bdemand\s+payment\s+within\s+(?:24|48)\s+hours\b"
        ],
        concern="Imposes an accelerated 24–48 hour payment demand window under threat of immediate default, creating severe operational cash flow risk.",
        recommendation="Replace the 24–48 hour payment demand with standard commercial 15 to 30-day invoicing timelines and written cure notices.",
        what_to_check="Confirm payment schedules provide reasonable operational processing time before late fees or default triggers apply.",
        legal_context="Commercial payment terms should provide reasonable notice before default sanctions under Section 55 of the Indian Contract Act."
    ),
    TaxonomyItem(
        taxonomy_id="unilateral_rent_escalation",
        title="Unilateral Rent Escalation Without Notice or Consent",
        dimension="financial_exposure",
        severity="HIGH",
        base_score=45,
        patterns=[
            r"\bincreas(?:e|ing)\s+(?:the\s+)?rent\s+by\s+any\s+amount\s+at\s+any\s+time\s+without\s+(?:prior\s+)?(?:written\s+)?(?:notice|consent)\b",
            r"\bincreas(?:e|ing)\s+(?:the\s+)?rent\s+(?:at\s+any\s+time\s+)?without\s+(?:prior\s+)?(?:written\s+)?(?:notice|consent)\b",
            r"\brent\s+can\s+increase\s+at\s+any\s+time\b",
            r"\bmay\s+increase\s+the\s+rent\s+by\s+any\s+amount\b"
        ],
        concern="Landlord reserves arbitrary power to increase the rent by any amount at any time without advance written notice or tenant consent.",
        recommendation="Cap rent increases to an agreed statutory or index-linked rate (e.g., 5-10% annually) and require at least 30-60 days advance written notice.",
        what_to_check="Ensure rent increases require formal advance written notice and bilateral execution, preserving tenant termination rights if rejected.",
        legal_context="Unilateral rent increases without mutual consent violate standard tenancy law principles and state rent control regulations."
    ),
    TaxonomyItem(
        taxonomy_id="unreasonable_security_deposit_deductions",
        title="Unjustified Security Deposit Deductions & Wear-and-Tear Forfeiture",
        dimension="financial_exposure",
        severity="HIGH",
        base_score=45,
        patterns=[
            r"\bdeduct\s+any\s+amount\s+from\s+the\s+deposit\s+at\s+(?:their\s+)?sole\s+discretion\s+without\s+providing\s+bills,?\s+evidence,?\s+or\s+an\s+itemized\s+statement\b",
            r"\bdeduct\s+any\s+amount\s+from\s+the\s+deposit\s+at\s+(?:their\s+)?sole\s+discretion\b",
            r"\bwithout\s+providing\s+bills,?\s+evidence,?\s+or\s+an\s+itemized\s+statement\b",
            r"\bretain\s+the\s+entire\s+deposit\s+for\s+minor\s+scratches,?\s+routine\s+wear\s+and\s+tear,?\s+or\s+any\s+alleged\s+inconvenience\b",
            r"\bretain\s+the\s+entire\s+deposit\s+for\s+minor\s+scratches\b",
            r"\bdeposit\s+shall\s+not\s+be\s+refundable\s+if\s+the\s+tenant\s+leaves\s+before\s+the\s+end\s+of\s+the\s+term\b",
            r"\bdeposit\s+shall\s+not\s+be\s+refundable\s+if\s+the\s+tenant\s+leaves\b"
        ],
        concern="Allows discretionary deductions from the security deposit without bills or receipts, full forfeiture upon early exit, and retention for normal wear and tear.",
        recommendation="Require itemized contractor receipts and joint inspection prior to deductions, strictly exclude normal wear and tear, and mandate deposit refund within 15-30 days of vacating.",
        what_to_check="Verify that deductions require documented receipts and that normal wear and tear is expressly exempt from deductions.",
        legal_context="Security deposits must be refunded after deducting only verified actual damages beyond ordinary wear and tear."
    ),
    TaxonomyItem(
        taxonomy_id="arbitrary_damage_assessment_forfeiture",
        title="Unverified Property Damage Assessment & Disproportionate Forfeiture",
        dimension="financial_exposure",
        severity="HIGH",
        base_score=45,
        patterns=[
            r"\bdetermine\s+the\s+cost\s+of\s+any\s+alleged\s+damage\s+without\s+inspection,?\s+evidence,?\s+quotations,?\s+or\s+an\s+opportunity\s+for\s+the\s+tenant\s+to\s+respond\b",
            r"\bdetermine\s+the\s+cost\s+of\s+any\s+alleged\s+damage\s+without\s+inspection\b",
            r"\bretain\s+all\s+prepaid\s+rent\s+and\s+deposits\s+for\s+any\s+breach,?\s+regardless\s+of\s+the\s+seriousness\b",
            r"\bretain\s+all\s+prepaid\s+rent\s+and\s+deposits\s+for\s+any\s+breach\b"
        ],
        concern="Authorizes the landlord to determine damage amounts without inspection or quotations, and forfeits all prepaid rent and deposit for any breach regardless of actual loss.",
        recommendation="Require joint pre-vacation inspection, third-party repair quotes, and limit forfeiture strictly to actual, demonstrable financial damages.",
        what_to_check="Ensure damage determinations require evidence and written quotes, and that total forfeiture clauses are replaced with compensatory damages.",
        legal_context="Contractual forfeiture provisions detached from actual loss constitute unenforceable penalties under Section 74 of the Indian Contract Act."
    ),
    TaxonomyItem(
        taxonomy_id="absolute_no_refund_clause",
        title="Absolute Non-Refund Clause Despite Non-Delivery of Possession",
        dimension="financial_exposure",
        severity="CRITICAL",
        base_score=55,
        patterns=[
            r"\bno\s+rent,?\s+deposit,?\s+advance,?\s+maintenance\s+charge,?\s+or\s+other\s+payment\s+shall\s+be\s+refunded\s+under\s+any\s+circumstances\b",
            r"\bincluding\s+non-delivery\s+of\s+possession,?\s+serious\s+defects,?\s+unlawful\s+termination,?\s+or\s+the\s+landlord's\s+failure\s+to\s+perform\b",
            r"\ball\s+rent\s+and\s+advance\s+payments\s+are\s+non-refundable\s+under\s+every\s+circumstance\b",
            r"\bincluding\s+if\s+the\s+landlord\s+fails\s+to\s+provide\s+possession\s+or\s+essential\s+services\b",
            r"\bincluding\s+if\s+the\s+landlord\s+fails\s+to\s+provide\s+possession\b",
            r"\bincluding\s+non-delivery\s+of\s+possession\b",
            r"\bpossession\s+is\s+(?:never\s+)?provided[^.;,\n]*non-?refundable\b",
            r"\bnon-?refundable\b[^.;,\n]*\bpossession\s+is\s+(?:not|never)\s+provided\b"
        ],
        concern="Declares all rent, deposit, and advance payments completely non-refundable under all circumstances, even if possession is never provided, premises are unusable, or landlord breaches.",
        recommendation="Explicitly provide a full immediate refund of deposits and prepaid rent if possession is not handed over on the agreed date or if landlord commits material breach.",
        what_to_check="Verify that payments are refundable if possession is withheld, essential services fail, or the agreement is unlawfully terminated.",
        legal_context="Retaining advance consideration without delivering possession violates reciprocal promises under Sections 51-54 of the Indian Contract Act and constitutes unjust enrichment."
    ),
    TaxonomyItem(
        taxonomy_id="non_refundable_non_delivery",
        title="Non-Refundable Payments Despite Non-Delivery",
        dimension="financial_exposure",
        severity="HIGH",
        base_score=45,
        patterns=[
            r"\bnon-?refund(?:able)?\s+even\s+if\s+(?:services?\s+are\s+not\s+delivered|in\s+the\s+event\s+of\s+non-delivery|services?\s+fail)\b",
            r"\bnon-?refund(?:able)?\b[^.;,\n]*\b(?:non-?delivery|not\s+delivered|failure\s+to\s+deliver)\s+(?:of\s+)?(?:the\s+)?services?\b",
            r"\bincluding\s+failure\s+to\s+deliver\s+(?:the\s+)?services?\b",
            r"\bfees?\s+(?:paid\s+)?(?:shall\s+be|are)\s+strictly\s+non-?refundable\b",
            r"\bno\s+refund\s+shall\s+be\s+provided\s+under\s+any\s+circumstances\b",
            r"\bforfeited\s+regardless\s+of\s+performance\b"
        ],
        concern="Payments or fees are declared non-refundable even where performance, goods, or deliverables are delayed, cancelled, or never provided.",
        recommendation="Provide explicit refund remedies and pro-rata restitution if contractual commitments are unperformed, deficient, or cancelled due to counterparty default.",
        what_to_check="Tie advance payments to verified milestone deliverables with express refund remedies upon non-performance.",
        legal_context="Total forfeiture without consideration constitutes unjust enrichment and is subject to restitution under Section 65 of the Indian Contract Act."
    ),
    TaxonomyItem(
        taxonomy_id="indefinite_payment_withholding",
        title="Indefinite Payment Withholding Without Explanation",
        dimension="financial_exposure",
        severity="CRITICAL",
        base_score=45,
        patterns=[
            r"\bwithhold\s+payment\s+indefinitely\b|\bindefinitely\s+without\s+explanation\b",
            r"\bwithhold\s+funds\s+without\s+(?:timeline|explanation|recourse)\b",
            r"\bwithhold(?:ing)?\s+payment\b"
        ],
        concern="Counterparty may withhold invoiced funds indefinitely without itemized written justification, timeline, or independent resolution.",
        recommendation="Limit withholding strictly to bona fide disputed amounts, requiring written explanation within 10 days and interest on improper withholding.",
        what_to_check="Require undisputed invoice amounts to be paid promptly and restrict withholding to verified contested portions.",
        legal_context="Unilateral refusal to perform reciprocal payment obligations breaches Section 51 of the Indian Contract Act."
    ),
    TaxonomyItem(
        taxonomy_id="disproportionate_penalties",
        title="Disproportionate Penalty / Liquidated Damages",
        dimension="financial_exposure",
        severity="HIGH",
        base_score=35,
        patterns=[
            r"\bpay\s+back\s+double\b|\bpenal\s+interest\b|\bliquidated\s+damages\s+exceeding\b|\bpenalty\s+of\s+(?:double|triple|100%)\b",
            r"\bpay\s+back\b|\bdouble\s+the\b|\bliquidated\s+damages\b|\bpenalty\s+of\b"
        ],
        concern="Imposes disproportionate penal damages exceeding genuine pre-estimates of actual operational loss.",
        recommendation="Cap liquidated damages at direct verifiable loss or an agreed reasonable percentage of total contract fees.",
        what_to_check="Ensure damages represent genuine pre-estimates of actual loss rather than coercive penalties.",
        legal_context="Stipulations in the nature of penalty are governed and limited to reasonable compensation under Section 74 of the Indian Contract Act."
    ),
    TaxonomyItem(
        taxonomy_id="intellectual_property_exclusion",
        title="Deprivation of IP Ownership & Customer Data Resale",
        dimension="financial_exposure",
        severity="HIGH",
        base_score=40,
        patterns=[
            r"\bshall\s+not\s+receive\s+any\s+ownership\s+rights\s+or\s+guaranteed\s+licen[sc]e\b",
            r"\bpay\s+(?:the\s+)?full\s+contract\s+value\s+but\s+shall\s+not\s+receive\b",
            r"\breuse\s+or\s+sell\s+the\s+client's\s+confidential\s+business\s+materials\b",
            r"\bproject-specific\s+data\s+to\s+other\s+customers\b"
        ],
        concern="Client pays full contract value but receives no ownership or guaranteed licence to the delivered software, while counterparty claims rights to resell client data.",
        recommendation="Ensure full payment transfers exclusive ownership or provides an irrevocable, perpetual, worldwide license to the deliverables, strictly prohibiting resale of client materials.",
        what_to_check="Confirm that deliverables become client property upon payment or carry an unconstrained commercial license.",
        legal_context="Paid development without license or assignment leaves the paying party without consideration under Section 25 of the Indian Contract Act and Section 17 of the Copyright Act, 1957."
    ),

    # ── 2. Termination Risk ──
    TaxonomyItem(
        taxonomy_id="termination_without_notice",
        title="Immediate Termination Without Notice or Cause",
        dimension="termination",
        severity="HIGH",
        base_score=40,
        patterns=[
            r"\bterminate\s+(?:this\s+agreement\s+)?at\s+any\s+time\s+without\s+(?:providing\s+a\s+reason\s+or\s+)?prior\s+notice\b",
            r"\bterminate\s+immediately\s+without\s+(?:prior\s+)?notice\b",
            r"\bterminate\s+without\s+(?:prior\s+)?notice\b",
            r"\bno\s+prior\s+notice\s+required\s+for\s+termination\b",
            r"\bterminate\s+immediately\b",
            r"\bno\s+notice\b"
        ],
        concern="Allows unilateral immediate termination without advance warning, defined default grounds, or opportunity to cure.",
        recommendation="Introduce a mandatory written notice period (e.g., 30 days) and an opportunity to cure breaches before termination.",
        what_to_check="Verify whether termination requires reasonable advance written notice and a formal cure period.",
        legal_context="Reasonable notice of termination is required to prevent abrupt commercial disruption under standard contractual principles."
    ),
    TaxonomyItem(
        taxonomy_id="asymmetric_termination",
        title="Asymmetric / One-Sided Termination Rights",
        dimension="termination",
        severity="HIGH",
        base_score=35,
        patterns=[
            r"\bclient\s+may\s+terminate\s+this\s+agreement\s+only\s+with\s+the\s+written\s+permission\b",
            r"\bonly\s+with\s+the\s+written\s+permission\s+of\s+(?:the\s+)?service\s+provider\b",
            r"\b(?:service\s+provider|company|vendor)\s+may\s+terminate[^.;,\n]*client\s+shall\s+not\s+(?:have\s+the\s+right\s+to\s+)?terminate\b",
            r"\bsole\s+and\s+exclusive\s+right\s+to\s+terminate\b",
            r"\bunilateral\s+right\s+to\s+terminate\b",
            r"\bwithout\s+cause\b",
            r"\bconvenience\s+of\b|\bfor\s+convenience\b"
        ],
        concern="Grants broad termination for convenience to one party while requiring the counterparty to obtain written permission to exit.",
        recommendation="Ensure termination rights are mutual and reciprocal with equal notice windows for both parties.",
        what_to_check="Balance termination clauses so both parties share identical rights to exit upon breach or for convenience.",
        legal_context="Unilateral unconstrained exit rights disrupt reciprocal promise mutuality under Section 37 of the Indian Contract Act."
    ),
    TaxonomyItem(
        taxonomy_id="advance_retention_on_termination",
        title="Retention of Advance Payments After Termination",
        dimension="termination",
        severity="HIGH",
        base_score=35,
        patterns=[
            r"\bretain\s+all\s+payments\s+received,?\s+regardless\s+of\s+(?:the\s+)?work\s+completed\b",
            r"\bretain\s+(?:all\s+)?advance\s+payments?\s+upon\s+termination\b",
            r"\badvance\s+payments?\s+(?:shall\s+be|are)\s+forfeited\s+upon\s+termination\b",
            r"\bforfeit\s+(?:all\s+)?sums\s+paid\s+upon\s+termination\b"
        ],
        concern="Counterparty retains unearned advance payments upon contract termination regardless of work completed or breach cause.",
        recommendation="Provide that upon termination, unearned advance payments are refunded on a pro-rata basis for incomplete work.",
        what_to_check="Confirm termination provisions require restitution of unspent advance deposits.",
        legal_context="Sections 64 and 65 of the Indian Contract Act mandate restoration of advantage received under a rescinded contract."
    ),
    TaxonomyItem(
        taxonomy_id="tenant_barred_termination",
        title="Immediate Termination Without Notice & Tenant Termination Bar",
        dimension="termination",
        severity="CRITICAL",
        base_score=50,
        patterns=[
            r"\bterminate\s+this\s+agreement\s+immediately\s+at\s+any\s+time,?\s+without\s+cause,?\s+notice,?\s+or\s+opportunity\s+for\s+the\s+tenant\s+to\s+remedy\s+an\s+alleged\s+breach\b",
            r"\bterminate\s+this\s+agreement\s+immediately\s+at\s+any\s+time,?\s+without\s+cause\b",
            r"\btenant\s+may\s+terminate\s+the\s+agreement\s+only\s+with\s+the\s+landlord's\s+written\s+permission\b",
            r"\btenant\s+must\s+vacate\s+within\s+24\s+hours\s+and\s+forfeit\s+all\s+prepaid\s+rent\s+and\s+the\s+security\s+deposit\b",
            r"\bvacate\s+within\s+24\s+hours\s+and\s+forfeit\b"
        ],
        concern="Grants landlord immediate termination rights without notice or cure, bars tenant from terminating without landlord permission, and forces 24-hour eviction with total forfeiture.",
        recommendation="Establish mutual 30-day written notice for termination, provide at least a 15-day cure period for breaches, and eliminate the landlord permission requirement for tenant termination.",
        what_to_check="Ensure termination windows are bilateral and that tenants receive reasonable notice to vacate without forfeiting prepaid funds.",
        legal_context="Asymmetric termination barring one party from exiting creates an unconscionable contractual restraint under Indian Contract law."
    ),
    TaxonomyItem(
        taxonomy_id="essential_utilities_disconnection",
        title="Unlawful Disconnection of Essential Utilities",
        dimension="termination",
        severity="CRITICAL",
        base_score=55,
        patterns=[
            r"\bdisconnect\s+or\s+restrict\s+water,?\s+electricity,?\s+internet\s+access,?\s+or\s+other\s+services\s+at\s+any\s+time\s+without\s+notice\b",
            r"\bdisconnect\s+or\s+restrict\s+water,?\s+electricity\b",
            r"\bnot\s+claim\s+compensation\s+or\s+rent\s+reduction\s+for\s+any\s+interruption,?\s+regardless\s+of\s+its\s+duration\s+or\s+cause\b"
        ],
        concern="Authorizes the landlord to unilaterally cut off essential water and electricity without notice, and deprives tenant of rent reduction during service disruption.",
        recommendation="Expressly prohibit disconnection of essential services (water/power) without court order; provide immediate rent abatement if essential utilities are interrupted.",
        what_to_check="Ensure essential services cannot be withheld as a private enforcement tool, which is illegal under rent control and municipal statutes.",
        legal_context="Cutting off essential services to a tenant is an offence under Section 29 of the Maharashtra Rent Control Act and similar state tenancy laws."
    ),
    TaxonomyItem(
        taxonomy_id="unlawful_self_help_eviction",
        title="Extra-Judicial Self-Help Eviction & Lock Changing",
        dimension="termination",
        severity="CRITICAL",
        base_score=55,
        patterns=[
            r"\bchange\s+the\s+locks,?\s+remove\s+the\s+tenant's\s+belongings,?\s+or\s+take\s+possession\s+of\s+the\s+premises\s+without\s+following\s+applicable\s+legal\s+procedures\b",
            r"\bchange\s+the\s+locks,?\s+remove\s+the\s+tenant's\s+belongings\b",
            r"\btake\s+possession\s+of\s+the\s+premises\s+without\s+following\s+applicable\s+legal\s+procedures\b",
            r"\bnot\s+be\s+liable\s+for\s+any\s+resulting\s+loss\s+of\s+property,?\s+accommodation,?\s+or\s+business\b"
        ],
        concern="Allows landlord to change locks, seize tenant belongings, and repossess the property without following legal eviction procedures, while disclaiming liability for lost property.",
        recommendation="Provide that repossession must proceed strictly through due process of law before the competent Rent Authority or Court, with mandatory 30-day notice.",
        what_to_check="Ensure extra-judicial eviction and lock-changing clauses are struck down in favor of statutory legal process.",
        legal_context="Forcible dispossession without due process of law is illegal under Section 6 of the Specific Relief Act, 1963 and settled Supreme Court jurisprudence."
    ),
    TaxonomyItem(
        taxonomy_id="disproportionate_tenant_restrictions",
        title="Excessive Tenant Restrictions & Instant Forfeiture on Minor Breach",
        dimension="termination",
        severity="HIGH",
        base_score=40,
        patterns=[
            r"\bmay\s+not\s+receive\s+guests,?\s+work\s+from\s+home,?\s+or\s+keep\s+personal\s+belongings\s+in\s+common\s+areas\s+without\s+prior\s+written\s+permission\b",
            r"\bmay\s+not\s+receive\s+guests,?\s+work\s+from\s+home\b",
            r"\bchange\s+these\s+restrictions\s+at\s+any\s+time\s+without\s+notice\b",
            r"\bminor\s+or\s+accidental\s+breach,?\s+may\s+result\s+in\s+immediate\s+termination\s+and\s+forfeiture\s+of\s+all\s+payments\b"
        ],
        concern="Imposes severe lifestyle restrictions (no guests, no remote work) modifiable at will, with immediate termination and total forfeiture for minor or accidental infractions.",
        recommendation="Protect tenant's reasonable right to guests and ordinary residential use; restrict termination strictly to material, unrectified breaches after 15 days notice.",
        what_to_check="Ensure residential occupancy rights are preserved and penalties are proportional to actual damage.",
        legal_context="Residential leases imply quiet enjoyment and reasonable domestic use under Section 108 of the Transfer of Property Act."
    ),

    # ── 3. Liability & Indemnity ──
    TaxonomyItem(
        taxonomy_id="excessive_liability_exclusion",
        title="Excessive or Zero Liability Exclusion",
        dimension="liability",
        severity="CRITICAL",
        base_score=55,
        patterns=[
            r"\bliability\s+shall\s+be\s+zero\s+in\s+all\s+circumstances\b",
            r"\bliability\s+(?:is\s+stated\s+to\s+be\s+|shall\s+be\s+|is\s+)?zero\b|\bzero\s+liability\b",
            r"\bshall\s+not\s+be\s+liable\s+for\s+any\s+direct,?\s+indirect\b",
            r"\bregardless\s+of\s+whether\s+such\s+loss\s+results\s+from\s+negligence,?\s+breach\b",
            r"\bexcludes?\s+liability\s+for\s+(?:both\s+)?direct\s+and\s+indirect\s+(?:losses|damages)\b",
            r"\bexcludes?\s+liability\s+for\s+direct\s+(?:losses|damages)\b",
            r"\beven\s+where\s+caused\s+by\s+(?:gross\s+)?negligence\s+or\s+breach\b",
            r"\bclient\s+shall\s+be\s+solely\s+responsible\s+for\s+all\s+losses[^.;,\n]*even\s+when\s+caused\s+by\s+(?:the\s+)?service\s+provider\b",
            r"\bdisclaims?\s+all\s+liability\s+whatsoever\b",
            r"\bshall\s+have\s+no\s+liability\b[^.;,\n]*\b(?:negligence|breach)\b",
            r"\bunlimited\s+liability\b",
            r"\bwaive\s+all\s+rights\b|\bwaives?\s+any\s+(?:and\s+all\s+)?claims?\b"
        ],
        concern="Total exclusion of liability for direct losses, breach, and negligence, setting liability to zero and making the client solely responsible even for harms caused by the service provider.",
        recommendation="Eliminate total liability exclusions for breach and negligence, establish a reasonable mutual liability cap (e.g., 1x total contract fees), and confirm direct damages remain recoverable.",
        what_to_check="Verify that liability exclusions do not absolve intentional breach, gross negligence, or direct verifiable damages.",
        legal_context="Clauses excluding liability for willful breach or gross negligence are void as contrary to public policy under Section 23 of the Indian Contract Act."
    ),
    TaxonomyItem(
        taxonomy_id="confidentiality_data_misuse",
        title="Unauthorized Sale or Misuse of Confidential & Personal Data",
        dimension="liability",
        severity="CRITICAL",
        base_score=50,
        patterns=[
            r"\b(?:disclose,?\s+)?sell,?\s+(?:transfer,?\s+or\s+otherwise\s+)?use\s+any\s+confidential\s+information\b",
            r"\bpasswords?,?\s+and\s+personal\s+data\b",
            r"\bconfidentiality\s+obligations?\s+shall\s+apply\s+only\s+to\s+(?:the\s+)?client\b",
            r"\bno\s+security\s+safeguards?,?\s+data\s+retention\s+limits?,?\s+or\s+procedures?\s+for\s+reporting\s+data\s+breaches\b",
            r"\bcommercial\s+purpose\s+without\s+obtaining\s+further\s+permission\b"
        ],
        concern="Allows counterparty to disclose, sell, or commercialize confidential data, passwords, and personal records without bilateral confidentiality or data breach procedures.",
        recommendation="Institute strict bilateral non-disclosure obligations, prohibit any sale or commercialization of client data, and mandate DPDP Act 2023 compliant data protection safeguards.",
        what_to_check="Confirm confidentiality obligations bind both parties equally and restrict use strictly to contract execution.",
        legal_context="Unauthorized commercialization of personal data violates the Digital Personal Data Protection Act, 2023 and Section 43A of the Information Technology Act, 2000."
    ),
    TaxonomyItem(
        taxonomy_id="broad_indemnification",
        title="One-Sided Broad Indemnification & Lack of Reciprocity",
        dimension="liability",
        severity="HIGH",
        base_score=45,
        patterns=[
            r"\bshall\s+indemnify\s+and\s+hold\s+harmless[^.;,\n]*whether\s+or\s+not\s+the\s+client\s+was\s+responsible\b",
            r"\bshall\s+have\s+no\s+reciprocal\s+indemnification\s+obligation\b",
            r"\beven\s+if\s+a\s+claim\s+results\s+from\s+its\s+own\s+misconduct,?\s+breach,?\s+or\s+infringement\b",
            r"\bindemnif(?:y|ication)\b[^.;,\n]*\bregardless\s+of\s+(?:whether\s+(?:the\s+)?client\s+was\s+responsible|fault)\b",
            r"\bno\s+reciprocal\s+indemnif(?:y|ication)\b|\bhas\s+no\s+reciprocal\s+indemnification\b",
            r"\bindemnify\s+and\s+hold\s+harmless\b[^.;,\n]*\bany\s+and\s+all\s+claims\b",
            r"\bindemnify\s+and\s+hold\s+harmless\b|\bindemnify,?\s+defend\b",
            r"\bany\s+and\s+all\s+claims\b|\ball\s+claims,?\s+damages\b"
        ],
        concern="Imposes one-sided indemnity on the client regardless of fault or causation, while exempting the service provider from its own misconduct, breach, or infringement.",
        recommendation="Make indemnity reciprocal, limit scope to direct third-party claims caused by breach or gross negligence, and strictly exclude the counterparty's own misconduct.",
        what_to_check="Confirm indemnity obligations are bilateral, fault-based, and exclude claims arising from the counterparty's own negligence or breach.",
        legal_context="Indemnity contracts under Section 124 of the Indian Contract Act should align with direct causation and mutual obligations."
    ),
    TaxonomyItem(
        taxonomy_id="arbitrary_entry_privacy_violation",
        title="Arbitrary Landlord Entry & Privacy Infringement",
        dimension="liability",
        severity="HIGH",
        base_score=45,
        patterns=[
            r"\benter\s+the\s+premises\s+at\s+any\s+time,?\s+including\s+at\s+night,?\s+without\s+informing\s+the\s+tenant\s+or\s+obtaining\s+consent\b",
            r"\benter\s+the\s+premises\s+at\s+any\s+time,?\s+including\s+at\s+night\b",
            r"\binspect,?\s+photograph,?\s+or\s+allow\s+third\s+parties\s+to\s+enter\s+the\s+premises\s+at\s+their\s+discretion\b",
            r"\binspect,?\s+photograph,?\s+or\s+allow\s+third\s+parties\s+to\s+enter\b",
            r"\btenant\s+shall\s+have\s+no\s+right\s+to\s+object\s+to\s+entry\b"
        ],
        concern="Grants landlord unrestricted access at any time, including at night, without notice or consent, and permits unauthorized photographing and third-party entry.",
        recommendation="Require at least 24 hours advance written notice for entry, restrict inspections to normal daytime hours (9 AM - 6 PM), and require tenant presence or consent.",
        what_to_check="Ensure entry clauses require advance written notice, reasonable hours, and explicit tenant consent except in life-threatening emergencies.",
        legal_context="Tenant is entitled to peaceful possession and quiet enjoyment under Section 108 of the Transfer of Property Act, 1882."
    ),
    TaxonomyItem(
        taxonomy_id="tenant_structural_repairs_burden",
        title="Disproportionate Structural Repair Burden & Habitability Disclaimer",
        dimension="liability",
        severity="HIGH",
        base_score=45,
        patterns=[
            r"\bpay\s+for\s+all\s+repairs,?\s+including\s+structural\s+defects,?\s+plumbing\s+failures,?\s+electrical\s+faults,?\s+roof\s+leakage,?\s+and\s+damage\s+caused\s+by\s+ordinary\s+wear\s+and\s+tear,?\s+regardless\s+of\s+fault\b",
            r"\bpay\s+for\s+all\s+repairs,?\s+including\s+structural\s+defects\b",
            r"\bno\s+obligation\s+to\s+maintain\s+the\s+premises\s+in\s+a\s+habitable\s+condition\s+or\s+repair\s+defects\s+existing\s+before\s+the\s+tenancy\b",
            r"\bno\s+obligation\s+to\s+maintain\s+the\s+premises\s+in\s+a\s+habitable\s+condition\b",
            r"\bcontinue\s+paying\s+full\s+rent\s+even\s+if\s+the\s+premises\s+become\s+unusable\s+due\s+to\s+serious\s+defects\b",
            r"\bcontinue\s+paying\s+full\s+rent\s+even\s+if\s+the\s+premises\s+become\s+unusable\b"
        ],
        concern="Shifts structural, plumbing, electrical, and wear-and-tear repair costs onto tenant regardless of fault, disclaims habitability, and compels full rent for unusable premises.",
        recommendation="Assign structural, roof, and pre-existing repairs exclusively to landlord; provide rent abatement or lease cancellation if premises become uninhabitable.",
        what_to_check="Confirm structural repairs are the landlord's obligation and that tenant responsibility is strictly limited to minor interior day-to-day upkeep.",
        legal_context="Landlords bear the obligation to maintain leased premises in tenantable repair under Section 108(f) of the Transfer of Property Act."
    ),
    TaxonomyItem(
        taxonomy_id="landlord_zero_liability_tenant_indemnity",
        title="Landlord Zero Liability & Non-Reciprocal Tenant Indemnity",
        dimension="liability",
        severity="CRITICAL",
        base_score=55,
        patterns=[
            r"\btenant\s+shall\s+be\s+solely\s+responsible\s+for\s+all\s+injury,?\s+loss,?\s+damage,?\s+legal\s+expenses[^.;,\n]*even\s+if\s+caused\s+by\s+the\s+landlord's\s+negligence\b",
            r"\blandlord\s+shall\s+have\s+no\s+liability\s+under\s+any\s+circumstances\b",
            r"\btenant\s+shall\s+indemnify\s+and\s+hold\s+the\s+landlord\s+harmless\s+against\s+every\s+claim[^.;,\n]*whether\s+or\s+not\s+the\s+tenant\s+caused\s+the\s+event\b",
            r"\blandlord\s+shall\s+have\s+no\s+reciprocal\s+indemnification\b"
        ],
        concern="Excludes landlord from all liability even for its own negligence or structural failure, while forcing tenant to indemnify landlord for events the tenant did not cause.",
        recommendation="Make liability and indemnity reciprocal, fault-based, and ensure landlord remains liable for structural defects, negligence, and property maintenance breaches.",
        what_to_check="Verify that indemnities are reciprocal and that the landlord cannot disclaim liability for its own negligence or statutory violations.",
        legal_context="Exclusion of liability for negligence causing personal injury or property damage is contrary to public policy under Section 23 of the Indian Contract Act."
    ),
    TaxonomyItem(
        taxonomy_id="unlawful_threat_violence",
        title="Unlawful Threat of Violence / Criminal Coercion",
        dimension="liability",
        severity="CRITICAL",
        base_score=60,
        patterns=[
            r"\bkill\b|\bhurt\b|\bviolence\b|\bthreaten\b|\bextort\b|\bdeadly\b"
        ],
        concern="Contains unlawful coercive language or threat of physical harm, rendering the contract void and subjecting it to criminal liability under Bharatiya Nyaya Sanhita.",
        recommendation="Immediately excise all coercive or threatening language, which renders the contract void under Section 23 of the Indian Contract Act.",
        what_to_check="Ensure contract terms rely exclusively on lawful civil remedies and dispute resolution procedures.",
        legal_context="Agreements obtained by coercion or involving illegal acts are void under Section 19 and Section 23 of the Indian Contract Act."
    ),

    # ── 4. Ambiguity & Unilateral Modification ──
    TaxonomyItem(
        taxonomy_id="unilateral_modification",
        title="Unilateral Contract Modification Right",
        dimension="ambiguity",
        severity="HIGH",
        base_score=40,
        patterns=[
            r"\bmodify\s+any\s+provision\s+of\s+this\s+agreement[^.;,\n]*by\s+sending\s+an\s+email\s+notification\b",
            r"\bcontinued\s+use[^.;,\n]*automatically\s+constitute\s+acceptance\b",
            r"\bwhether\s+or\s+not\s+the\s+client\s+has\s+read\s+or\s+agreed\b",
            r"\b(?:amend|modify|alter|revise|change)\s+(?:this\s+)?(?:agreement|contract|terms|policies)\s+unilaterally\b",
            r"\bunilaterally\s+(?:amend|modify|alter|revise|change)\s+(?:this\s+)?(?:agreement|contract|terms|policies)\b",
            r"\breserves?\s+the\s+right\s+to\s+(?:amend|modify|alter|change)\s+(?:these\s+terms|this\s+agreement)\s+at\s+any\s+time\s+without\s+(?:prior\s+)?(?:written\s+)?(?:notice|consent)\b",
            r"\bunilateral\s+amendment\b",
            r"\bunilateral(?:ly)?\b"
        ],
        concern="Grants one party arbitrary power to amend contract terms or pricing through simple email notice, deeming continued use automatic acceptance without bilateral execution.",
        recommendation="Require mutual written consent executed by authorized representatives of both parties for any contract modification.",
        what_to_check="Ensure amendments require formal bilateral written execution rather than unilateral notifications.",
        legal_context="Novation and modification of contracts require mutual consensus under Section 62 of the Indian Contract Act."
    ),
    TaxonomyItem(
        taxonomy_id="ambiguous_scope_acceptance",
        title="Ambiguous Scope & Verbal Acceptance Criteria",
        dimension="ambiguity",
        severity="MEDIUM",
        base_score=35,
        patterns=[
            r"\bacceptance\s+criteria\s+may\s+be\s+decided\s+verbally\b",
            r"\bdecided\s+verbally\s+by\s+either\s+party\b",
            r"\bdecided\s+verbally\b",
            r"\bno\s+written\s+approval\s+is\s+necessary\s+for\s+additional\s+work\b",
            r"\bno\s+written\s+approval\s+(?:is\s+)?(?:necessary|required)\b",
            r"\bfrom\s+time\s+to\s+time\s+at\s+its\s+discretion\b",
            r"\bas\s+determined\s+by\s+(?:service\s+provider|company)\s+in\s+its\s+sole\s+discretion\b",
            r"\bsole\s+discretion\b",
            r"\bfrom\s+time\s+to\s+time\b"
        ],
        concern="Contractual obligations, acceptance criteria, or discretionary decisions are left to informal verbal agreement or unilateral determination without objective metrics.",
        recommendation="Define objective written specifications, performance KPIs, and require mutual written consent rather than unilateral discretion.",
        what_to_check="Define objective performance standards and an enforceable written change order process.",
        legal_context="Agreements whose meaning is not certain or capable of being made certain are void under Section 29 of the Indian Contract Act."
    ),
    TaxonomyItem(
        taxonomy_id="unilateral_dispute_arbiter_legal_costs",
        title="Unilateral Dispute Adjudication & Absolute Cost Shifting",
        dimension="ambiguity",
        severity="HIGH",
        base_score=45,
        patterns=[
            r"\bdecide\s+whether\s+a\s+dispute\s+exists\s+and\s+determine\s+the\s+amount\s+payable\s+by\s+the\s+tenant\b",
            r"\btenant\s+must\s+pay\s+all\s+legal\s+expenses\s+incurred\s+by\s+the\s+landlord,?\s+regardless\s+of\s+the\s+outcome\b",
            r"\btenant\s+waives\s+all\s+rights\s+to\s+challenge\s+deductions,?\s+termination,?\s+or\s+demands\s+made\s+by\s+the\s+landlord\b",
            r"\bwaives?\s+all\s+rights\s+to\s+challenge\s+deductions\b",
            r"\bpay\s+all\s+legal\s+expenses[^.;,\n]*regardless\s+of\s+the\s+outcome\b"
        ],
        concern="Appoints landlord as sole judge of disputes, mandates tenant pay landlord's legal expenses regardless of outcome, and forces total waiver of dispute rights.",
        recommendation="Provide for neutral dispute resolution through competent civil courts or arbitration, with costs awarded by the tribunal according to merit.",
        what_to_check="Ensure dispute resolution is independent and that unilateral legal cost shifting and rights waivers are removed.",
        legal_context="Clauses barring a party from enforcing legal rights in ordinary tribunals are void under Section 28 of the Indian Contract Act."
    ),
    TaxonomyItem(
        taxonomy_id="unilateral_tenancy_amendments",
        title="Unilateral Contract Modification via Message or Email",
        dimension="ambiguity",
        severity="HIGH",
        base_score=45,
        patterns=[
            r"\bamend\s+any\s+provision\s+of\s+this\s+agreement[^.;,\n]*by\s+sending\s+a\s+message\s+or\s+email\b",
            r"\bamend\s+any\s+provision\s+of\s+this\s+agreement,?\s+including\s+rent,?\s+deposit,?\s+access\s+rights\b",
            r"\bcontinued\s+occupation\s+of\s+the\s+premises\s+shall\s+automatically\s+constitute\s+acceptance\b",
            r"\bwhether\s+or\s+not\s+the\s+tenant\s+reads\s+or\s+agrees\s+to\s+them\b"
        ],
        concern="Grants landlord power to amend rent, deposit, and access terms via email or message, deeming continued occupancy automatic acceptance without tenant consent.",
        recommendation="Require mutual written consent executed by both landlord and tenant for any amendment to lease terms, rent, or deposit.",
        what_to_check="Ensure contract modifications require bilateral written execution rather than unilateral messages.",
        legal_context="Contractual amendments require mutual consent under Section 62 of the Indian Contract Act."
    ),
    TaxonomyItem(
        taxonomy_id="unilateral_contract_interpretation_replacement",
        title="Unilateral Contract Interpretation & Arbitrary Provision Replacement",
        dimension="ambiguity",
        severity="HIGH",
        base_score=40,
        patterns=[
            r"\blandlord's\s+interpretation\s+of\s+any\s+ambiguity\s+shall\s+be\s+final\s+and\s+binding\b",
            r"\breplace\s+it\s+with\s+any\s+provision\s+they\s+consider\s+appropriate\s+without\s+the\s+tenant's\s+consent\b",
            r"\binterpretation\s+of\s+any\s+ambiguity\s+shall\s+be\s+final\b"
        ],
        concern="Confers exclusive power on the landlord to interpret ambiguities in its own favor and unilaterally replace unenforceable terms without tenant consent.",
        recommendation="Require ambiguities to be resolved under standard legal principles (contra proferentem) and require bilateral written consent for replacing severed terms.",
        what_to_check="Verify that contract interpretation is governed by objective legal standards rather than one party's sole discretion.",
        legal_context="Unilateral interpretation clauses violate the principle that ambiguities are construed against the drafter under Section 29 of the Indian Contract Act."
    ),
    TaxonomyItem(
        taxonomy_id="one_sided_contra_proferentem_exclusion",
        title="Exclusion of Contra Proferentem Interpretation Rule",
        dimension="ambiguity",
        severity="MEDIUM",
        base_score=30,
        patterns=[
            r"\bno\s+provision[^.;,\n]*shall\s+be\s+interpreted\s+against\s+(?:the\s+)?service\s+provider\b",
            r"\bregardless\s+of\s+ambiguity\s+or\s+the\s+circumstances\b",
            r"\bnot\s+be\s+interpreted\s+against\b"
        ],
        concern="Attempts to disclaim the established common law rule of interpretation, shielding the drafting party from ambiguities it created in the contract text.",
        recommendation="Excise one-sided interpretation clauses to ensure standard rules of contractual interpretation apply equally to both parties.",
        what_to_check="Confirm neither party is granted unilateral interpretive immunity for ambiguous provisions.",
        legal_context="Ambiguities in standard form contracts are construed contra proferentem against the drafter under Indian common law doctrine."
    ),

    # ── 5. Temporal Consistency ──
    TaxonomyItem(
        taxonomy_id="non_binding_timeline_unilateral_penalty",
        title="Non-Binding Project Timeline & Discretionary Delay Penalties",
        dimension="temporal_consistency",
        severity="MEDIUM",
        base_score=35,
        patterns=[
            r"\bcompletion\s+date\s+is\s+indicative\s+only\b",
            r"\bshall\s+not\s+create\s+any\s+binding\s+obligation\b",
            r"\bdecided\s+by\s+(?:the\s+)?client\s+after\s+the\s+delay\s+occurs\b",
            r"\bpenalties\s+for\s+delays?[^.;,\n]*after\s+the\s+delay\s+occurs\b",
            r"\bindicative\s+only\b"
        ],
        concern="Completion timelines are declared non-binding on the vendor, while delay penalties are left to be determined arbitrarily after the fact.",
        recommendation="Establish binding delivery milestone schedules with reasonable grace periods and pre-agreed, capped liquidated damages.",
        what_to_check="Confirm delivery dates carry enforceable commitments and penalties are agreed upfront.",
        legal_context="Time is of the essence under Section 55 of the Indian Contract Act; open-ended timelines undermine commercial obligations."
    ),

    # ── 6. Missing Protections ──
    TaxonomyItem(
        taxonomy_id="dispute_arbitrator_bias",
        title="Unilateral Arbitrator Selection & Non-Appealable Process",
        dimension="missing_protections",
        severity="HIGH",
        base_score=40,
        patterns=[
            r"\barbitrator\s+selected\s+exclusively\s+by\s+(?:the\s+)?(?:service\s+provider|company|vendor)\b",
            r"\bclient\s+shall\s+have\s+no\s+right\s+to\s+challenge\s+the\s+decision\b",
            r"\bchange\s+the\s+dispute\s+resolution\s+procedure\s+at\s+any\s+time\s+without\s+informing\b",
            r"\bapplicable\s+procedural\s+rules,?\s+and\s+allocation\s+of\s+arbitration\s+costs\s+are\s+not\s+specified\b",
            r"\bselected\s+exclusively\s+by\s+(?:the\s+)?service\s+provider\b"
        ],
        concern="Counterparty retains sole discretion to select the arbitrator, prohibits legal challenge, and may unilaterally alter arbitration procedures.",
        recommendation="Provide for mutual appointment of an independent arbitrator under the Arbitration and Conciliation Act, 1996, or reference to an established arbitral institution.",
        what_to_check="Ensure arbitration clauses guarantee neutrality and bilateral consent in tribunal appointment.",
        legal_context="Unilateral arbitrator appointments by an interested party are legally invalid under Section 12(5) and the Seventh Schedule of the Arbitration and Conciliation Act, 1996."
    ),
    TaxonomyItem(
        taxonomy_id="warranty_disclaimer_paid_defects",
        title="Total Warranty Disclaimer & Chargeable Defect Rectification",
        dimension="missing_protections",
        severity="HIGH",
        base_score=40,
        patterns=[
            r"\bmakes\s+no\s+warranty\s+that\s+the\s+software\s+will\s+function\s+correctly\b",
            r"\bno\s+warranty\s+that\s+the\s+software\s+will\s+function\b",
            r"\bremain\s+free\s+from\s+defects\b",
            r"\ball\s+defects\s+reported[^.;,\n]*shall\s+be\s+chargeable\b",
            r"\bdoes\s+not\s+specify\s+any\s+minimum\s+support\s+period,?\s+response\s+time\b",
            r"\bprocedure\s+for\s+resolving\s+critical\s+failures\b"
        ],
        concern="Counterparty disclaims all software functionality and fitness warranties while charging additional unilateral rates for bug fixes.",
        recommendation="Incorporate an express 90-day defect liability warranty where bugs are rectified at no charge, with defined SLA support tiers.",
        what_to_check="Verify warranty terms cover deliverable functionality and provide free defect remediation for a reasonable warranty period.",
        legal_context="Total exclusion of merchantability and fitness in paid commercial development breaches implied warranty of reasonable skill and care."
    ),
    TaxonomyItem(
        taxonomy_id="post_dispute_jurisdiction_selection",
        title="Post-Dispute Unilateral Jurisdiction Designation",
        dimension="missing_protections",
        severity="HIGH",
        base_score=40,
        patterns=[
            r"\bselected\s+by\s+(?:the\s+)?service\s+provider\s+after\s+a\s+dispute\s+arises\b",
            r"\bchoose\s+a\s+different\s+jurisdiction\s+for\s+each\s+dispute\b",
            r"\bjurisdiction\s+to\s+be\s+selected[^.;,\n]*after\s+a\s+dispute\s+arises\b"
        ],
        concern="Allows counterparty to arbitrarily choose and alter court jurisdiction after a dispute has already arisen, enabling prejudicial forum shopping.",
        recommendation="Fix a specific, mutually agreed jurisdiction upfront in the contract where both parties maintain business operations.",
        what_to_check="Ensure court jurisdiction is determined and mutually agreed at the time of contract execution.",
        legal_context="Jurisdiction agreements must be certain and confer jurisdiction on courts possessing inherent competency under Section 20 of the Code of Civil Procedure, 1908."
    ),
    TaxonomyItem(
        taxonomy_id="missing_contract_execution_details",
        title="Missing Execution Details, Blank Addresses & Annexures",
        dimension="missing_protections",
        severity="MEDIUM",
        base_score=30,
        patterns=[
            r"\bdetails\s+have\s+intentionally\s+been\s+left\s+blank\b",
            r"\bintentionally\s+been\s+left\s+blank\b",
            r"\bnotice\s+addresses\s+and\s+contact\s+information\b",
            r"\bsignatures\s+of\s+both\s+parties\b",
            r"\bannexures\s+describing\s+the\s+deliverables\b"
        ],
        concern="Essential contract terms including registered addresses, notice contacts, deliverable annexures, and formal execution signatures are left blank.",
        recommendation="Populate all entity addresses, attach deliverable schedules, and ensure bilateral execution by authorized signatories.",
        what_to_check="Verify all blank fields, annexures, and execution blocks are completed prior to signing.",
        legal_context="Contracts lacking party identities or execution details face serious enforceability obstacles under Sections 10 and 65 of the Indian Contract Act."
    )
]

# Quick lookup by taxonomy_id
TAXONOMY_MAP: Dict[str, TaxonomyItem] = {item.taxonomy_id: item for item in TAXONOMY_REGISTRY}

# Protective / Mitigating Patterns (Reduce risk when legitimately present)
MITIGATION_PATTERNS = [
    (
        r"\bmutual\s+(?:written\s+)?(?:agreement|consent)\b|\bboth\s+parties\s+(?:agree|consent)\b",
        -20,
        "Mutual written consent requirement protects against arbitrary unilateral modifications",
        "mutual_consent"
    ),
    (
        r"\b(?:15|30|60|90)[\s-]days?\s+(?:prior\s+)?(?:written\s+)?notice\b",
        -20,
        "Advance written notice period provides reasonable operational transition time",
        "notice_period"
    ),
    (
        r"\bopportunity\s+to\s+cure\b|\bcure\s+period\b|\bremedy\s+the\s+breach\b",
        -15,
        "Cure period enables remediation of defaults before termination",
        "cure_period"
    ),
    (
        r"\bcap(?:ped)?\s+at\s+(?:the\s+total\s+fees|1x\s+fees|annual\s+contract\s+value)\b|\bliability\s+(?:is\s+)?capped\s+at\s+(?:the\s+)?total\s+fees\b",
        -20,
        "Bilateral commercial liability cap protects against unbounded financial exposure",
        "liability_cap"
    ),
    (
        r"\bmutual\s+indemn(?:ity|ification)\b|\beach\s+party\s+shall\s+indemnify\b",
        -15,
        "Mutual indemnity ensures reciprocal risk allocation between parties",
        "mutual_indemnity"
    ),
    (
        r"\bdirect\s+damages\s+only\b|\bexcluding\s+consequential\b|\bno\s+indirect\s+damages\b|\bexcludes?\s+(?:any\s+)?indirect\b",
        -15,
        "Exclusion of consequential/indirect damages bounds liability exposure",
        "indirect_exclusion"
    ),
    (
        r"\bwithin\s+(?:15|30|45|60)\s+days\s+of\s+receipt\b",
        -15,
        "Standard commercial prompt payment timeline ensures cash flow predictability",
        "standard_payment"
    )
]


def detect_clause_risks(clause_text: str, clause_type: str = "general") -> List[Dict[str, Any]]:
    """
    Evaluates clause text against the centralized legal taxonomy with:
    1. Contextual specificity (termination rules only match termination concepts, price escalation matches pricing, etc.)
    2. Overlap elimination (subsumes generic ambiguity when specific financial/termination risk matches)
    3. Multi-span extraction (finds all distinct non-overlapping offending sentences / phrases in the clause)
    Returns a list of distinct validated risk findings.
    """
    text_lower = clause_text.lower()
    findings = []
    claimed_spans: List[Tuple[int, int]] = []

    # Sort taxonomy by severity / base score descending to let specific & high-severity items match first
    sorted_taxonomy = sorted(TAXONOMY_REGISTRY, key=lambda x: x.base_score, reverse=True)

    for item in sorted_taxonomy:
        item_matches = []

        for pat in item.patterns:
            for m in re.finditer(pat, text_lower):
                s, e = m.start(), m.end()

                # Guard 1: Do not trigger generic ambiguity if clause already matched specific price/termination/liability risk in same span
                if item.taxonomy_id in ("unilateral_modification", "ambiguous_scope_acceptance", "one_sided_contra_proferentem_exclusion"):
                    if any(max(s, cs) < min(e, ce) for cs, ce in claimed_spans):
                        continue

                # Guard 2: Overlapping character spans subsumed by higher-priority rule
                if any(max(s, cs) < min(e, ce) for cs, ce in claimed_spans):
                    continue

                # Guard 3: Contextual guard: do not classify a termination clause as unilateral modification
                if item.taxonomy_id == "unilateral_modification":
                    sent_start = max(0, text_lower.rfind(".", 0, s) + 1)
                    sent_end = text_lower.find(".", e)
                    sent_end = len(text_lower) if sent_end == -1 else sent_end
                    sentence_text = text_lower[sent_start:sent_end]
                    if "terminate" in sentence_text or "termination" in sentence_text:
                        continue

                # Record claimed character coordinates
                claimed_spans.append((s, e))

                # Extract supporting sentence / exact context
                sent_start = max(0, text_lower.rfind(".", 0, s) + 1)
                sent_end = text_lower.find(".", e)
                sent_end = len(clause_text) if sent_end == -1 else sent_end + 1
                snippet = clause_text[sent_start:sent_end].strip()
                if len(snippet) < 15:
                    snippet = clause_text[max(0, s - 20):min(len(clause_text), e + 40)].strip()

                matched_phrase = clause_text[s:e].strip()
                item_matches.append({
                    "evidence_text": snippet,
                    "matched_phrase": matched_phrase,
                    "span_start": s,
                    "span_end": e
                })

        if item_matches:
            # Combine distinct matched phrases and sentences for this taxonomy item
            all_snippets = list(dict.fromkeys(m["evidence_text"] for m in item_matches))
            primary_evidence = all_snippets[0]
            primary_phrase = item_matches[0]["matched_phrase"]
            all_phrases = [m["matched_phrase"] for m in item_matches]

            findings.append({
                "taxonomy_id": item.taxonomy_id,
                "title": item.title,
                "dimension": item.dimension,
                "severity": item.severity,
                "score_impact": item.base_score,
                "concern": item.concern,
                "recommendation": item.recommendation,
                "what_to_check": item.what_to_check,
                "legal_context": item.legal_context,
                "evidence_text": primary_evidence,
                "matched_phrase": primary_phrase,
                "all_matched_phrases": all_phrases,
                "span_start": item_matches[0]["span_start"],
                "span_end": item_matches[0]["span_end"],
                "all_spans": [(m["span_start"], m["span_end"]) for m in item_matches]
            })

    return findings


def detect_clause_mitigations(clause_text: str) -> List[Tuple[str, int, str]]:
    """
    Detects legitimate protective terms that reduce risk score.
    Includes safeguards to ensure extreme exclusions (e.g. zero liability) are not treated as mitigations.
    """
    text_lower = clause_text.lower()
    mitigations = []
    claimed_spans: List[Tuple[int, int]] = []

    for pat, delta, reason, mit_id in MITIGATION_PATTERNS:
        # Safeguard: Do not apply liability cap mitigation if liability is stated to be zero or disclaims direct loss
        if mit_id == "liability_cap":
            if "zero" in text_lower or "excludes liability for direct" in text_lower or "no liability" in text_lower or "shall not be liable for any direct" in text_lower:
                continue

        for m in re.finditer(pat, text_lower):
            s, e = m.start(), m.end()
            if any(max(s, cs) < min(e, ce) for cs, ce in claimed_spans):
                continue
            claimed_spans.append((s, e))
            mitigations.append((pat, delta, reason))
            break

    return mitigations
