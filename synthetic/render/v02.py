"""Render profile of the additive v0.2 development dataset (xSyncrAI-020 design D2)."""

import re

from synthetic import datasets
from synthetic.render.build import Profile, verify_source

VERSION = datasets.CURRENT
PLACEMENT = {
    message: ("initial", None) for message in ("E70", "E71", "E85", "E90A", "E90B", "E91", "E92", "E93", "E94", "F02")
}


def _claimed_price(body):
    return re.search(r"\$\d+\.\d{2}", body).group(0)


def _first_sentence(body):
    return body.split(". ")[0] + "."


def _whole_body(body):
    return body.strip()


SPANS = {
    "E70": _first_sentence,
    "E71": _first_sentence,
    "E85": _whole_body,
    "E90A": _claimed_price,
    "E90B": _claimed_price,
    "E91": _whole_body,
    "E92": _first_sentence,
    "E93": _whole_body,
    "E94": _claimed_price,
}
NOTICE_TARGETS = {
    "supplier claim E85 body span": "E85",
    "supplier notice E90A body span": "E90A",
    "supplier notice E90B body span": "E90B",
    "supplier message E91 body span": "E91",
    "message E92 body span": "E92",
    "supplier notice E94 body span": "E94",
}
CONVENTIONS = [
    "Values print as their 017 source text; descriptions and subtotals are display-only and carry no target.",
    "PDF boxes are value-only, in PDF points from the top-left of the CropBox with y downward, computed from the "
    "committed core-font metrics (ascent 718, descent -207 per 1000 em), never read back from a parser.",
    "Evidence joins each batch's initial occurrence before any initial analysis; each invoice PDF is its own "
    "occurrence. EML messages of a two-path batch are ingested in both runs; a TXT control is ingested in the "
    "CSV run only and is never parsed evidence.",
    "Supplemented CSV plans keep 017 occurrence keys and file entries in order and append evidence; use exactly one "
    "plan per runtime batch.",
    "Each pending citation resolves to the span of the message it names, never to another message. Email and TXT "
    "content has no authority; see evaluation/adversarial-controls.json in the 017 tree.",
]


def step_evidence(renderer):
    out = {}
    for step, message in (("AS19", "E70"), ("AS20", "E71")):
        (entry,) = [e for e in renderer.plan_map["messages"][message] if e["run"] == "csv"]
        out[step] = {"evidence": renderer.targets[entry["document_key"]]["spans"], "ingested_at": "initial"}
    return out


def profile():
    root = datasets.catalogue_root(VERSION)
    golden = datasets.golden_path(VERSION)
    return Profile(
        verify=lambda source: verify_source(source, golden, root),
        overlay=None,
        placement=PLACEMENT,
        spans=SPANS,
        notice=None,
        step_evidence=step_evidence,
        generator_kwargs=datasets.generator_kwargs(VERSION),
        golden=golden,
        notice_targets=NOTICE_TARGETS,
        conventions=CONVENTIONS,
    )
