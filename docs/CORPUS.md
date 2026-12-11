# Converter corpus results

Decision Q159: real-world pages that are openly licensed or public domain. Snapshots are saved locally in `realworld/` (git-ignored) by `tools/fetch_corpus.py`; this table is produced by `tools/run_corpus.py` from those saved copies. Each output was validated with the native parser and laid out headlessly (no images).

| # | Source | License | Input bytes | Parser | Valid + renders | Fallback | Encoding | Output bytes | Nodes | Draw commands | Truncated | Scripts removed | URLs removed | Stylesheets removed | Report entries | Seconds |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 01-wikipedia-html | https://en.wikipedia.org/wiki/HTML | CC BY-SA 4.0 | 806765 | html5lib | PASS | none | utf-8 | 384244 | 10000 | 14418 | yes | 5 | 40 | 21 | 512 | 0.58 |
| 01-wikipedia-html | https://en.wikipedia.org/wiki/HTML | CC BY-SA 4.0 | 806765 | stdlib | PASS | none | utf-8 | 384246 | 10000 | 14418 | yes | 5 | 40 | 21 | 513 | 0.45 |
| 02-wikipedia-browser | https://en.wikipedia.org/wiki/Web_browser | CC BY-SA 4.0 | 421822 | html5lib | PASS | none | utf-8 | 270246 | 6759 | 7287 | no | 5 | 50 | 13 | 478 | 0.34 |
| 02-wikipedia-browser | https://en.wikipedia.org/wiki/Web_browser | CC BY-SA 4.0 | 421822 | stdlib | PASS | none | utf-8 | 270248 | 6759 | 7287 | no | 5 | 50 | 13 | 479 | 0.26 |
| 03-wikipedia-csrf | https://en.wikipedia.org/wiki/Cross-site_request_forgery | CC BY-SA 4.0 | 206408 | html5lib | PASS | none | utf-8 | 137148 | 3312 | 4996 | no | 5 | 37 | 7 | 127 | 0.09 |
| 03-wikipedia-csrf | https://en.wikipedia.org/wiki/Cross-site_request_forgery | CC BY-SA 4.0 | 206408 | stdlib | PASS | none | utf-8 | 137150 | 3312 | 4996 | no | 5 | 37 | 7 | 128 | 0.10 |
| 04-wikipedia-http-status | https://en.wikipedia.org/wiki/List_of_HTTP_status_codes | CC BY-SA 4.0 | 418730 | html5lib | PASS | none | utf-8 | 248879 | 6193 | 8365 | no | 5 | 63 | 12 | 191 | 0.23 |
| 04-wikipedia-http-status | https://en.wikipedia.org/wiki/List_of_HTTP_status_codes | CC BY-SA 4.0 | 418730 | stdlib | PASS | none | utf-8 | 248881 | 6193 | 8365 | no | 5 | 63 | 12 | 192 | 0.19 |
| 05-wikipedia-de-html | https://de.wikipedia.org/wiki/Hypertext_Markup_Language | CC BY-SA 4.0 | 266492 | html5lib | PASS | none | utf-8 | 183660 | 5375 | 5157 | no | 5 | 26 | 8 | 269 | 0.20 |
| 05-wikipedia-de-html | https://de.wikipedia.org/wiki/Hypertext_Markup_Language | CC BY-SA 4.0 | 266492 | stdlib | PASS | none | utf-8 | 183662 | 5375 | 5157 | no | 5 | 26 | 8 | 270 | 0.15 |
| 06-wikipedia-ja-html | https://ja.wikipedia.org/wiki/HyperText_Markup_Language | CC BY-SA 4.0 | 388417 | html5lib | PASS | none | utf-8 | 240997 | 6548 | 4187 | no | 5 | 252 | 11 | 702 | 0.24 |
| 06-wikipedia-ja-html | https://ja.wikipedia.org/wiki/HyperText_Markup_Language | CC BY-SA 4.0 | 388417 | stdlib | PASS | none | utf-8 | 240999 | 6548 | 4187 | no | 5 | 252 | 11 | 703 | 0.19 |
| 07-wikibooks-html | https://en.wikibooks.org/wiki/HyperText_Markup_Language | CC BY-SA 4.0 | 83907 | html5lib | PASS | none | utf-8 | 58260 | 1456 | 968 | no | 6 | 10 | 4 | 91 | 0.03 |
| 07-wikibooks-html | https://en.wikibooks.org/wiki/HyperText_Markup_Language | CC BY-SA 4.0 | 83907 | stdlib | PASS | none | utf-8 | 58262 | 1456 | 968 | no | 6 | 10 | 4 | 92 | 0.03 |
| 08-wikivoyage-arizona | https://en.wikivoyage.org/wiki/Arizona | CC BY-SA 4.0 | 453643 | html5lib | PASS | none | utf-8 | 208400 | 7413 | 9285 | no | 6 | 27 | 10 | 3877 | 0.27 |
| 08-wikivoyage-arizona | https://en.wikivoyage.org/wiki/Arizona | CC BY-SA 4.0 | 453643 | stdlib | PASS | none | utf-8 | 208402 | 7413 | 9285 | no | 6 | 27 | 10 | 3878 | 0.20 |
| 09-wiktionary-browser | https://en.wiktionary.org/wiki/browser | CC BY-SA 4.0 | 177292 | html5lib | PASS | none | utf-8 | 144593 | 4458 | 2776 | no | 4 | 11 | 7 | 145 | 0.14 |
| 09-wiktionary-browser | https://en.wiktionary.org/wiki/browser | CC BY-SA 4.0 | 177292 | stdlib | PASS | none | utf-8 | 144595 | 4458 | 2776 | no | 4 | 11 | 7 | 146 | 0.11 |
| 10-wikinews-main | https://en.wikinews.org/wiki/Main_Page | CC BY 2.5 | 149746 | html5lib | PASS | none | utf-8 | 95986 | 2357 | 2532 | no | 6 | 31 | 3 | 115 | 0.08 |
| 10-wikinews-main | https://en.wikinews.org/wiki/Main_Page | CC BY 2.5 | 149746 | stdlib | PASS | none | utf-8 | 95988 | 2357 | 2532 | no | 6 | 31 | 3 | 116 | 0.05 |
| 11-pep-0008 | https://peps.python.org/pep-0008/ | Public domain (PEP copyright section) | 121592 | html5lib | PASS | none | utf-8 | 115709 | 5966 | 8316 | no | 6 | 2 | 5 | 39 | 0.10 |
| 11-pep-0008 | https://peps.python.org/pep-0008/ | Public domain (PEP copyright section) | 121592 | stdlib | PASS | none | utf-8 | 115596 | 5966 | 8320 | no | 6 | 2 | 5 | 37 | 0.09 |
| 12-pep-0020 | https://peps.python.org/pep-0020/ | Public domain (PEP copyright section) | 10656 | html5lib | PASS | none | utf-8 | 5613 | 236 | 218 | no | 6 | 1 | 5 | 33 | 0.00 |
| 12-pep-0020 | https://peps.python.org/pep-0020/ | Public domain (PEP copyright section) | 10656 | stdlib | PASS | none | utf-8 | 5500 | 236 | 222 | no | 6 | 1 | 5 | 31 | 0.00 |
| 13-sqlite-about | https://www.sqlite.org/about.html | Public domain (sqlite.org/copyright.html) | 9204 | html5lib | PASS | none | utf-8 | 7984 | 287 | 747 | no | 1 | 7 | 1 | 19 | 0.00 |
| 13-sqlite-about | https://www.sqlite.org/about.html | Public domain (sqlite.org/copyright.html) | 9204 | stdlib | PASS | none | utf-8 | 7985 | 287 | 747 | no | 1 | 7 | 1 | 20 | 0.00 |
| 14-sqlite-select | https://www.sqlite.org/lang_select.html | Public domain (sqlite.org/copyright.html) | 2035116 | html5lib | PASS | none | utf-8 | 104249 | 2906 | 9325 | no | 1 | 3 | 1 | 437 | 0.34 |
| 14-sqlite-select | https://www.sqlite.org/lang_select.html | Public domain (sqlite.org/copyright.html) | 2035116 | stdlib | PASS | none | utf-8 | 79969 | 2902 | 7434 | no | 1 | 3 | 1 | 572 | 0.13 |
| 15-gnu-free-sw | https://www.gnu.org/philosophy/free-sw.en.html | CC BY-ND 4.0 (verbatim copying permitted) | 51084 | html5lib | PASS | none | utf-8 | 41396 | 1192 | 4455 | no | 0 | 7 | 6 | 30 | 0.02 |
| 15-gnu-free-sw | https://www.gnu.org/philosophy/free-sw.en.html | CC BY-ND 4.0 (verbatim copying permitted) | 51084 | stdlib | PASS | none | utf-8 | 41398 | 1192 | 4455 | no | 0 | 7 | 6 | 31 | 0.01 |
| 16-gnu-gpl3 | https://www.gnu.org/licenses/gpl-3.0.html | Verbatim copying permitted | 50814 | html5lib | PASS | none | utf-8 | 45784 | 799 | 5982 | no | 0 | 2 | 6 | 21 | 0.01 |
| 16-gnu-gpl3 | https://www.gnu.org/licenses/gpl-3.0.html | Verbatim copying permitted | 50814 | stdlib | PASS | none | utf-8 | 45786 | 799 | 5982 | no | 0 | 2 | 6 | 22 | 0.01 |
| 17-rfc3986 | https://www.rfc-editor.org/rfc/rfc3986.html | IETF Trust (RFCs may be copied in full) | 171264 | html5lib | PASS | none | windows-1252 | 169812 | 2182 | 3489 | no | 0 | 205 | 0 | 207 | 0.06 |
| 17-rfc3986 | https://www.rfc-editor.org/rfc/rfc3986.html | IETF Trust (RFCs may be copied in full) | 171264 | stdlib | PASS | none | utf-8 | 169812 | 2182 | 3489 | no | 0 | 205 | 0 | 208 | 0.04 |
| 18-rfc6265 | https://www.rfc-editor.org/rfc/rfc6265.html | IETF Trust (RFCs may be copied in full) | 99335 | html5lib | PASS | none | windows-1252 | 98589 | 1444 | 2058 | no | 0 | 122 | 0 | 124 | 0.03 |
| 18-rfc6265 | https://www.rfc-editor.org/rfc/rfc6265.html | IETF Trust (RFCs may be copied in full) | 99335 | stdlib | PASS | none | utf-8 | 98589 | 1444 | 2058 | no | 0 | 122 | 0 | 125 | 0.02 |
| 19-w3c-doc-license | https://www.w3.org/copyright/document-license-2023/ | W3C Document License | 28081 | html5lib | PASS | none | utf-8 | 19898 | 650 | 1103 | no | 3 | 0 | 3 | 31 | 0.01 |
| 19-w3c-doc-license | https://www.w3.org/copyright/document-license-2023/ | W3C Document License | 28081 | stdlib | PASS | none | utf-8 | 19900 | 650 | 1103 | no | 3 | 0 | 3 | 32 | 0.01 |
| 20-cc-licenses | https://creativecommons.org/share-your-work/cclicenses/ | CC BY 4.0 | 57052 | html5lib | PASS | none | utf-8 | 22544 | 775 | 1429 | no | 8 | 3 | 7 | 44 | 0.01 |
| 20-cc-licenses | https://creativecommons.org/share-your-work/cclicenses/ | CC BY 4.0 | 57052 | stdlib | PASS | none | utf-8 | 22565 | 775 | 1437 | no | 8 | 3 | 7 | 45 | 0.01 |
| 21-mdn-form | https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/form | CC BY-SA 2.5 | 197410 | html5lib | PASS | none | utf-8 | 90766 | 2957 | 2595 | no | 7 | 0 | 18 | 84 | 0.09 |
| 21-mdn-form | https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/form | CC BY-SA 2.5 | 197410 | stdlib | PASS | none | utf-8 | 90847 | 2958 | 2608 | no | 7 | 0 | 18 | 79 | 0.07 |
| 22-mdn-set-cookie | https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie | CC BY-SA 2.5 | 235667 | html5lib | PASS | none | utf-8 | 127645 | 3780 | 4199 | no | 7 | 0 | 18 | 82 | 0.13 |
| 22-mdn-set-cookie | https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie | CC BY-SA 2.5 | 235667 | stdlib | PASS | none | utf-8 | 127726 | 3781 | 4212 | no | 7 | 0 | 18 | 77 | 0.11 |
| 23-osm-wiki | https://wiki.openstreetmap.org/wiki/Main_Page | CC BY-SA 2.0 | 77631 | html5lib | PASS | none | utf-8 | 60177 | 2107 | 1687 | no | 4 | 11 | 4 | 219 | 0.05 |
| 23-osm-wiki | https://wiki.openstreetmap.org/wiki/Main_Page | CC BY-SA 2.0 | 77631 | stdlib | PASS | none | utf-8 | 60179 | 2107 | 1687 | no | 4 | 11 | 4 | 220 | 0.04 |
| 24-python-html-parser | https://docs.python.org/3/library/html.parser.html | PSF License (docs.python.org/3/license.html) | 55264 | html5lib | PASS | none | utf-8 | 45963 | 2384 | 1986 | no | 13 | 33 | 6 | 81 | 0.04 |
| 24-python-html-parser | https://docs.python.org/3/library/html.parser.html | PSF License (docs.python.org/3/license.html) | 55264 | stdlib | PASS | none | utf-8 | 45961 | 2384 | 1990 | no | 13 | 33 | 6 | 81 | 0.03 |
| 25-python-urllib-parse | https://docs.python.org/3/library/urllib.parse.html | PSF License (docs.python.org/3/license.html) | 119754 | html5lib | PASS | none | utf-8 | 110433 | 4740 | 5106 | no | 13 | 71 | 6 | 119 | 0.09 |
| 25-python-urllib-parse | https://docs.python.org/3/library/urllib.parse.html | PSF License (docs.python.org/3/license.html) | 119754 | stdlib | PASS | none | utf-8 | 110431 | 4740 | 5110 | no | 13 | 71 | 6 | 119 | 0.08 |
