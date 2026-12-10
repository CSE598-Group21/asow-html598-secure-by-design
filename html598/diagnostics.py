"""Registry of stable diagnostic codes (Decisions Q53, Q160-Q165).

Spec §10: "The parser and broker expose stable diagnostic codes, such as
E_UNKNOWN_TAG, E_LIMIT, and DENY_NO_GRANT. Tests and browser messages use the
same codes." docs/DIAGNOSTICS.md is generated from this module
(``python tools/gen_diagnostics.py``).

kinds: error (input or operation rejected), denial (a request the broker or
a rule refused), outcome (an informational result), report (converter
report entry). exposures: ui (status bar or browser error page), cli
(stderr of python -m html598), log (broker log and its stderr lines), page
(the message a page script receives from a host API error), report (the
converter's JSON report).
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class Code:
    kind: str
    components: tuple
    exposures: tuple
    description: str


PARSER = ("parser",)
_P = ("ui", "cli")


def _parser(description):
    return Code("error", PARSER, _P, description)


CODES = {
    # -- parser (§7, §10) --------------------------------------------------
    "E_SYNTAX": _parser("Grammar violation: mismatched or unclosed tags, content outside the root, "
                        "malformed tags, comments/DOCTYPE, BOM, invalid UTF-8, bare &."),
    "E_UNKNOWN_TAG": _parser("Element not in the §7 allowlist (spec code)."),
    "E_UNKNOWN_ATTR": _parser("Attribute not allowed on that element."),
    "E_DUPLICATE_ATTR": _parser("The same attribute twice on one element."),
    "E_DUPLICATE_ID": _parser("The same id on two elements."),
    "E_DUPLICATE_CAP": _parser("The same cap on two forms."),
    "E_ATTR_VALUE": _parser("Attribute value outside its rule (id/cap/name syntax, input or button "
                            "type including hidden inputs, image dimensions)."),
    "E_STYLE": _parser("style declaration outside the §7 property and value rules."),
    "E_NESTING": _parser("Content-model violation, void element with children, wrong "
                         "self-closing form."),
    "E_URL": Code("error", ("parser", "session"), _P,
                  "href/src or start URL not a fragment, bundle path, or canonical HTTPS URL."),
    "E_REFERENCE": _parser("label for or same-document fragment without a valid target."),
    "E_VERSION": _parser("Root version missing or not 5.98."),
    "E_LIMIT": Code("error", ("parser", "bundle", "broker", "http", "images", "script"),
                    ("ui", "cli", "log", "page"),
                    "A §10 limit was exceeded (spec code): document size, nodes, depth, "
                    "attributes, text update, script size, image payload, response body."),
    # -- policy installation (§6) ---------------------------------------------
    "E_POLICY_JSON": Code("error", ("policy",), ("cli",), "Policy is not strict UTF-8 JSON."),
    "E_POLICY_KEY": Code("error", ("policy",), ("cli",), "Unknown, duplicate, missing, or "
                         "conflicting policy key."),
    "E_POLICY_VALUE": Code("error", ("policy",), ("cli",), "Unsupported policy value or type."),
    "E_POLICY_DUPLICATE": Code("error", ("policy",), ("cli",), "Duplicate document entry, grant "
                               "ID, or two grants for one form."),
    "E_POLICY_CREDENTIALS": Code("error", ("policy",), ("cli",), "Cross-origin or bundle grant "
                                 "requesting credentials."),
    "E_POLICY_PATH": Code("error", ("policy",), ("cli",), "Bundle path invalid or outside the "
                          "bundle; bad bundle root."),
    "E_POLICY_LIMIT": Code("error", ("policy",), ("cli",), "Policy file over 1 MiB or nested "
                           "too deeply."),
    # -- broker: forms, images, navigation (§8, §9) -------------------------
    "DENY_NO_GRANT": Code("denial", ("broker",), ("ui", "log"),
                          "Form without an installed grant matching its cap (spec code)."),
    "DENY_FORM_BINDING": Code("denial", ("broker",), ("ui", "log"),
                              "Grant ID matches the cap but the grant's form ID does not."),
    "DENY_FIELDS": Code("denial", ("broker",), ("ui", "log"),
                        "Unnamed, duplicated, unlisted, or missing form field."),
    "DENY_ACTIVATION": Code("denial", ("broker",), ("ui", "log"),
                            "Submission without an unused user activation."),
    "DENY_CREDENTIALS": Code("denial", ("broker",), ("ui", "log"),
                             "Credential grant whose document and URL are not the same origin."),
    "DENY_NETWORK_DISABLED": Code("denial", ("broker",), ("ui", "log", "cli"),
                                  "Network request without --network."),
    "DENY_NOT_PUBLIC": Code("denial", ("http",), ("ui", "log"),
                            "Host does not resolve only to public IPv4 addresses."),
    "DENY_REDIRECT": Code("denial", ("broker",), ("ui", "log"), "3xx response; not followed."),
    "DENY_PATH": Code("denial", ("bundle", "session"), ("ui", "cli"),
                      "Bundle path outside the root, with a leading /, query, fragment, new "
                      "symlink, or not a regular file."),
    "DENY_EXTENSION": Code("denial", ("bundle",), ("ui",),
                           "Local navigation target is not a .h598 document."),
    "E_NOT_FOUND": Code("error", ("bundle",), ("ui",), "Bundle file does not exist."),
    "E_MEDIA_TYPE": Code("error", ("broker",), ("ui", "log"),
                         "Network document is not text/h598; shown with the conversion hint."),
    "E_HTTP_STATUS": Code("error", ("broker", "http"), ("ui", "log"),
                          "Unexpected HTTP status of the final response, or 101 Switching "
                          "Protocols (Q177)."),
    "E_HTTP_FRAMING": Code("error", ("http",), ("ui", "log"),
                           "Malformed response framing, unsupported encoding, header or chunk-line "
                           "cap exceeded."),
    "E_TIMEOUT": Code("error", ("http",), ("ui", "log"), "The 5-second request deadline passed."),
    "E_TRANSPORT": Code("error", ("http",), ("ui", "log"), "Connect, TLS, DNS, or I/O failure."),
    "IGNORED_IN_FLIGHT": Code("outcome", ("broker",), ("ui", "log"),
                              "Form activation ignored while a submission was in flight."),
    # -- scripts (§8, §12) -----------------------------------------------------
    "E_INTEGRITY": Code("error", ("script",), ("ui", "log", "cli"),
                        "Approved script missing, changed, or not strict UTF-8."),
    "E_SCRIPT": Code("error", ("script",), ("ui", "log"), "Uncaught exception during startup."),
    "E_CALLBACK": Code("error", ("script",), ("ui", "log"), "Uncaught exception in a callback."),
    "E_ENGINE_UNAVAILABLE": Code("error", ("script",), ("ui", "log"),
                                 "DukPy missing or its allowlist could not be established."),
    "E_ENGINE_UNSUPPORTED": Code("error", ("script",), ("ui", "log"),
                                 "The mock engine refused a script that is not the counter."),
    "E_HOST_TARGET": Code("error", ("script",), ("page",),
                          "Host API call on an unknown ID or unsupported element."),
    "E_HOST_ARGUMENT": Code("error", ("script",), ("page",),
                            "Bad event name, callback, or text argument."),
    "DENY_PASSWORD": Code("denial", ("script",), ("page",), "ui.getValue on a password field."),
}

_REPORT = {
    "C_ATTRIBUTE_DROPPED": "Unsupported or invalid attribute dropped (counted per name).",
    "C_COLOR_NORMALIZED": "Named or rgb() color rewritten to #RRGGBB.",
    "C_CONTAINER_ADDED": "Container added so the native parent is valid.",
    "C_CONTROL_MAPPED": "Form control mapped to a button, text input, or text.",
    "C_DEPTH_FLATTENED": "Legacy nesting deeper than 56 flattened to text.",
    "C_DUPLICATE_ID": "Later duplicate ID removed.",
    "C_ELEMENT_MAPPED": "Element mapped to a native element.",
    "C_ELEMENT_UNWRAPPED": "Unsupported element unwrapped; text and descendants kept.",
    "C_EMBED_REPLACED": "Embed replaced by a visible placeholder.",
    "C_ENCODING": "Encoding actually used and its source.",
    "C_EVENT_ATTR_REMOVED": "Inline event attribute removed (name only).",
    "C_FALLBACK": "Fallback pass used.",
    "C_FORM_DESTINATION_REMOVED": "Legacy form action/method removed.",
    "C_HIDDEN_INPUT_REMOVED": "Hidden input removed.",
    "C_IMPORTANT_REMOVED": "!important stripped from the winning declaration.",
    "C_INPUT_TRUNCATED": "Input over 4 MiB; first 4,194,304 bytes converted.",
    "C_OUTPUT_TRUNCATED": "Output or title truncated to the limits.",
    "C_PARSER_FALLBACK": "Standard-library parser used.",
    "C_REFERENCE_DROPPED": "Fragment or label reference without a target dropped.",
    "C_SCRIPT_REMOVED": "Script element and its text removed.",
    "C_STYLESHEET_REMOVED": "Style block or stylesheet link removed.",
    "C_STYLE_DECLARATION_REMOVED": "Unsupported, malformed, or overridden declaration removed.",
    "C_TABLE_SPAN_REMOVED": "colspan/rowspan removed.",
    "C_URL_REMOVED": "URL stripped; label or alt kept.",
}
for _code, _desc in _REPORT.items():
    CODES[_code] = Code("report", ("converter",), ("report",), _desc)


def render_markdown():
    lines = ["# Diagnostic codes", "",
             "Generated from `html598/diagnostics.py` by `tools/gen_diagnostics.py`; do not edit. "
             "Spec §10: \"Tests and browser messages use the same codes.\" Browser messages have "
             "the form `CODE: browser-owned reason` (Q138).", "",
             "Exposures: **ui** status bar or browser error page; **cli** stderr of "
             "`python -m html598`; **log** broker log and its stderr lines; **page** the message "
             "a page script receives from a host API error; **report** the converter's JSON "
             "report.", ""]
    for title, kinds in (("Browser codes", ("error", "denial", "outcome")),
                         ("Converter report codes", ("report",))):
        lines += [f"## {title}", "", "| Code | Kind | Components | Exposed in | Meaning |",
                  "|---|---|---|---|---|"]
        for code in sorted(c for c, d in CODES.items() if d.kind in kinds):
            d = CODES[code]
            lines.append(f"| `{code}` | {d.kind} | {', '.join(d.components)} | "
                         f"{', '.join(d.exposures)} | {d.description} |")
        lines.append("")
    return "\n".join(lines)
