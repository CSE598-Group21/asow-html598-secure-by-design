# Diagnostic codes

Generated from `html598/diagnostics.py` by `tools/gen_diagnostics.py`; do not edit. Spec §10: "Tests and browser messages use the same codes." Browser messages have the form `CODE: browser-owned reason` (Q138).

Exposures: **ui** status bar or browser error page; **cli** stderr of `python -m html598`; **log** broker log and its stderr lines; **page** the message a page script receives from a host API error; **report** the converter's JSON report.

## Browser codes

| Code | Kind | Components | Exposed in | Meaning |
|---|---|---|---|---|
| `DENY_ACTIVATION` | denial | broker | ui, log | Submission without an unused user activation. |
| `DENY_CREDENTIALS` | denial | broker | ui, log | Credential grant whose document and URL are not the same origin. |
| `DENY_EXTENSION` | denial | bundle | ui | Local navigation target is not a .h598 document. |
| `DENY_FIELDS` | denial | broker | ui, log | Unnamed, duplicated, unlisted, or missing form field. |
| `DENY_FORM_BINDING` | denial | broker | ui, log | Grant ID matches the cap but the grant's form ID does not. |
| `DENY_NETWORK_DISABLED` | denial | broker | ui, log, cli | Network request without --network. |
| `DENY_NOT_PUBLIC` | denial | http | ui, log | Host does not resolve only to public IPv4 addresses. |
| `DENY_NO_GRANT` | denial | broker | ui, log | Form without an installed grant matching its cap (spec code). |
| `DENY_PASSWORD` | denial | script | page | ui.getValue on a password field. |
| `DENY_PATH` | denial | bundle, session | ui, cli | Bundle path outside the root, with a leading /, query, fragment, new symlink, or not a regular file. |
| `DENY_REDIRECT` | denial | broker | ui, log | 3xx response; not followed. |
| `E_ATTR_VALUE` | error | parser | ui, cli | Attribute value outside its rule (id/cap/name syntax, input or button type including hidden inputs, image dimensions). |
| `E_CALLBACK` | error | script | ui, log | Uncaught exception in a callback. |
| `E_DUPLICATE_ATTR` | error | parser | ui, cli | The same attribute twice on one element. |
| `E_DUPLICATE_CAP` | error | parser | ui, cli | The same cap on two forms. |
| `E_DUPLICATE_ID` | error | parser | ui, cli | The same id on two elements. |
| `E_ENGINE_UNAVAILABLE` | error | script | ui, log | DukPy missing or its allowlist could not be established. |
| `E_ENGINE_UNSUPPORTED` | error | script | ui, log | The mock engine refused a script that is not the counter. |
| `E_HOST_ARGUMENT` | error | script | page | Bad event name, callback, or text argument. |
| `E_HOST_TARGET` | error | script | page | Host API call on an unknown ID or unsupported element. |
| `E_HTTP_FRAMING` | error | http | ui, log | Malformed response framing, unsupported encoding, header or chunk-line cap exceeded. |
| `E_HTTP_STATUS` | error | broker, http | ui, log | Unexpected HTTP status of the final response, or 101 Switching Protocols (Q177). |
| `E_INTEGRITY` | error | script | ui, log, cli | Approved script missing, changed, or not strict UTF-8. |
| `E_LIMIT` | error | parser, bundle, broker, http, images, script | ui, cli, log, page | A §10 limit was exceeded (spec code): document size, nodes, depth, attributes, text update, script size, image payload, response body. |
| `E_MEDIA_TYPE` | error | broker | ui, log | Network document is not text/h598; shown with the conversion hint. |
| `E_NESTING` | error | parser | ui, cli | Content-model violation, void element with children, wrong self-closing form. |
| `E_NOT_FOUND` | error | bundle | ui | Bundle file does not exist. |
| `E_POLICY_CREDENTIALS` | error | policy | cli | Cross-origin or bundle grant requesting credentials. |
| `E_POLICY_DUPLICATE` | error | policy | cli | Duplicate document entry, grant ID, or two grants for one form. |
| `E_POLICY_JSON` | error | policy | cli | Policy is not strict UTF-8 JSON. |
| `E_POLICY_KEY` | error | policy | cli | Unknown, duplicate, missing, or conflicting policy key. |
| `E_POLICY_LIMIT` | error | policy | cli | Policy file over 1 MiB or nested too deeply. |
| `E_POLICY_PATH` | error | policy | cli | Bundle path invalid or outside the bundle; bad bundle root. |
| `E_POLICY_VALUE` | error | policy | cli | Unsupported policy value or type. |
| `E_REFERENCE` | error | parser | ui, cli | label for or same-document fragment without a valid target. |
| `E_SCRIPT` | error | script | ui, log | Uncaught exception during startup. |
| `E_STYLE` | error | parser | ui, cli | style declaration outside the §7 property and value rules. |
| `E_SYNTAX` | error | parser | ui, cli | Grammar violation: mismatched or unclosed tags, content outside the root, malformed tags, comments/DOCTYPE, BOM, invalid UTF-8, bare &. |
| `E_TIMEOUT` | error | http | ui, log | The 5-second request deadline passed. |
| `E_TRANSPORT` | error | http | ui, log | Connect, TLS, DNS, or I/O failure. |
| `E_UNKNOWN_ATTR` | error | parser | ui, cli | Attribute not allowed on that element. |
| `E_UNKNOWN_TAG` | error | parser | ui, cli | Element not in the §7 allowlist (spec code). |
| `E_URL` | error | parser, session | ui, cli | href/src or start URL not a fragment, bundle path, or canonical HTTPS URL. |
| `E_VERSION` | error | parser | ui, cli | Root version missing or not 5.98. |
| `IGNORED_IN_FLIGHT` | outcome | broker | ui, log | Form activation ignored while a submission was in flight. |

## Converter report codes

| Code | Kind | Components | Exposed in | Meaning |
|---|---|---|---|---|
| `C_ATTRIBUTE_DROPPED` | report | converter | report | Unsupported or invalid attribute dropped (counted per name). |
| `C_COLOR_NORMALIZED` | report | converter | report | Named or rgb() color rewritten to #RRGGBB. |
| `C_CONTAINER_ADDED` | report | converter | report | Container added so the native parent is valid. |
| `C_CONTROL_MAPPED` | report | converter | report | Form control mapped to a button, text input, or text. |
| `C_DEPTH_FLATTENED` | report | converter | report | Legacy nesting deeper than 56 flattened to text. |
| `C_DUPLICATE_ID` | report | converter | report | Later duplicate ID removed. |
| `C_ELEMENT_MAPPED` | report | converter | report | Element mapped to a native element. |
| `C_ELEMENT_UNWRAPPED` | report | converter | report | Unsupported element unwrapped; text and descendants kept. |
| `C_EMBED_REPLACED` | report | converter | report | Embed replaced by a visible placeholder. |
| `C_ENCODING` | report | converter | report | Encoding actually used and its source. |
| `C_EVENT_ATTR_REMOVED` | report | converter | report | Inline event attribute removed (name only). |
| `C_FALLBACK` | report | converter | report | Fallback pass used. |
| `C_FORM_DESTINATION_REMOVED` | report | converter | report | Legacy form action/method removed. |
| `C_HIDDEN_INPUT_REMOVED` | report | converter | report | Hidden input removed. |
| `C_IMPORTANT_REMOVED` | report | converter | report | !important stripped from the winning declaration. |
| `C_INPUT_TRUNCATED` | report | converter | report | Input over 4 MiB; first 4,194,304 bytes converted. |
| `C_OUTPUT_TRUNCATED` | report | converter | report | Output or title truncated to the limits. |
| `C_PARSER_FALLBACK` | report | converter | report | Standard-library parser used. |
| `C_REFERENCE_DROPPED` | report | converter | report | Fragment or label reference without a target dropped. |
| `C_SCRIPT_REMOVED` | report | converter | report | Script element and its text removed. |
| `C_STYLESHEET_REMOVED` | report | converter | report | Style block or stylesheet link removed. |
| `C_STYLE_DECLARATION_REMOVED` | report | converter | report | Unsupported, malformed, or overridden declaration removed. |
| `C_TABLE_SPAN_REMOVED` | report | converter | report | colspan/rowspan removed. |
| `C_URL_REMOVED` | report | converter | report | URL stripped; label or alt kept. |
