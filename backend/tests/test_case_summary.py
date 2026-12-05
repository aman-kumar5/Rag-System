from types import SimpleNamespace
import csv
import numpy as np

from app.generation.gemini_client import GeminiClient
from app.generation.gemini_provider import GeminiProvider
from app.ml.query_classifier import QueryClassifier
from app.retrieval.hybrid_retriever import (
    HybridRetriever,
    _case_chunk_matches_category,
    _core_law_csv_sections,
    extract_case_identity,
)
from app.retrieval.bm25_store import BM25Store
from app.api.routes_query import _category_guidance
from app.api.routes_query import _category_guidance
from app.ml.query_classifier import remove_already_stated_missing_facts
from app.generation.local_case_summary import summarize_judgment_locally


def test_get_case_text_joins_overlapping_chunks_in_order():
    retriever = HybridRetriever.__new__(HybridRetriever)

    class FakeChroma:
        def get_case_chunks(self, _case_name, _case_id=None):
            return [
                {"id": "SC_2025_1_0", "text": "Facts start. Common overlap.", "metadata": {}},
                {"id": "SC_2025_1_1", "text": "Common overlap. Holding follows.", "metadata": {}},
            ]

    retriever.chroma = FakeChroma()
    text, count, completeness = retriever.get_case_text("Example v State")

    assert text == "Facts start. Common overlap. Holding follows."
    assert count == 2
    assert completeness == "indexed_chunks_source_completeness_unknown"


def test_local_case_summary_fills_four_fields_with_source_passages():
    source = (
        "Brief facts of the case are that the appellant challenged the conviction after the incident. "
        "The prosecution relied on the testimony of PW 2 and the medical report. "
        "The Court held that the evidence did not establish the charge beyond reasonable doubt. "
        "Accordingly, the appeal is allowed and the conviction is set aside."
    )
    summary = summarize_judgment_locally(source)

    assert "Brief facts of the case" in summary["facts"]
    assert "PW 2" in summary["key_evidence"]
    assert "The Court held" in summary["holding"]
    assert "appeal is allowed" in summary["precedent_rule"]
    for field in ("facts", "key_evidence", "holding", "precedent_rule"):
        assert summary[field] in source


def test_local_case_summary_strips_context_wrapper_and_does_not_infer_empty_fields():
    summary = summarize_judgment_locally(
        "[Context: source metadata.] A document was filed in the matter."
    )
    assert summary["facts"] == ""
    assert summary["holding"] == ""
    assert summary["key_evidence"] == ""
    assert summary["precedent_rule"] == ""


def test_local_case_summary_starts_facts_at_the_judgment_facts_paragraph():
    source = (
        "2025 INSC 186 CIVIL APPEAL NO. 1 TABLE TIME TAKEN FOR DISPOSAL.\n"
        "The brief facts giving rise to this appeal are that a bus struck a motorcycle, "
        "causing the rider's death. The claimants sought compensation under the Motor Vehicles Act.\n"
        "ISSUES FOR CONSIDERATION\nWhether the compensation was calculated correctly."
    )
    summary = summarize_judgment_locally(source)
    assert summary["facts"].startswith("The brief facts giving rise to this appeal")
    assert "2025 INSC" not in summary["facts"]
    assert "ISSUES FOR CONSIDERATION" not in summary["facts"]


def test_case_summary_uses_structured_text_and_rejects_unmatched_quote(monkeypatch):
    client = GeminiClient()
    source_text = "The Court relied on the admitted record.\n16. The appeal is dismissed."
    payload = (
        '{"facts":"The appeal challenged the order.","legal_issues":"Whether the order was correct.",'
        '"arguments":"The appellant challenged the finding.","holding":"The Court relied on the admitted record.",'
        '"holding_evidence":"The Court relied on the admitted record.",'
        '"reasoning":"The Court relied on the admitted record.","key_evidence":"Admitted record.",'
        '"final_order_outcome":"Appeal dismissed","final_order_explanation":"The Court dismissed the appeal.",'
        '"final_order_evidence":"16. The appeal is dismissed.","final_order_locator":"para 16",'
        '"relevance":"Relevant to the issue.","precedent_rule":"","precedent_rule_evidence":"",'
        '"quotation":"This sentence is not in the source.","quote_locator":"para 4"}'
    )

    class FakeProvider:
        api_keys = ["test-key"]

        def generate(self, *_args, **_kwargs):
            return SimpleNamespace(text=payload)

    client.provider = FakeProvider()
    summary = client.summarize_case("Example v State", source_text)

    assert summary["holding"] == "The Court relied on the admitted record."
    assert summary["final_order_status"] == "source_excerpt_matched_local_text"
    assert summary["final_order"] == "The Court dismissed the appeal."
    assert summary["final_order_locator"] == "para 16"
    assert summary["quotation"] == ""
    assert summary["quote_locator"] == ""


def test_party_argument_or_lower_court_order_cannot_verify_final_disposition(monkeypatch):
    client = GeminiClient()
    source_text = (
        "The appellant submitted that the appeal should be allowed. "
        "The High Court dismissed the earlier appeal. "
        "The Supreme Court considered the record and reserved judgment."
    )
    payload = (
        '{"final_order_outcome":"Appeal allowed","final_order_explanation":"The appeal was allowed.",'
        '"final_order_evidence":"The appellant submitted that the appeal should be allowed.",'
        '"final_order_locator":"para 4"}'
    )

    class FakeProvider:
        api_keys = ["test-key"]

        def generate(self, *_args, **_kwargs):
            return SimpleNamespace(text=payload)

    client.provider = FakeProvider()
    summary = client.summarize_case("Example v State", source_text)

    assert summary["final_order_status"] == "unable_to_verify"
    assert summary["final_order_outcome"] == ""
    assert summary["final_order_evidence"] == ""


def test_negated_outcome_language_does_not_verify_the_positive_disposition(monkeypatch):
    client = GeminiClient()
    source_text = "The Court considered the record.\n16. We cannot say that the appeal is dismissed."
    payload = (
        '{"final_order_outcome":"Appeal dismissed","final_order_explanation":"The appeal was dismissed.",'
        '"final_order_evidence":"16. We cannot say that the appeal is dismissed."}'
    )

    class FakeProvider:
        api_keys = ["test-key"]

        def generate(self, *_args, **_kwargs):
            return SimpleNamespace(text=payload)

    client.provider = FakeProvider()
    summary = client.summarize_case("Example v State", source_text)
    assert summary["final_order_status"] == "unable_to_verify"
    assert summary["final_order_outcome"] == ""


def test_supreme_court_disposition_overrides_party_request(monkeypatch):
    client = GeminiClient()
    source_text = (
        "The appellant requested that the appeal be allowed. The High Court had earlier altered the conviction. "
        "The Supreme Court considered the record.\n16. The appeal is dismissed."
    )
    payload = (
        '{"final_order_outcome":"Appeal dismissed","final_order_explanation":"The Supreme Court dismissed the State appeal.",'
        '"final_order_evidence":"16. The appeal is dismissed.","final_order_locator":"para 16"}'
    )

    class FakeProvider:
        api_keys = ["test-key"]

        def generate(self, *_args, **_kwargs):
            return SimpleNamespace(text=payload)

    client.provider = FakeProvider()
    summary = client.summarize_case("Example v State", source_text)
    assert summary["final_order_outcome"] == "Appeal dismissed"
    assert summary["final_order_status"] == "source_excerpt_matched_local_text"


def test_multiple_holdings_remain_separate_and_require_evidence(monkeypatch):
    client = GeminiClient()
    source_text = "The first issue concerns liability. The Court held the State liable. The second issue concerns relief. The Court denied relief."
    payload = (
        '{"judicial_holdings":['
        '{"legal_issue":"Liability","conclusion":"The State is liable.","supporting_excerpt":"The Court held the State liable."},'
        '{"legal_issue":"Relief","conclusion":"Relief is denied.","supporting_excerpt":"The Court denied relief."},'
        '{"legal_issue":"Costs","conclusion":"Costs are awarded.","supporting_excerpt":"No such sentence exists."}'
        ']}'
    )

    class FakeProvider:
        api_keys = ["test-key"]

        def generate(self, *_args, **_kwargs):
            return SimpleNamespace(text=payload)

    client.provider = FakeProvider()
    summary = client.summarize_case("Example v State", source_text)
    assert [item["legal_issue"] for item in summary["judicial_holdings"]] == ["Liability", "Relief"]


def test_incomplete_judgment_does_not_receive_a_fabricated_verdict(monkeypatch):
    client = GeminiClient()
    source_text = "Facts and submissions are recorded. The judgment ends before its final order."
    payload = (
        '{"final_order_outcome":"Appeal dismissed","final_order_explanation":"The appeal was dismissed.",'
        '"final_order_evidence":"The appeal is dismissed.","final_order_locator":"para 9"}'
    )

    class FakeProvider:
        api_keys = ["test-key"]

        def generate(self, *_args, **_kwargs):
            return SimpleNamespace(text=payload)

    client.provider = FakeProvider()
    summary = client.summarize_case("Example v State", source_text)

    assert summary["final_order_status"] == "unable_to_verify"
    assert summary.get("final_order", "") == ""


def test_unsupported_precedent_rule_is_removed(monkeypatch):
    client = GeminiClient()
    source_text = "The appeal is dismissed on the evidence before the Court."
    payload = '{"precedent_rule":"All similar claims must be dismissed.","precedent_rule_evidence":"This made-up rule is absent."}'

    class FakeProvider:
        api_keys = ["test-key"]

        def generate(self, *_args, **_kwargs):
            return SimpleNamespace(text=payload)

    client.provider = FakeProvider()
    summary = client.summarize_case("Example v State", source_text)
    assert summary["precedent_rule"] == ""
    assert summary["precedent_rule_evidence"] == ""


def test_malformed_summary_json_fails_gracefully(monkeypatch):
    client = GeminiClient()

    class FakeProvider:
        api_keys = ["test-key"]

        def generate(self, *_args, **_kwargs):
            return SimpleNamespace(text="{not valid JSON")

    client.provider = FakeProvider()
    assert client.summarize_case("Example v State", "Judgment text.") is None


def test_local_document_identity_extracts_supported_fields():
    text = (
        "The State Of Madhya Pradesh vs Shyamlal on 20 March, 2025\n"
        "2025 INSC 377\nIN THE SUPREME COURT OF INDIA\n"
        "CRIMINAL APPEAL NO.1254 OF 2024"
    )
    identity = extract_case_identity(
        "The State Of Madhya Pradesh vs Shyamlal on 20 March, 2025", text
    )
    assert identity["identity_status"] == "local_document_title_matches_index"
    assert identity["decision_date"] == "20 March, 2025"
    assert identity["citation"] == "2025 INSC 377"
    assert identity["case_number"] == "CRIMINAL APPEAL NO.1254 OF 2024"


def test_local_document_identity_joins_title_wrapped_date():
    title = "Western Coal Fields Limited vs Manohar Govinda Fulzele on 17 February, 2025"
    text = (
        "Western Coal Fields Limited vs Manohar Govinda Fulzele on 17\n"
        "February, 2025\nAuthor: Sudhanshu Dhulia\n"
        "IN THE SUPREME COURT OF INDIA"
    )
    identity = extract_case_identity(title, text)
    assert identity["case_title"] == title
    assert identity["decision_date"] == "17 February, 2025"
    assert identity["identity_status"] == "local_document_title_matches_index"


def test_local_pdf_retrieval_includes_concluding_order():
    retriever = HybridRetriever.__new__(HybridRetriever)
    retriever.chroma = None
    text, page_count, completeness = retriever.get_case_text(
        "The State Of Madhya Pradesh vs Shyamlal on 20 March, 2025"
    )

    assert page_count == 7
    assert "16. The appeal is dismissed." in text
    assert completeness.startswith("full_local_pdf_text_extracted")


def test_successful_gemini_calls_alternate_configured_keys(monkeypatch):
    provider = GeminiProvider()
    provider.api_keys = ["key-one", "key-two"]
    provider._next_key_index = 0
    used_keys = []

    class FakeModels:
        def __init__(self, key):
            self.key = key

        def generate_content(self, **_kwargs):
            used_keys.append(self.key)
            return SimpleNamespace(text="OK")

    class FakeClient:
        def __init__(self, api_key, **_kwargs):
            http_options = _kwargs["http_options"]
            assert http_options.retry_options.attempts == 1
            assert http_options.timeout >= 10000
            self.models = FakeModels(api_key)

    monkeypatch.setattr("app.generation.gemini_provider.genai.Client", FakeClient)
    assert provider.generate("test").text == "OK"
    assert provider.generate("test").text == "OK"
    assert used_keys == ["key-one", "key-two"]


def test_gemini_503_uses_the_configured_fast_fallback_model(monkeypatch):
    provider = GeminiProvider()
    provider.api_keys = ["test-key"]
    provider.model_name = "gemini-3.8-flash"
    provider.fallback_model_name = "gemini-3.5-flash-lite"
    attempted_models = []

    class FakeAPIError(Exception):
        code = 503

    class FakeModels:
        def generate_content(self, model, **_kwargs):
            attempted_models.append(model)
            if model == "gemini-3.8-flash":
                raise FakeAPIError()
            return SimpleNamespace(text="Formatted draft")

    class FakeClient:
        def __init__(self, **_kwargs):
            self.models = FakeModels()

    monkeypatch.setattr("app.generation.gemini_provider.genai.Client", FakeClient)
    result = provider.generate("format-only draft")
    assert result.text == "Formatted draft"
    assert attempted_models == ["gemini-3.8-flash", "gemini-3.5-flash-lite"]


def test_classifier_keeps_reported_allegation_and_does_not_inflate_score(monkeypatch):
    classifier = QueryClassifier.__new__(QueryClassifier)
    classifier.model_path = "missing-model"
    class FakePipeline:
        classes_ = np.array(["traffic_offence_driving", "road_accident_negligence"])
        def predict_proba(self, _queries):
            return np.array([[0.08, 0.92]])
    classifier.pipeline = FakePipeline()
    monkeypatch.setattr(classifier, "load_model", lambda: None)
    result = classifier.predict_detail("A fatal car collision allegedly caused by reckless driving.")

    assert result["category"] == "road_accident_negligence"
    assert result["confidence"] == 0.92
    assert result["known_facts"] == ["User reports: A fatal car collision allegedly caused by reckless driving."]


def test_fatal_injury_and_bare_hit_do_not_override_weapon_assault_as_road_accident(monkeypatch):
    classifier = QueryClassifier.__new__(QueryClassifier)
    classifier.model_path = "missing-model"

    class FakePipeline:
        classes_ = np.array(["road_accident_negligence", "violent_criminal_assault"])
        def predict_proba(self, _queries):
            return np.array([[0.66, 0.34]])

    classifier.pipeline = FakePipeline()
    monkeypatch.setattr(classifier, "load_model", lambda: None)
    result = classifier.predict_detail(
        "someone hit me with a iron rod in an argument and i got fatal injury now i want to file a police complaint against him what to do"
    )

    assert result["category"] == "violent_criminal_assault"
    assert result["confidence"] == 0.66


def test_fatal_vehicle_collision_still_classifies_as_road_accident(monkeypatch):
    classifier = QueryClassifier.__new__(QueryClassifier)
    classifier.model_path = "missing-model"

    class FakePipeline:
        classes_ = np.array(["violent_criminal_assault", "road_accident_negligence"])
        def predict_proba(self, _queries):
            return np.array([[0.20, 0.70]])

    classifier.pipeline = FakePipeline()
    monkeypatch.setattr(classifier, "load_model", lambda: None)
    result = classifier.predict_detail("A fatal car collision killed a pedestrian on the highway")

    assert result["category"] == "road_accident_negligence"


def test_explicit_kidnapping_routes_away_from_self_defence(monkeypatch):
    classifier = QueryClassifier.__new__(QueryClassifier)
    classifier.model_path = "missing-model"
    class FakePipeline:
        classes_ = np.array(["self_defence_private_defence", "violent_criminal_assault"])
        def predict_proba(self, _queries):
            return np.array([[0.40, 0.35]])
    classifier.pipeline = FakePipeline()
    monkeypatch.setattr(classifier, "load_model", lambda: None)
    result = classifier.predict_detail("My son got kidnapped")
    assert result["category"] == "kidnapping_abduction"
    assert result["confidence"] == 0.40
    assert result["needs_clarification"] is True


def test_low_confidence_never_uses_the_predicted_category_action_template():
    steps, evidence = _category_guidance("self_defence_private_defence", 0.40)
    assert all("self-defen" not in step.lower() for step in steps)
    assert "clarify" in steps[0].lower()
    assert evidence == ["Preserve relevant messages, records, and documents in their original form."]


def test_classifier_fallback_is_unknown_instead_of_assault(monkeypatch):
    classifier = QueryClassifier.__new__(QueryClassifier)
    classifier.model_path = "missing-model"
    classifier.pipeline = None
    monkeypatch.setattr(classifier, "load_model", lambda: None)

    result = classifier.predict_detail("I need general information about a legal question.")
    assert result["category"] == "unknown_insufficient_info"


def test_low_probability_classifier_guess_becomes_unknown_without_inflating_score(monkeypatch):
    classifier = QueryClassifier.__new__(QueryClassifier)
    classifier.model_path = "missing-model"

    class FakePipeline:
        classes_ = np.array(["contract_civil_dispute", "violent_criminal_assault"])

        def predict_proba(self, _queries):
            return np.array([[0.3813, 0.20]])

    classifier.pipeline = FakePipeline()
    monkeypatch.setattr(classifier, "load_model", lambda: None)
    result = classifier.predict_detail("Something illegal happened")
    assert result["category"] == "unknown_insufficient_info"
    assert result["confidence"] == 0.3813


def test_vague_query_does_not_keep_a_low_score_contract_guess(monkeypatch):
    classifier = QueryClassifier.__new__(QueryClassifier)
    classifier.model_path = "missing-model"

    class FakePipeline:
        classes_ = np.array(["contract_civil_dispute", "theft_robbery_property"])

        def predict_proba(self, _queries):
            return np.array([[0.4804, 0.20]])

    classifier.pipeline = FakePipeline()
    monkeypatch.setattr(classifier, "load_model", lambda: None)
    result = classifier.predict_detail("Something illegal happened")
    assert result["category"] == "unknown_insufficient_info"
    assert result["confidence"] == 0.4804


def test_explicit_theft_query_keeps_the_classifier_category_for_retrieval(monkeypatch):
    classifier = QueryClassifier.__new__(QueryClassifier)
    classifier.model_path = "missing-model"

    class FakePipeline:
        classes_ = np.array(["theft_robbery_property", "contract_civil_dispute"])

        def predict_proba(self, _queries):
            return np.array([[0.4982, 0.30]])

    classifier.pipeline = FakePipeline()
    monkeypatch.setattr(classifier, "load_model", lambda: None)
    result = classifier.predict_detail("someone stole my jewellery")
    assert result["category"] == "theft_robbery_property"
    assert result["confidence"] == 0.4982


def test_no_gemini_fallback_uses_retrieved_statutory_text_without_unavailable_banner():
    client = GeminiClient()
    answer = client._generate_fallback_response(
        "Fatal car collision on highway caused by reckless and negligent driver",
        "road_accident_negligence",
        [
            {"source_type": "bns_section", "text": "Section 106 exact corpus wording.", "metadata": {"section_number": "106", "section_title": "Causing death by negligence", "act": "BNS 2023"}},
            {"source_type": "bns_section", "text": "Section 281 exact corpus wording.", "metadata": {"section_number": "281", "section_title": "Rash driving or riding on a public way", "act": "BNS 2023"}},
            {"source_type": "bns_section", "metadata": {"section_number": "286", "section_title": "Negligent conduct with respect to poisonous substance", "act": "BNS 2023"}},
        ],
    )
    assert "Section 106, BNS 2023" in answer
    assert "Section 281, BNS 2023" in answer
    assert "Section 106 exact corpus wording." in answer
    assert "Section 286" not in answer
    assert "Gemini is unavailable" not in answer
    assert "do not establish liability or prove that a provision applies" not in answer
    assert "How to Read This Result" not in answer
    assert "Supreme Court Judgment Candidates" not in answer


def test_road_accident_core_sections_use_query_facts():
    assert _core_law_csv_sections("road_accident_negligence", "fatal collision") == {"106", "281"}
    assert _core_law_csv_sections("road_accident_negligence", "minor collision with injury") == {"281"}
    assert _core_law_csv_sections("violent_criminal_assault", "fatal collision") == set()


def test_assault_core_sections_do_not_infer_homicide_or_threats_from_a_slap():
    sections = _core_law_csv_sections(
        "violent_criminal_assault",
        "I slapped my friend in an argument and he filed an FIR against me",
    )
    assert sections == {"130", "131"}
    assert not {"101", "103", "109", "110", "115", "117", "351"} & sections


def test_assault_sections_require_the_stated_injury_or_threat_facts():
    sections = _core_law_csv_sections(
        "violent_criminal_assault",
        "I slapped my friend, caused a fracture, and threatened to kill him",
    )
    assert {"130", "131", "115", "117", "351"}.issubset(sections)
    assert "109" not in sections


def test_private_defence_core_sections_distinguish_body_from_property():
    body = _core_law_csv_sections(
        "self_defence_private_defence", "I killed someone in self defence after he attacked me with a weapon"
    )
    assert {"34", "35", "37", "38", "40"}.issubset(body)
    assert "41" not in body

    property_case = _core_law_csv_sections(
        "self_defence_private_defence", "I used force to defend my property from a robbery"
    )
    assert {"34", "35", "37", "41", "43"}.issubset(property_case)
    assert "38" not in property_case


def test_unrelated_judgments_are_not_default_candidates_for_unknown_or_contract():
    assert not _case_chunk_matches_category(None, "A Supreme Court judgment about an unrelated matter")
    assert not _case_chunk_matches_category("contract_civil_dispute", "A criminal assault case")
    assert _case_chunk_matches_category("contract_civil_dispute", "A contract dispute over unpaid invoices")


def test_self_defence_guidance_does_not_assume_legal_defence_is_established():
    steps, evidence = _category_guidance("self_defence_private_defence", 0.90)
    text = " ".join(steps + evidence).lower()
    assert "establish that your actions" not in text
    assert "proving who initiated" not in text
    assert "qualified criminal defence lawyer" in text


def test_clarifying_questions_follow_query_category():
    from app.api.routes_query import generate_clarifying_questions

    theft = generate_clarifying_questions("someone stole my jewellery", "theft_robbery_property")
    self_defence = generate_clarifying_questions("I killed someone in my self defence", "self_defence_private_defence")
    vague = generate_clarifying_questions("something illegal happened", "unknown_insufficient_info")
    assert any("force" in question.lower() for question in theft)
    assert any("danger" in question.lower() for question in self_defence)
    assert len(vague) == 1


def test_road_accident_judgment_candidates_need_a_traffic_or_accident_signal():
    assert _case_chunk_matches_category(
        "road_accident_negligence",
        "The motorcycle collided with a bus in a rash and negligent manner.",
    )
    assert not _case_chunk_matches_category(
        "road_accident_negligence",
        "The accused threatened passengers with knives and robbed their phones and cash.",
    )


def test_criminal_road_query_rejects_compensation_only_judgment():
    text = "A fatal motor vehicle accident claim before the MACT. The claimant sought compensation from the insurer using the multiplier method."
    assert not _case_chunk_matches_category("road_accident_negligence", text, "fatal car collision")
    assert not _case_chunk_matches_category(
        "road_accident_negligence", text, "fatal car collision under BNS Section 106; police registered an FIR"
    )
    assert _case_chunk_matches_category(
        "road_accident_negligence", text, "I need insurance compensation after a fatal car accident"
    )


def test_law_csv_exact_section_lookup_preserves_full_text():
    store = BM25Store.__new__(BM25Store)
    store.corpus_docs = ["Full Section 106 statutory wording", "Section 281 wording"]
    store.corpus_metadatas = [
        {"section_number": "106", "act": "BNS 2023", "source_type": "bns_section"},
        {"section_number": "281", "act": "BNS 2023", "source_type": "bns_section"},
    ]
    records = store.get_sections({"106"})
    assert len(records) == 1
    assert records[0]["text"] == "Full Section 106 statutory wording"
    assert records[0]["metadata"]["act"] == "BNS 2023"


def test_law_csv_exact_section_lookup_filters_duplicate_section_numbers_by_act():
    store = BM25Store.__new__(BM25Store)
    store.corpus_docs = ["BNS negligence", "BNSS seizure", "BSA burden"]
    store.corpus_metadatas = [
        {"section_number": "106", "act": "BNS 2023", "source_type": "bns_section"},
        {"section_number": "106", "act": "BNSS 2023", "source_type": "bnss_section"},
        {"section_number": "106", "act": "BSA 2023", "source_type": "bsa_section"},
    ]
    records = store.get_sections({"106"}, act="BNS 2023")
    assert [(record["metadata"]["act"], record["text"]) for record in records] == [
        ("BNS 2023", "BNS negligence")
    ]


def test_uncertain_classifier_searches_all_law_csv_acts_and_avoids_keyword_only_hit(tmp_path):
    corpus_path = tmp_path / "law.csv"
    records = [
        {"section_number": "70", "section_title": "Gang rape", "act": "BNS 2023",
         "source_label": "Section 70, BNS 2023", "text": "Gang rape is punishable under this section."},
        {"section_number": "120", "section_title": "Presumption as to absence of consent in certain prosecution for rape",
         "act": "BSA 2023", "source_label": "Section 120, BSA 2023", "text": "In a prosecution for rape, absence of consent may be presumed."},
        {"section_number": "184", "section_title": "Medical examination of victim of rape",
         "act": "BNSS 2023", "source_label": "Section 184, BNSS 2023", "text": "The victim of rape shall be examined by a medical practitioner."},
        {"section_number": "313", "section_title": "Punishment for belonging to gang of robbers, etc",
         "act": "BNS 2023", "source_label": "Section 313, BNS 2023", "text": "Belonging to a gang of robbers is punishable."},
        {"section_number": "308", "section_title": "Evidence to be taken in presence of accused",
         "act": "BNSS 2023", "source_label": "Section 308, BNSS 2023", "text": "Evidence shall be taken in the presence of the accused."},
    ]
    with corpus_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["chunk_id", "data"])
        for index, record in enumerate(records):
            writer.writerow([index, repr(record)])

    store = BM25Store(str(corpus_path))

    class EmptyJudgmentIndex:
        embedding_func = None

        @staticmethod
        def query_sc_lexical(*_args, **_kwargs):
            return []

    retriever = HybridRetriever.__new__(HybridRetriever)
    retriever.chroma = EmptyJudgmentIndex()
    retriever._bm25 = store
    retriever._bm25_lock = None

    rape_results = retriever.retrieve(
        "my friend got gang raped what to do",
        category="unknown_insufficient_info",
        classification_confidence=0.50,
    )
    rape_sections = {(row["metadata"]["act"], row["metadata"]["section_number"]) for row in rape_results}
    assert rape_sections == {("BNS 2023", "70")}

    evidence_results = retriever.retrieve(
        "court must take evidence in presence of accused",
        category="unknown_insufficient_info",
        classification_confidence=0.50,
    )
    assert evidence_results[0]["metadata"]["act"] == "BNSS 2023"
    assert evidence_results[0]["metadata"]["section_number"] == "308"


def test_missing_facts_omits_fatality_and_vehicle_type_already_stated():
    missing = ["whether victim was hospitalized or deceased", "type of vehicles involved", "road and lighting conditions"]
    actual = remove_already_stated_missing_facts(
        "Fatal collision between a car and a truck on a highway",
        "road_accident_negligence",
        missing,
    )
    assert actual == ["road and lighting conditions"]
