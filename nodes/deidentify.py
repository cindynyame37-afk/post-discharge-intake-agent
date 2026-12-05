"""ATOMIC PROTOCOL: Microsoft Presidio, used only when a transcript leaves the care team (audit log).

Input: str. Output: the same text with identifiers replaced by tags such as <PERSON>."""



_analyzer = None


def deidentify(text):
    global _analyzer
    import logging
    logging.getLogger("presidio-analyzer").setLevel(logging.ERROR)  # hide setup chatter
    from presidio_analyzer import AnalyzerEngine
    from presidio_analyzer.nlp_engine import NlpEngineProvider
    from presidio_anonymizer import AnonymizerEngine
    if _analyzer is None:
        nlp_engine = NlpEngineProvider(nlp_configuration={
            "nlp_engine_name": "spacy",
            "models": [{"lang_code": "en", "model_name": "en_core_web_sm"}],
        }).create_engine()
        _analyzer = AnalyzerEngine(nlp_engine=nlp_engine)
    results = _analyzer.analyze(text=text, language="en")
    return AnonymizerEngine().anonymize(text=text, analyzer_results=results).text
