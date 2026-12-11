# Traceability matrix

Spec = HTML 5.98 Design Document v9.0. Status is from the last full run
(`.venv/bin/python -m unittest discover -v`, Stage 9: 635 tests, OK).

| Spec § | Requirement (quoted) | Test | Status |
|--------|----------------------|------|--------|
| §1, App. A | "Make the verified upstream checkout easy to reproduce using a submodule or pinned checkout." | test_stage1_upstream.PinnedUpstream.test_checkout_is_at_recorded_pin | PASS |
| §1 | "the upstream window and canvas as its desktop base" (Decision Q2: lab8.Browser, no dukpy) | test_stage1_upstream.PinnedUpstream.test_upstream_browser_loads_without_dukpy | PASS |
| §1 | "Chapter 10 of Web Browser Engineering" (lab10 imports Browser from lab8) | test_stage1_upstream.PinnedUpstream.test_chapter10_imports_browser_from_lab8 | PASS |
| App. A | "integration through --wbe-source" (Decision Q4) | test_stage1_upstream.PinnedUpstream.test_wbe_source_override | PASS |
| §7 | "A document is UTF-8 with a single <h598 version="5.98"> root and an optional title." | test_stage1_pipeline.MinimalNativePage.test_minimal_page_parses | PASS |
| §7 | "It decodes character references once ... Literal < and & use &lt; and &amp;" | test_stage1_pipeline.MinimalNativePage.test_entities_decoded_once | PASS |
| §7 | "Paired tags must match" | test_stage1_pipeline.MinimalNativePage.test_mismatched_end_tag_rejected | PASS |
| §7 | Grammar "Node = text \| start-tag, node*, matching-end-tag" | test_stage1_pipeline.MinimalNativePage.test_unclosed_element_rejected | PASS |
| §7 | Grammar "Document = optional-space, root-open, node*, root-close, optional-space" | test_stage1_pipeline.MinimalNativePage.test_content_outside_root_rejected | PASS |
| §10 | "return a validated tree or an error with a source location and reason" | test_stage1_pipeline.MinimalNativePage.test_parse_error_has_location_and_reason | PASS |
| §11 | "Layout turns the tree into drawing commands, which the tests inspect without opening a window." | test_stage1_pipeline.MinimalNativePage.test_minimal_page_headless_layout | PASS |
| §9 | "Its headless mode uses the same layout as the Tk painter." (--dump, Decision Q4/Q6) | test_stage1_pipeline.MinimalNativePage.test_dump_cli_prints_layout_commands | PASS |
| §11 | "The Tk painter uses those commands." | test_stage1_pipeline.TkPainterUsesSameCommands.test_painter_calls_map_one_to_one | PASS |
| §11 | Painter applies scrolling without relayout | test_stage1_pipeline.TkPainterUsesSameCommands.test_painter_applies_scroll_offset | PASS |
| §13, §9 | "extracts the title, unwraps html and body"; "produces .h598 bytes for the same parser used by native pages" (owner Stage 1 case) | test_stage1_pipeline.LegacyPageConvertsAndDisplays.test_legacy_heading_and_paragraph_displayed | PASS |
| §13 | Converter CLI writes a page that parses and dumps (CLI shape PROVISIONAL, Q55) | test_stage1_pipeline.LegacyPageConvertsAndDisplays.test_converter_cli_writes_parseable_page | PASS |
| §1, §11 | Real Tk: upstream window/canvas shows the layout commands (canvas items read back) | test_stage1_tk_window.RealTkWindow.test_upstream_window_canvas_shows_layout_commands | PASS |
| §1, §11 | Human sees the page in the Tk window (python -m tkinter; minimal.h598; converted ordinary_simple; suite 17 OK) | manual, owner-confirmed Stage 1 | PASS |

## Stage 2: strict parser (§7, §10)

| Spec § / decision | Requirement (quoted or decision) | Test | Status |
|---|---|---|---|
| Q11, §7 | §7 "A document is UTF-8"; Q11: BOM and invalid UTF-8 rejected. | test_parser.Encoding.test_utf8_text_accepted | PASS |
| Q11, §7 | §7 "A document is UTF-8"; Q11: BOM and invalid UTF-8 rejected. | test_parser.Encoding.test_bom_rejected | PASS |
| Q11, §7 | §7 "A document is UTF-8"; Q11: BOM and invalid UTF-8 rejected. | test_parser.Encoding.test_invalid_utf8_rejected | PASS |
| Q11 | Q11: CRLF becomes LF. | test_parser.Encoding.test_crlf_becomes_lf | PASS |
| Q11, Q62 | Q11/Q62: a lone CR is also normalized to LF. | test_parser.Encoding.test_lone_cr_becomes_lf | PASS |
| §7 | §7 table: h598 "version, title"; "One root. version must be 5.98." | test_parser.Root.test_root_with_title | PASS |
| Q8, §7 | §7 table: h598 "version, title"; "One root. version must be 5.98." Q8 | test_parser.Root.test_version_required | PASS |
| §7 | §7 table: h598 "version, title"; "One root. version must be 5.98." §7 "rejects ... unsupported versions" | test_parser.Root.test_unsupported_version | PASS |
| §7 | §7 "The shared attributes apply to each non-root element." | test_parser.Root.test_shared_attributes_not_allowed_on_root | PASS |
| §7 | §7 "The shared attributes apply to each non-root element." §7 grammar root-open ... root-close | test_parser.Root.test_root_must_not_self_close | PASS |
| §7 | §7 "The shared attributes apply to each non-root element." §7 "One root." | test_parser.Root.test_nested_root_rejected | PASS |
| §10, §7 | §7 "Element and attribute names use lowercase ASCII." §10 "accepts only exact tag names on the allowlist. It rejects invalid names without repairing them." | test_parser.Grammar.test_uppercase_tag_rejected | PASS |
| §10, §7 | §7 "Element and attribute names use lowercase ASCII." §10 "accepts only exact tag names on the allowlist. It rejects invalid names without repairing them." | test_parser.Grammar.test_uppercase_attribute_rejected | PASS |
| §7 | §7 "Attribute values use double quotes." | test_parser.Grammar.test_attribute_quoting | PASS |
| Q9 | Q9: whitespace between attributes and before "/>", none around "=". | test_parser.Grammar.test_tag_whitespace | PASS |
| Q10 | Q10: comments and DOCTYPE rejected. | test_parser.Grammar.test_comments_doctype_rejected | PASS |
| §7 | §7 "Paired tags must match". | test_parser.Grammar.test_end_tag_must_match | PASS |
| Q12, §7 | §7 "decodes character references once as text or attribute data. Literal < and & use &lt; and &amp;, and attribute delimiters use &quot; inside values." Q12: exactly these three; bare & is an error; literal > is allowed in text. | test_parser.CharacterReferences.test_three_references_in_text | PASS |
| Q12, §7 | §7 "decodes character references once as text or attribute data. Literal < and & use &lt; and &amp;, and attribute delimiters use &quot; inside values." Q12: exactly these three; bare & is an error; literal > is allowed in text. | test_parser.CharacterReferences.test_three_references_in_attributes | PASS |
| Q12, §7 | §7 "decodes character references once as text or attribute data. Literal < and & use &lt; and &amp;, and attribute delimiters use &quot; inside values." Q12: exactly these three; bare & is an error; literal > is allowed in text. | test_parser.CharacterReferences.test_decoded_once | PASS |
| Q12, §7 | §7 "decodes character references once as text or attribute data. Literal < and & use &lt; and &amp;, and attribute delimiters use &quot; inside values." Q12: exactly these three; bare & is an error; literal > is allowed in text. | test_parser.CharacterReferences.test_other_references_rejected | PASS |
| Q12, §7 | §7 "decodes character references once as text or attribute data. Literal < and & use &lt; and &amp;, and attribute delimiters use &quot; inside values." Q12: exactly these three; bare & is an error; literal > is allowed in text. | test_parser.CharacterReferences.test_bare_ampersand_rejected | PASS |
| Q12, §7 | §7 "decodes character references once as text or attribute data. Literal < and & use &lt; and &amp;, and attribute delimiters use &quot; inside values." Q12: exactly these three; bare & is an error; literal > is allowed in text. | test_parser.CharacterReferences.test_raw_less_than_in_attribute_rejected | PASS |
| Q12, §7 | §7 "decodes character references once as text or attribute data. Literal < and & use &lt; and &amp;, and attribute delimiters use &quot; inside values." Q12: exactly these three; bare & is an error; literal > is allowed in text. | test_parser.CharacterReferences.test_decoded_text_is_not_markup | PASS |
| §7 | §7 "The table is the complete native element and attribute allowlist" | test_parser.Elements.test_every_allowed_element_parses | PASS |
| §14, §7, §8 | §7 "All other elements and attributes are invalid in native .h598 input." §8 "excludes frames and other embedded documents"; §14 "Disallowed markup, including frame elements, yields a parser error." | test_parser.Elements.test_unknown_elements_rejected | PASS |
| §14, §7, §8 | §7 "All other elements and attributes are invalid in native .h598 input." §8 "excludes frames and other embedded documents"; §14 "Disallowed markup, including frame elements, yields a parser error." | test_parser.Elements.test_unknown_element_fixture | PASS |
| §7 | §7 "img, input, br, and hr use the self-closing form"; "a void element has no children". | test_parser.Elements.test_void_elements_must_self_close | PASS |
| §7 | §7 "img, input, br, and hr use the self-closing form"; "a void element has no children". | test_parser.Elements.test_non_void_elements_must_not_self_close | PASS |
| §7 | §7 "All non-root elements: id, class, title, style" | test_parser.Attributes.test_shared_attributes_on_every_non_root_element | PASS |
| §7 | §7 "All non-root elements: id, class, title, style" | test_parser.Attributes.test_element_specific_attributes_only_where_listed | PASS |
| §7 | §7 "Native documents have no ... inline event handlers" | test_parser.Attributes.test_event_handler_attributes_rejected | PASS |
| §7 | §7 "The parser rejects ... duplicate attributes" | test_parser.Attributes.test_duplicate_attribute_rejected | PASS |
| Q16, §7 | §7 "IDs are unique." Q16 syntax. | test_parser.Attributes.test_id_syntax | PASS |
| Q16, §7 | §7 "IDs are unique." Q16 syntax. | test_parser.Attributes.test_duplicate_id_rejected | PASS |
| Q16, §7 | §7 "cap names a grant and must be unique among forms." Q16 syntax. | test_parser.Attributes.test_cap_syntax_and_uniqueness | PASS |
| §7, §8 | §7 input "Types are text (default) and password." §8 "The parser rejects hidden inputs." | test_parser.Attributes.test_input_types | PASS |
| §7, §8 | §7 input "Types are text (default) and password." §8 "The parser rejects hidden inputs." | test_parser.Attributes.test_hidden_input_fixture | PASS |
| §7 | §7 button "Types are button (default) and submit." | test_parser.Attributes.test_button_types | PASS |
| Q19, §7 | §7 "Dimensions are bounded positive integer pixels." Q19: unitless integers 1-4096. | test_parser.Attributes.test_image_dimensions | PASS |
| Q63 | Q63: when present, name follows the id/cap syntax and 64-character limit. The attribute remains optional. | test_parser.Attributes.test_name_syntax | PASS |
| §7 | §7 "class is reserved for future styling. The prototype ignores it." | test_parser.Attributes.test_class_accepts_any_text | PASS |
| Q19, Q20, §7 | §7 "style accepts color, background-color, font-size, font-weight, font-style, text-align, margin, and padding." Q19, Q20. | test_parser.Styles.test_each_property_accepted | PASS |
| R9-1 | Review finding 1 (R9-18): px values are bounded by digit count before int(), so an overlong value is E_STYLE, not an uncaught ValueError. | test_parser.Styles.test_overlong_px_value_is_style_error | PASS |
| Q60 | Q60: color:#000000 (no space) is allowed; empty and whitespace-only style values are rejected. | test_parser.Styles.test_spacing_and_empty_style | PASS |
| Q20 | Q20: optional trailing ";". | test_parser.Styles.test_trailing_semicolon_optional | PASS |
| §7 | §7 "normal or bold for weight, normal or italic for style, and left, center, or right for alignment." | test_parser.Styles.test_keyword_values | PASS |
| §7 | §7 "Colors use #RRGGBB." | test_parser.Styles.test_colors | PASS |
| Q19, §7 | §7 "Font size, margin, and padding each accept a single bounded nonnegative px value." Q19 ranges: font-size 1-128px, margin and padding 0-256px, integers with px. | test_parser.Styles.test_lengths | PASS |
| §7 | §7 "Native documents have no ... CSS resource loads." | test_parser.Styles.test_unknown_properties_rejected | PASS |
| Q20, §7 | §7 "Native documents have no ... CSS resource loads." Q20 | test_parser.Styles.test_duplicate_property_rejected | PASS |
| Q20, §7 | §7 "Native documents have no ... CSS resource loads." Q20 | test_parser.Styles.test_malformed_declarations_rejected | PASS |
| Q18, §7, §8 | §7 a: "Allow a fragment, a contained bundle path, or an HTTPS destination." img: "Source is a contained bundle path or HTTPS." §8 "checks links after entity decoding". Q18: syntax only here. | test_parser.Links.test_allowed_href_forms | PASS |
| Q18, §7, §8 | §7 a: "Allow a fragment, a contained bundle path, or an HTTPS destination." img: "Source is a contained bundle path or HTTPS." §8 "checks links after entity decoding". Q18: syntax only here. | test_parser.Links.test_rejected_href_forms | PASS |
| Q98, §8 | Q98/§8 "checks links after entity decoding and URL normalization": the parser's HTTPS check uses the §8 canonicalizer. | test_parser.Links.test_https_links_use_canonicalizer | PASS |
| Q98, §8 | Q98/§8 "checks links after entity decoding and URL normalization": the parser's HTTPS check uses the §8 canonicalizer. | test_parser.Links.test_scheme_checked_after_entity_decoding | PASS |
| Q98, §8 | Q98/§8 "checks links after entity decoding and URL normalization": the parser's HTTPS check uses the §8 canonicalizer. | test_parser.Links.test_image_sources | PASS |
| Q17 | Q17: for and same-document fragment targets are checked after the full document is parsed; links to other documents are checked on load. | test_parser.References.test_forward_references_resolved_after_parse | PASS |
| Q17 | Q17: for and same-document fragment targets are checked after the full document is parsed; links to other documents are checked on load. | test_parser.References.test_missing_label_target | PASS |
| Q58 | Q58: a label's for may point to an input, textarea, or button. | test_parser.References.test_label_for_target_must_be_a_control | PASS |
| Q58 | Q58: a label's for may point to an input, textarea, or button. | test_parser.References.test_missing_fragment_target | PASS |
| Q58 | Q58: a label's for may point to an input, textarea, or button. | test_parser.References.test_other_document_fragment_not_checked_now | PASS |
| §7 | §7 "Paragraphs, headings, and inline elements accept only text and inline descendants, so nested paragraphs and blocks inside a span or link are invalid." | test_parser.Nesting.test_blocks_inside_inline_only_elements | PASS |
| §7 | §7 "Inline content includes simple formatting, images, line breaks, and controls." | test_parser.Nesting.test_inline_content_inside_paragraph | PASS |
| Q13 | Q13: blockquote takes text, inline, and block content; pre, label, and a are inline-only. | test_parser.Nesting.test_blockquote_takes_flow_content | PASS |
| Q13 | Q13: blockquote takes text, inline, and block content; pre, label, and a are inline-only. | test_parser.Nesting.test_pre_takes_inline_content | PASS |
| §7 | §7 "The root, block containers, form, list item, and table cells allow ordinary block and inline content" | test_parser.Nesting.test_flow_containers | PASS |
| §7 | §7 "Lists contain li. Tables contain rows, and rows contain cells. Formatting whitespace is allowed between children." "A list item must be inside a list, a row inside a table, and a cell inside a row." | test_parser.Nesting.test_structural_rules | PASS |
| Q14, §7 | §7 "Links and buttons exclude interactive descendants." Q14: interactive = a, button, input, textarea, label. | test_parser.Nesting.test_interactive_descendants | PASS |
| Q14, Q59 | Q14, Q59: a label cannot contain an input, textarea, or button at any depth. | test_parser.Nesting.test_label_cannot_contain_controls | PASS |
| §7 | §7 "Forms cannot nest." | test_parser.Nesting.test_forms_cannot_nest | PASS |
| §7 | §7 "A textarea accepts text only" | test_parser.Nesting.test_textarea_text_only | PASS |
| Q21, §7 | §7 "A textarea accepts text only" Q21 | test_parser.Nesting.test_formatting_whitespace_is_discarded | PASS |
| §10 | §10 "Native document, 1 MiB." (1,048,576 bytes passes) | test_parser.Limits.test_document_size_at_limit | PASS |
| §10 | §10 "Oversize documents produce a diagnostic." (1,048,577 bytes) | test_parser.Limits.test_document_size_over_limit | PASS |
| Q21, §10 | §10 "10,000 nodes". Q21: every retained node counts, including whitespace-only text; discarded formatting whitespace does not. | test_parser.Limits.test_node_count_at_and_over_limit | PASS |
| Q21, §10 | §10 "10,000 nodes". Q21: every retained node counts, including whitespace-only text; discarded formatting whitespace does not. | test_parser.Limits.test_retained_whitespace_counts | PASS |
| Q21, §10 | §10 "10,000 nodes". Q21: every retained node counts, including whitespace-only text; discarded formatting whitespace does not. | test_parser.Limits.test_discarded_formatting_whitespace_does_not_count | PASS |
| Q21, §10 | §10 "depth 64". Q21: root depth is 1. | test_parser.Limits.test_depth_at_and_over_limit | PASS |
| Q57 | Q57: only elements count toward depth; text inside the element at depth 64 is allowed. Retained text still counts toward the node limit. | test_parser.Limits.test_text_does_not_add_depth | PASS |
| Q64, §10 | §10 "16 attributes per element." No allowlisted element has 16 distinct attributes, so 16 attributes fails for another reason, never E_LIMIT. Q64: the largest valid attribute sets pass; 16 distinct attributes including unknown names yield E_UNKNOWN_ATTR; 17 yield E_LIMIT. | test_parser.Limits.test_attribute_count_at_and_over_limit | PASS |
| §10 | §10 "return a validated tree"; later stages look elements up by ID. | test_parser.Tree.test_ids_indexed | PASS |

## Stage 3: renderer, Tk painter, images (§10, §11)

| Spec § / decision | Requirement (quoted or decision) | Test | Status |
|---|---|---|---|
| Q56, Q66 | Q56/Q66: headings bold; h1 32, h2 24, h3 19, h4 16, h5 13, h6 11. | test_render.Headings.test_heading_sizes_and_weight | PASS |
| Q67 | Q67: 16px, normal, #000000; page 800 wide with 13px side margins. | test_render.BaseText.test_defaults | PASS |
| Q54, Q67 | Q67/Q54: line height is 1.25 x size. | test_render.BaseText.test_line_height | PASS |
| Q68 | Q68: strong/b bold, em/i italic, code/pre monospace. | test_render.BaseText.test_element_defaults | PASS |
| Q68 | Q68: links #0000EE with an underline. | test_render.BaseText.test_link_color_and_underline | PASS |
| Q69 | Q69: 1em margins on p; adjacent margins collapse to the larger one. | test_render.VerticalSpacing.test_paragraph_margins_collapse | PASS |
| Q69 | Q69: 1em margins on p; adjacent margins collapse to the larger one. | test_render.VerticalSpacing.test_larger_margin_wins | PASS |
| Q69 | Q69: 1em margins on p; adjacent margins collapse to the larger one. | test_render.VerticalSpacing.test_margin_elements | PASS |
| Q70 | Q70: whitespace runs collapse to one space outside pre. | test_render.Whitespace.test_collapse | PASS |
| Q70 | Q70: pre keeps spaces and newlines and expands tabs to 8-column stops. | test_render.Whitespace.test_pre_preserves | PASS |
| Q72 | Q72: pre is not wrapped; the page grows for horizontal scrolling. | test_render.Whitespace.test_pre_unwrapped | PASS |
| Q72 | Q72: overlong words wrap in ordinary text and table cells. | test_render.LongWords.test_word_broken_at_line_width | PASS |
| Q72 | Q72: overlong words wrap in ordinary text and table cells. | test_render.LongWords.test_word_broken_in_table_cell | PASS |
| Q71 | Q71: blockquote indented 40px on both sides. | test_render.BlockquoteAndRule.test_blockquote_indent | PASS |
| Q71 | Q71: hr is a 1px gray line across the content width, 8px margins. | test_render.BlockquoteAndRule.test_hr | PASS |
| Q73 | Q73: color, font-size, font-weight, font-style, text-align inherit; background-color, margin, padding do not. | test_render.StyleApplication.test_inherited_properties | PASS |
| Q73 | Q73: color, font-size, font-weight, font-style, text-align inherit; background-color, margin, padding do not. | test_render.StyleApplication.test_non_inherited_properties | PASS |
| Q74 | Q74: margin and padding on all four sides; background fills the padding box; text-align positions each line. | test_render.StyleApplication.test_block_box | PASS |
| Q74 | Q74: margin and padding on all four sides; background fills the padding box; text-align positions each line. | test_render.StyleApplication.test_text_align | PASS |
| Q75 | Q75: inline margin/padding add horizontal space only; inline background paints behind the element's text on each line. | test_render.StyleApplication.test_inline_box | PASS |
| Q75 | Q75: inline margin/padding add horizontal space only; inline background paints behind the element's text on each line. | test_render.StyleApplication.test_inline_background_per_line | PASS |
| Q75 | Q75: inline margin/padding add horizontal space only; inline background paints behind the element's text on each line. | test_render.StyleApplication.test_style_font_size_changes_line_height | PASS |
| Q76 | Q76: ul markers by depth; ol 1., 2. restarting per list; 40px indent; marker right-aligned in the indent. | test_render.Lists.test_ul_markers_by_depth | PASS |
| Q76 | Q76: ul markers by depth; ol 1., 2. restarting per list; 40px indent; marker right-aligned in the indent. | test_render.Lists.test_ol_numbers_restart | PASS |
| Q76 | Q76: ul markers by depth; ol 1., 2. restarting per list; 40px indent; marker right-aligned in the indent. | test_render.Lists.test_indent_and_marker_position | PASS |
| Q76 | Q76: ul markers by depth; ol 1., 2. restarting per list; 40px indent; marker right-aligned in the indent. | test_render.Lists.test_marker_right_aligned | PASS |
| Q77, Q78, §11 | Q77: equal-width columns; cells wrap; short rows leave empty slots; row height is the tallest cell. Q78: 4px padding, th bold centered, 1px #808080 borders. §11 "a simple grid with wrapping cells". | test_render.Tables.test_equal_columns | PASS |
| Q77, Q78, §11 | Q77: equal-width columns; cells wrap; short rows leave empty slots; row height is the tallest cell. Q78: 4px padding, th bold centered, 1px #808080 borders. §11 "a simple grid with wrapping cells". | test_render.Tables.test_short_rows_and_row_height | PASS |
| Q77, Q78, §11 | Q77: equal-width columns; cells wrap; short rows leave empty slots; row height is the tallest cell. Q78: 4px padding, th bold centered, 1px #808080 borders. §11 "a simple grid with wrapping cells". | test_render.Tables.test_th_bold_centered | PASS |
| Q77, Q78, §11 | Q77: equal-width columns; cells wrap; short rows leave empty slots; row height is the tallest cell. Q78: 4px padding, th bold centered, 1px #808080 borders. §11 "a simple grid with wrapping cells". | test_render.Tables.test_borders | PASS |
| Q77 | Q77: the table grows when a fixed-size control, image, or pre needs room. | test_render.Tables.test_table_grows_for_controls | PASS |
| Q77 | Q77: the table grows when a fixed-size control, image, or pre needs room. | test_render.Tables.test_table_grows_for_pre | PASS |
| Q79, §11 | §11 images; Q79: both dims exact; one keeps aspect; neither uses decoded size shrunk to fit; inline flow; line grows to the tallest image. | test_render.Images.test_explicit_size | PASS |
| Q79, §11 | §11 images; Q79: both dims exact; one keeps aspect; neither uses decoded size shrunk to fit; inline flow; line grows to the tallest image. | test_render.Images.test_one_dimension_keeps_aspect | PASS |
| Q79, §11 | §11 images; Q79: both dims exact; one keeps aspect; neither uses decoded size shrunk to fit; inline flow; line grows to the tallest image. | test_render.Images.test_intrinsic_size_and_shrink_to_fit | PASS |
| Q79, §11 | §11 images; Q79: both dims exact; one keeps aspect; neither uses decoded size shrunk to fit; inline flow; line grows to the tallest image. | test_render.Images.test_inline_flow_and_line_height | PASS |
| Q80 | Q80: fallback box with alt text, sized by attributes or by the text; [image] when alt is missing or empty. | test_render.Images.test_fallback_with_alt | PASS |
| Q80 | Q80: fallback box with alt text, sized by attributes or by the text; [image] when alt is missing or empty. | test_render.Images.test_fallback_sized_by_attributes | PASS |
| Q80 | Q80: fallback box with alt text, sized by attributes or by the text; [image] when alt is missing or empty. | test_render.Images.test_fallback_placeholder_without_alt | PASS |
| Q84, Q91 | Q84: input 200px wide, one line high; Q84/Q91 placeholder display-only, value in initial. | test_render.Controls.test_text_input | PASS |
| Q91 | Q91: password --dump includes masked: true and omits initial. | test_render.Controls.test_password_not_in_dump | PASS |
| Q85 | Q85: textarea 200 x 60, initial text is the element's text. | test_render.Controls.test_textarea | PASS |
| Q86, §7 | Q86: fields in a form with cap start empty (§7 "Forms with cap ignore value"; "Forms with cap ignore this text"). | test_render.Controls.test_capped_form_fields_start_empty | PASS |
| Q91 | Q91: Tk reads the actual value from private control state. | test_render.Controls.test_private_control_state | PASS |
| Q87 | Q87: button drawn as #E0E0E0 box, 1px border, 4px padding, text. | test_render.Controls.test_button | PASS |
| Q88 | Q88: label is plain inline text. | test_render.Controls.test_label_text | PASS |
| Q89 | Q89: clamp scrolling to the content bounds. | test_render.Viewport.test_clamp | PASS |
| Q89 | Q89: clamp scrolling to the content bounds. | test_render.Viewport.test_page_bounds | PASS |
| Q130 | Q130: link hit boxes in Page.links, not drawing commands. | test_render.HitRegions.test_link_hits | PASS |
| Q130 | Q130: link hit boxes in Page.links, not drawing commands. | test_render.HitRegions.test_link_hits_per_line_and_images | PASS |
| Q88 | Q88: label hit boxes, so a click focuses the for control. | test_render.HitRegions.test_label_hits | PASS |
| Q125, Q127 | Q125/Q127: element positions for fragment scrolling. | test_render.HitRegions.test_positions | PASS |
| Q125, Q127, R9-1 | Review finding 4 (R9-18), Q125/Q127: an empty inline element with an ID (a converted <a name="..."></a>) still gets a scroll position: the top of the line it sits on. Nothing is drawn for it. | test_render.HitRegions.test_empty_inline_element_position | PASS |
| R9-1 | R9-18: an empty ID element on a trailing line (after a final <br />) still gets a position: the bottom of the paragraph's text. | test_render.HitRegions.test_empty_inline_element_after_final_break | PASS |
| R9-1 | R9-18: an empty link keeps its target position but no click region. | test_render.HitRegions.test_empty_link_position_without_hit_region | PASS |
| §11 | §11 renderer features together; tests/pages/stage3_demo.h598 is the manual Tk check page for Stage 3. | test_render.DemoPage.test_demo_page_lays_out | PASS |
| Q91 | Q91: --dump prints every command kind, with no password value. | test_render.Dump.test_dump_kinds | PASS |
| §10 | §10 limits; confirmed units: 2 MiB = 2,097,152 bytes, 8 million = 8,000,000 pixels, 16 MiB = 16,777,216 bytes, 24 million = 24,000,000. | test_images.Limits.test_units | PASS |
| Q81, §10 | §10 "2 MiB per image" (Q81 step 1): at limit passes, over fails. | test_images.Decoder.test_payload_at_and_over_limit | PASS |
| Q81, §11 | §11 "PNG, GIF, and JPEG" (Q81 step 2). | test_images.Decoder.test_formats | PASS |
| Q81, §10 | §10 "4,096 pixels per side and 8 million pixels per decoded image" (Q81 step 4: header checked before pixels load). | test_images.Decoder.test_side_limit | PASS |
| Q81, §10 | §10 "4,096 pixels per side and 8 million pixels per decoded image" (Q81 step 4: header checked before pixels load). | test_images.Decoder.test_pixel_limit | PASS |
| Q81, §10 | §10 "4,096 pixels per side and 8 million pixels per decoded image" (Q81 step 4: header checked before pixels load). | test_images.Decoder.test_header_checked_before_pixels_load | PASS |
| Q81, §10 | §10 "trigger Pillow's decompression-bomb protection"; Q81: warnings are errors before Image.open is called. | test_images.Decoder.test_decompression_bomb_warning_is_an_error | PASS |
| Q81 | Q81: animated GIFs show the first frame. | test_images.Decoder.test_animated_gif_first_frame | PASS |
| Q81 | Q81: animated GIFs show the first frame. | test_images.Decoder.test_missing_source | PASS |
| Q82, §10 | §10 "32 distinct image loads"; Q82: each distinct attempt counts once, including failures. | test_images.Budget.test_load_count_at_and_over_limit | PASS |
| Q82, §10 | §10 "32 distinct image loads"; Q82: each distinct attempt counts once, including failures. | test_images.Budget.test_failures_count_toward_loads | PASS |
| Q82, §10 | §10 "32 distinct image loads"; Q82: each distinct attempt counts once, including failures. | test_images.Budget.test_repeat_source_counts_once | PASS |
| §10 | §10 "16 MiB of image payload": 8 x 2 MiB passes; the 9th fails. | test_images.Budget.test_payload_budget_at_and_over_limit | PASS |
| Q82 | Q82 reading 2 (changed): bytes actually read count toward the 16 MiB budget even when the image is then rejected for exceeding 2 MiB. | test_images.Budget.test_oversize_payload_bytes_count_toward_budget | PASS |
| Q82 | Q82 reading 2: an image rejected before its body is read (fetch returns None) uses zero payload bytes but still counts as an attempt. | test_images.Budget.test_unread_rejection_uses_no_bytes | PASS |
| Q81, §10 | §10 "24 million decoded pixels"; Q81: remaining budget checked before pixels load. | test_images.Budget.test_decoded_pixel_budget | PASS |
| Q32 | Q32 changed: reads are bounded by the per-image limit and the remaining navigation budget; the store tells the fetcher that limit. | test_images.BrokerInterface.test_fetch_limit | PASS |
| Q32 | Q32 changed: reads are bounded by the per-image limit and the remaining navigation budget; the store tells the fetcher that limit. | test_images.BrokerInterface.test_remaining_budget_bounds_limit | PASS |
| Q32 | Q32/R2: the fetcher reports bytes actually read, including the extra byte read to detect oversize. | test_images.BrokerInterface.test_fetch_result_bytes_read | PASS |
| §11 | §11 "reuses bounded image results by canonical URL or resolved bundle path": distinct spellings with one key are one attempt. | test_images.BrokerInterface.test_key_for | PASS |
| §11 | §11 "reuses bounded image results by canonical URL or resolved bundle path": distinct spellings with one key are one attempt. | test_images.BrokerInterface.test_key_failure_counts_as_attempt | PASS |
| Q124 | Q124: network images load in the background; the store reports pending, then complete() applies the result. | test_images.BrokerInterface.test_pending_then_complete | PASS |
| R9-1, §10 | Review finding 3 (R9-18), §10 "16 MiB of image payload ... per navigation": a queued background request reserves its byte limit when it is queued, so queued requests can never together exceed the budget; the reservation is replaced by the bytes actually read when the result arrives. | test_images.BrokerInterface.test_queued_requests_reserve_budget | PASS |
| R9-1 | R9-18: a failed or rejected background result releases its reservation and only the bytes it read count; a stale result changes nothing. | test_images.BrokerInterface.test_reservation_reconciled_on_failure | PASS |
| Q79 | Q79: final bitmap dimensions checked before resizing or creating a Tk image: either side > 4,096 or > 8,000,000 pixels uses the fallback. | test_images.DisplayBitmaps.test_final_bitmap_limits | PASS |
| Q82 | Q82: scaled images are reused by source and target size. | test_images.DisplayBitmaps.test_reuse_by_source_and_size | PASS |
| Q82 | Q82: retained display bitmaps capped at 24,000,000 pixels. | test_images.DisplayBitmaps.test_display_pixel_cap | PASS |
| Q82 | Q82: retained display bitmaps capped at 24,000,000 pixels. | test_images.DisplayBitmaps.test_failed_source_has_no_bitmap | PASS |
| §11 | §11 "The Tk painter uses those commands": one canvas item per command (buttons are drawn by their rect and text; the control has no item). | test_tk_render.TkPainter.test_one_canvas_item_per_command | PASS |
| §11 | §11 "ImageTk.PhotoImage" | test_tk_render.TkPainter.test_image_painted_with_photoimage | PASS |
| Q84, Q85, Q91, §11 | §11 "creates editable text controls and masks password fields"; Q84, Q85, Q91: Tk reads the actual value from private control state. | test_tk_render.TkPainter.test_controls | PASS |
| Q84, Q85 | Q84/Q85: placeholders are display-only for inputs and textareas. | test_tk_render.TkPainter.test_placeholders_display_only | PASS |
| Q84, Q85 | Q84/Q85: placeholders are display-only for inputs and textareas. | test_tk_render.TkPainter.test_password_placeholder_is_not_masked | PASS |
| Q89, §11 | §11 editable text controls; Q89: user input survives a redraw (scrolling recreates canvas items only). | test_tk_render.TkPainter.test_input_survives_redraw | PASS |
| Q89 | Q89: ↓ 100px, ↑, mouse wheel, horizontal scrolling, clamped. | test_tk_render.TkPainter.test_scrolling_clamped | PASS |
| Q89 | Q89: ↓ 100px, ↑, mouse wheel, horizontal scrolling, clamped. | test_tk_render.TkPainter.test_mouse_wheel | PASS |
| Q89 | Q89: ↓ 100px, ↑, mouse wheel, horizontal scrolling, clamped. | test_tk_render.TkPainter.test_short_page_does_not_scroll | PASS |
| Q89 | Q89: ↓ 100px, ↑, mouse wheel, horizontal scrolling, clamped. | test_tk_render.TkPainter.test_painted_positions_follow_scroll | PASS |
| Q90 | Q90: window title is the root title, else the file name. | test_tk_render.TkPainter.test_window_title | PASS |

## Stage 4: URL canonicalization and policy (§6, §8, §14 scenario 9)

| Spec § / decision | Requirement (quoted or decision) | Test | Status |
|---|---|---|---|
| §8 | §8 "lowercases the scheme and DNS host" | test_url.Accepts.test_lowercase_scheme_and_host | PASS |
| Q35, §8 | §8 "omits port 443"; other ports kept (Q35c) | test_url.Accepts.test_default_port_omitted | PASS |
| §8 | §8 "uses / for an empty path" | test_url.Accepts.test_empty_path | PASS |
| §8 | §8 "removes fragments from the request and policy key" | test_url.Accepts.test_fragment_removed | PASS |
| Q35, Q93 | Q93/Q35f: empty "?" is distinct from no query. | test_url.Accepts.test_empty_query_preserved | PASS |
| Q35, §8 | §8 "preserves the exact query and parameter order"; Q35f escape case unchanged. | test_url.Accepts.test_query_exact | PASS |
| §8 | §8 "uppercases percent escapes, decodes only unreserved characters" | test_url.Accepts.test_path_escapes | PASS |
| Q35, §8 | §8 "removes dot segments"; Q35e: decode unreserved first, then remove; ".." above the root stays at "/". | test_url.Accepts.test_dot_segments | PASS |
| Q35, §8 | §8 "accepts ASCII DNS names, including valid already-encoded IDNA names"; Q35a: IDNA2008 via the idna package. | test_url.Accepts.test_idna_labels | PASS |
| Q94 | Q94 length limits: label 63, host 253. | test_url.Accepts.test_length_limits | PASS |
| §14 | §14 scenario 9: "Equivalent HTTPS host case and default port match." | test_url.Accepts.test_equivalent_forms_match | PASS |
| §14 | §14 scenario 9: "A different method, path, or query does not." (method is checked by the broker in Stage 5) | test_url.Accepts.test_different_path_or_query_differs | PASS |
| §14 | §14 scenario 9: "A different method, path, or query does not." (method is checked by the broker in Stage 5) | test_url.Accepts.test_origin | PASS |
| Q93, §5, §8 | §8 "The browser resolves relative references first"; Q93 RFC 3986 §5.2 against the document's canonical URL. | test_url.Resolution.test_relative_references | PASS |
| Q93, §5, §8 | §8 "The browser resolves relative references first"; Q93 RFC 3986 §5.2 against the document's canonical URL. | test_url.Resolution.test_relative_without_base_rejected | PASS |
| Q93 | Q93: the reference is validated before resolution or fragment removal. | test_url.Resolution.test_reference_validated_before_resolution | PASS |
| Q93 | Q93: the resolved HTTPS URL is validated too. | test_url.Resolution.test_resolved_url_validated | PASS |
| §8 | §8 "one canonical HTTPS URL" | test_url.Rejects.test_only_https | PASS |
| §8 | §8 "rejects raw Unicode hosts" | test_url.Rejects.test_raw_unicode_host | PASS |
| Q35 | Q35a: IDNA2008, not a Punycode round trip | test_url.Rejects.test_invalid_idna | PASS |
| Q35, §8 | §8 "IP literals"; Q35b | test_url.Rejects.test_ip_literals | PASS |
| §8 | §8 "trailing dots in hosts" | test_url.Rejects.test_trailing_dot | PASS |
| Q94 | Q94 | test_url.Rejects.test_host_rules | PASS |
| Q95, §8 | §8 "user information"; Q95 | test_url.Rejects.test_user_information | PASS |
| Q35, §8 | §8 "invalid ports"; Q35c | test_url.Rejects.test_invalid_ports | PASS |
| §8 | §8 "backslashes" | test_url.Rejects.test_backslashes | PASS |
| §8 | §8 "spaces, control characters" | test_url.Rejects.test_spaces_and_controls | PASS |
| §8 | §8 "malformed percent escapes" | test_url.Rejects.test_malformed_percent_escapes | PASS |
| §8 | §8 "rejects encoded path separators" | test_url.Rejects.test_encoded_path_separators | PASS |
| Q35 | Q35d limits the separator rule to the path; Q35f keeps the query exact. | test_url.Rejects.test_query_separators_allowed | PASS |
| Q35, Q96 | Q35d limits the separator rule to the path; Q35f keeps the query exact. Q96 | test_url.Rejects.test_non_ascii_anywhere | PASS |
| Q35, Q96 | Q35d limits the separator rule to the path; Q35f keeps the query exact. Q96 | test_url.Rejects.test_characters_outside_rfc3986 | PASS |
| Q104, §6 | §6: the example policy installs (missing files inside the bundle are allowed, Q104). | test_policy.SpecExample.test_spec_example_installs | PASS |
| Q108, §6 | Q108/§6 "the exact normalized network URL without its fragment". | test_policy.SpecExample.test_lookup_uses_canonical_identity | PASS |
| Q108, Q22, §6 | Q108/§6 "the exact normalized network URL without its fragment". Q22: documents may be empty | test_policy.SpecExample.test_empty_documents | PASS |
| Q22, §6 | §6 "rejects unknown or duplicate keys"; Q22 at every level. | test_policy.Keys.test_unknown_keys | PASS |
| Q22, §6 | §6 "rejects unknown or duplicate keys"; Q22 at every level. | test_policy.Keys.test_duplicate_keys | PASS |
| Q22, §6 | §6 "rejects unknown or duplicate keys"; Q22 at every level. | test_policy.Keys.test_missing_keys | PASS |
| Q22, §6 | §6 "rejects unknown or duplicate keys"; Q22 at every level. | test_policy.Keys.test_exactly_one_identity | PASS |
| Q26 | Q26: scripts only on bundleDocument entries. | test_policy.Keys.test_scripts_on_network_document_rejected | PASS |
| Q100, Q22, Q99, §6 | §6 "unsupported values"; Q22, Q99, Q100. | test_policy.Values.test_version | PASS |
| Q100, Q22, Q99, §6 | §6 "unsupported values"; Q22, Q99, Q100. | test_policy.Values.test_types | PASS |
| §6 | §6 "Grants support only POST." | test_policy.Values.test_method | PASS |
| §6 | §6 "The supported credential modes are omit and same-origin." | test_policy.Values.test_credentials | PASS |
| Q99, §6 | §6 "The supported credential modes are omit and same-origin." Q99 | test_policy.Values.test_fields | PASS |
| Q16, Q99, §6 | §6 "The supported credential modes are omit and same-origin." Q99 (ID syntax, Q16) | test_policy.Values.test_id_and_form_syntax | PASS |
| Q99, §6 | §6 "The supported credential modes are omit and same-origin." Q99: canonical HTTPS | test_policy.Values.test_urls | PASS |
| Q25 | Q25: fragments in documentUrl and grant url are stripped; spellings are canonicalized. | test_policy.Values.test_url_canonicalized_and_fragment_stripped | PASS |
| Q100, Q25 | Q25: fragments in documentUrl and grant url are stripped; spellings are canonicalized. Q100: 64 lowercase hex | test_policy.Values.test_sha256 | PASS |
| §6 | §6 "duplicate document entries or grant IDs" | test_policy.Duplicates.test_duplicate_network_documents | PASS |
| §6 | §6 "duplicate document entries or grant IDs" | test_policy.Duplicates.test_duplicate_bundle_documents | PASS |
| Q106 | Q106: the resolved bundle-relative identity detects aliases. | test_policy.Duplicates.test_symlink_alias_is_duplicate | PASS |
| Q23 | Q23: grant IDs unique across the whole policy. | test_policy.Duplicates.test_duplicate_grant_ids_across_documents | PASS |
| Q101 | Q101: two grants in one document naming the same form. | test_policy.Duplicates.test_same_form_twice | PASS |
| Q102, §6 | §6 "cross-origin grants that request credentials"; Q102. | test_policy.Credentials.test_cross_origin_credentials_rejected | PASS |
| Q102, §6 | §6 "cross-origin grants that request credentials"; Q102. | test_policy.Credentials.test_cross_origin_omit_allowed | PASS |
| Q102, §6 | §6 "cross-origin grants that request credentials"; Q102. | test_policy.Credentials.test_same_origin_with_equivalent_spelling | PASS |
| Q24 | Q24: same-origin on a bundle document grant is an install error. | test_policy.Credentials.test_bundle_document_credentials | PASS |
| Q103 | Q103: bundleDocument path rules. | test_policy.BundlePaths.test_bundle_document_path_rules | PASS |
| R9-1 | Review finding 6 (R9-18): an escaped lone surrogate in a policy path is E_POLICY_PATH, not an uncaught UnicodeEncodeError. | test_policy.BundlePaths.test_lone_surrogate_paths_rejected | PASS |
| R9-1 | Review finding 6 (R9-18): an escaped lone surrogate in a policy path is E_POLICY_PATH, not an uncaught UnicodeEncodeError. | test_policy.BundlePaths.test_bundle_document_normalized | PASS |
| Q103, Q26 | Q26/Q103: asset rules; relative to the document's folder; ".." only when the target stays inside the bundle. | test_policy.BundlePaths.test_asset_path_rules | PASS |
| Q103, Q26 | Q26/Q103: asset rules; relative to the document's folder; ".." only when the target stays inside the bundle. | test_policy.BundlePaths.test_asset_relative_to_document_folder | PASS |
| Q104, §8 | §8 "resolves each path, including symlinks, and rejects targets outside the selected bundle"; Q104: existing ancestors and symlinks resolved even when the final file is missing. | test_policy.BundlePaths.test_symlinks_escaping_root | PASS |
| Q104, §8 | §8 "resolves each path, including symlinks, and rejects targets outside the selected bundle"; Q104: existing ancestors and symlinks resolved even when the final file is missing. | test_policy.BundlePaths.test_symlink_resolving_to_non_h598_rejected | PASS |
| Q104, §8 | §8 "resolves each path, including symlinks, and rejects targets outside the selected bundle"; Q104: existing ancestors and symlinks resolved even when the final file is missing. | test_policy.BundlePaths.test_symlink_inside_bundle_allowed | PASS |
| Q104, §8 | §8 "resolves each path, including symlinks, and rejects targets outside the selected bundle"; Q104: existing ancestors and symlinks resolved even when the final file is missing. Q104 | test_policy.BundlePaths.test_missing_files_inside_bundle_allowed | PASS |
| Q106 | Q106: bundle root fixed (resolved) at startup; required for bundle docs. | test_policy.BundlePaths.test_bundle_root | PASS |
| Q105, Q107 | Q105: UTF-8 without BOM, strict JSON; Q107 line and column for syntax. | test_policy.JsonAndLimits.test_json_errors | PASS |
| Q105, Q107 | Q105: UTF-8 without BOM, strict JSON; Q107 line and column for syntax. | test_policy.JsonAndLimits.test_syntax_error_location | PASS |
| Q105 | Q105: 1 MiB limit enforced before parsing. | test_policy.JsonAndLimits.test_size_at_and_over_limit | PASS |
| Q105 | Q105: 1 MiB limit enforced before parsing. Q105 | test_policy.JsonAndLimits.test_excessive_nesting | PASS |
| Q107 | Q107: code, reason, and JSON path for schema errors. | test_policy.Reporting.test_message_contains_code_path_reason | PASS |
| Q107 | Q107: code, reason, and JSON path for schema errors. | test_policy.Reporting.test_load_policy_from_file | PASS |
| Q106, Q107, §6 | §6 "The browser validates the policy before opening a page." Q106 (default bundle root), Q107 (code, location, reason; non-zero exit). | test_policy.Cli.test_invalid_policy_stops_before_page | PASS |
| Q106, Q107, §6 | §6 "The browser validates the policy before opening a page." Q106 (default bundle root), Q107 (code, location, reason; non-zero exit). | test_policy.Cli.test_valid_policy_and_default_bundle_root | PASS |

## Stage 5: broker, forms, cookies, images, navigation (§8, §9, §10, §14 scenarios 2-4)

| Spec § / decision | Requirement (quoted or decision) | Test | Status |
|---|---|---|---|
| Q111, Q112 | Q111/Q112: HTTP/1.1, Connection: close, Accept-Encoding: identity. | test_http.RequestFormat.test_request_bytes | PASS |
| Q111 | Q111: Content-Length, chunked, or read-until-close. | test_http.ResponseFraming.test_content_length | PASS |
| Q111 | Q111: Content-Length, chunked, or read-until-close. | test_http.ResponseFraming.test_chunked | PASS |
| Q111 | Q111: Content-Length, chunked, or read-until-close. | test_http.ResponseFraming.test_read_until_close | PASS |
| Q111 | Q111: Content-Length, chunked, or read-until-close. | test_http.ResponseFraming.test_headers_only | PASS |
| Q111 | Q111 changed: reject malformed framing, including both Transfer-Encoding and Content-Length. | test_http.ResponseFraming.test_malformed_framing | PASS |
| Q161, R9-1 | Review finding 5 (R9-18), Q161: a chunk-size or trailer line longer than 4,096 bytes is rejected even when its CRLF arrives in the same read. | test_http.ResponseFraming.test_chunk_line_cap_applies_to_complete_lines | PASS |
| R9-1 | R9-18: a Content-Length with more digits than int() accepts is a framing error, not an uncaught ValueError. | test_http.ResponseFraming.test_overlong_content_length | PASS |
| Q111 | Q111 changed: reject other content encodings before reading a body. | test_http.ResponseFraming.test_content_encoding | PASS |
| Q114 | Q114 changed: 64 KiB cap for the status line and headers combined. | test_http.ResponseFraming.test_header_cap | PASS |
| Q32 | Q32/R2: bounded body reads; the extra byte read to detect oversize counts; a declared over-limit length is rejected before reading. | test_http.ResponseFraming.test_body_limit | PASS |
| Q177 | Q177: well-formed interim responses are parsed and skipped. | test_http.InterimResponses.test_interim_responses_then_200 | PASS |
| Q177 | Q177 "without acting on their headers": framing, coding and cookie headers in an interim response have no effect on the final response. | test_http.InterimResponses.test_interim_headers_not_acted_on | PASS |
| Q177 | Q177 "well-formed": a malformed interim response is a framing error. | test_http.InterimResponses.test_malformed_interim_rejected | PASS |
| Q177 | Q177: 101 Switching Protocols is rejected with E_HTTP_STATUS; no later bytes are read as a response. | test_http.InterimResponses.test_101_rejected | PASS |
| Q114, Q177 | Q114, Q177: one 64 KiB cap for all interim and final status lines and headers together. | test_http.InterimResponses.test_cumulative_header_cap | PASS |
| Q177, §10 | §10 "5 seconds per request, including connection and response reading"; Q177: the same deadline covers interim responses. | test_http.InterimResponses.test_one_deadline_across_interim_responses | PASS |
| Q113 | Q113 changed: one monotonic 5-second deadline across all reads; a per-operation socket timeout alone does not enforce it. | test_http.Deadlines.test_deadline_across_reads | PASS |
| Q113 | Q113 changed: one monotonic 5-second deadline across all reads; a per-operation socket timeout alone does not enforce it. | test_http.Deadlines.test_deadline_constant | PASS |
| Q110, §9 | §9 "public IPv4 addresses only"; Q110. | test_http.PublicAddresses.test_public_check | PASS |
| Q110, Q118, §8 | §8 "connects to a checked public address"; Q110/Q118: TLS with SNI and certificate plus hostname verification. | test_http.LiveTransportChecks.test_tls_request_with_hostname_verification | PASS |
| Q118 | Q118: hostname verification enabled; a certificate for another host fails before sending. | test_http.LiveTransportChecks.test_hostname_mismatch_rejected | PASS |
| Q118 | Q118: hostname verification enabled; a certificate for another host fails before sending. Q118 | test_http.LiveTransportChecks.test_default_context_verifies | PASS |
| Q110 | Q110: every resolved address must be public; no request is sent. | test_http.LiveTransportChecks.test_non_public_address_denied | PASS |
| Q113 | Q113: the overall deadline holds against a slow-drip server whose individual reads each finish quickly. | test_http.LiveTransportChecks.test_slow_drip_hits_overall_deadline | PASS |
| Q113 | Q113 changed: DNS work is bounded and late results are discarded. | test_http.LiveTransportChecks.test_slow_dns_times_out_and_is_discarded | PASS |
| Q113 | Q113 changed: DNS work is bounded and late results are discarded. | test_http.LiveTransportChecks.test_outstanding_dns_is_bounded | PASS |
| Q138 | Q138: browser-owned messages; raw exception text stays out of the status bar and logs. | test_http.LiveTransportChecks.test_transport_reasons_are_browser_owned | PASS |
| Q177 | Q177: a 101 response is rejected and the connection is closed; the server sees end-of-stream instead of an upgraded protocol. | test_http.LiveTransportChecks.test_101_closes_connection | PASS |
| Q177 | Q177: a 101 response is rejected and the connection is closed; the server sees end-of-stream instead of an upgraded protocol. | test_http.LiveTransportChecks.test_connection_refused_is_transport_error | PASS |
| Q30 | Q30: validate both cookie names and values. | test_cookies.Parsing.test_valid_cookie | PASS |
| Q30 | Q30: validate both cookie names and values. | test_cookies.Parsing.test_quoted_value | PASS |
| Q30 | Q30: validate both cookie names and values. | test_cookies.Parsing.test_invalid_names_and_values_ignored | PASS |
| Q30, §8 | Q30: validate both cookie names and values. §8 "ignores Domain and Path" | test_cookies.Parsing.test_attributes_ignored | PASS |
| Q121 | Q121: Set-Cookie capped at 4 KiB per field. | test_cookies.Parsing.test_field_cap | PASS |
| §8 | §8 "honors a valid Max-Age ahead of a valid Expires" | test_cookies.Expiry.test_max_age_over_expires | PASS |
| R9-2 | Review finding (R9-20), RFC 6265bis "cap at 400 days": a Max-Age of any length is bounded before the expiry is computed, so a 4,000-digit value in a field that fits the 4 KiB cap stores a capped cookie instead of raising OverflowError; a long negative value deletes. | test_cookies.Expiry.test_huge_max_age_capped | PASS |
| R9-2 | R9-20: the digit bound comes before int(), so a Max-Age longer than int()'s 4,300-digit limit is capped too (the field cap is raised here only to let such a value through). | test_cookies.Expiry.test_max_age_digit_bound_before_int | PASS |
| R9-2 | R9-21: leading zeros do not count toward the digit bound. A zero-padded 0 deletes the cookie as Max-Age=0 does (a server ending a session), and a zero-padded small value keeps its value, even past int()'s limit. | test_cookies.Expiry.test_zero_padded_max_age | PASS |
| R9-2 | R9-21: leading zeros do not count toward the digit bound. A zero-padded 0 deletes the cookie as Max-Age=0 does (a server ending a session), and a zero-padded small value keeps its value, even past int()'s limit. | test_cookies.Expiry.test_max_age_at_and_over_cap | PASS |
| R9-2 | R9-21: leading zeros do not count toward the digit bound. A zero-padded 0 deletes the cookie as Max-Age=0 does (a server ending a session), and a zero-padded small value keeps its value, even past int()'s limit. | test_cookies.Expiry.test_expires_used_when_max_age_invalid | PASS |
| §8 | §8 "keeps a cookie for the browser session when neither is valid" | test_cookies.Expiry.test_session_cookie_when_neither_valid | PASS |
| Q30 | Q30: Max-Age <= 0 deletes; a past Expires deletes. | test_cookies.Expiry.test_delete | PASS |
| §8 | §8 "An elapsed expiry removes the cookie." | test_cookies.Expiry.test_elapsed_expiry_removes | PASS |
| §8 | §8 "An elapsed expiry removes the cookie." | test_cookies.Expiry.test_max_age_syntax | PASS |
| Q30, §5 | Q30: RFC 6265 §5.1.1 cookie-date algorithm. | test_cookies.CookieDates.test_formats | PASS |
| Q30, §5 | Q30: RFC 6265 §5.1.1 cookie-date algorithm. | test_cookies.CookieDates.test_invalid | PASS |
| §8 | §8 "host-only and scoped to the exact origin" | test_cookies.Scope.test_exact_origin | PASS |
| Q121, §8 | §8 "host-only and scoped to the exact origin" Q121 | test_cookies.Scope.test_creation_order_and_replacement | PASS |
| Q121 | Q121: 16 per origin, 256 per session, 8 KiB per outgoing Cookie header; expire old entries first, then reject additions over a cap. | test_cookies.Caps.test_per_origin_cap | PASS |
| Q121 | Q121: 16 per origin, 256 per session, 8 KiB per outgoing Cookie header; expire old entries first, then reject additions over a cap. | test_cookies.Caps.test_expire_before_cap | PASS |
| Q121 | Q121: 16 per origin, 256 per session, 8 KiB per outgoing Cookie header; expire old entries first, then reject additions over a cap. | test_cookies.Caps.test_session_cap | PASS |
| Q121 | Q121: 16 per origin, 256 per session, 8 KiB per outgoing Cookie header; expire old entries first, then reject additions over a cap. | test_cookies.Caps.test_header_cap | PASS |
| Q123, Q126, Q61 | Q61: relative to the current document; Q123/Q126: reject leading /, ?query, #fragment (images); ".." allowed inside the bundle. | test_bundle.Resolve.test_relative_to_document_folder | PASS |
| Q123, Q126, Q61 | Q61: relative to the current document; Q123/Q126: reject leading /, ?query, #fragment (images); ".." allowed inside the bundle. | test_bundle.Resolve.test_rejected_forms | PASS |
| Q123, Q126, Q61 | Q61: relative to the current document; Q123/Q126: reject leading /, ?query, #fragment (images); ".." allowed inside the bundle. | test_bundle.Resolve.test_escaping_root | PASS |
| Q178 | Q178 step 5: names that Windows would treat as a device, a drive, an alternate data stream, or a different file (trailing dot or space) are rejected on every OS, so a bundle behaves the same everywhere. | test_bundle.Resolve.test_windows_unsafe_names_rejected_on_every_os | PASS |
| Q178 | Q178 step 5: names that Windows would treat as a device, a drive, an alternate data stream, or a different file (trailing dot or space) are rejected on every OS, so a bundle behaves the same everywhere. Q178 step 5: no over-blocking | test_bundle.Resolve.test_similar_ordinary_names_allowed | PASS |
| Q178, R4-3 | Q178 step 5: names that Windows would treat as a device, a drive, an alternate data stream, or a different file (trailing dot or space) are rejected on every OS, so a bundle behaves the same everywhere. R4-3 | test_bundle.Resolve.test_bundle_root_itself_rejected | PASS |
| §8 | §8 "including symlinks" | test_bundle.Resolve.test_symlink_escape | PASS |
| Q123, §8 | §8 "including symlinks" Q123 legitimate in-bundle symlinks | test_bundle.Resolve.test_in_bundle_symlink_resolved | PASS |
| Q126, §9 | §9 / Q126 ".h598 extension" on the resolved path | test_bundle.Resolve.test_document_extension | PASS |
| Q123, §8 | §8 local assets are opened only after resolution inside the bundle (Q123). | test_bundle.Open.test_read | PASS |
| Q123, Q32, §8 | §8 local assets are opened only after resolution inside the bundle (Q123). R2 / Q32: limit + 1 bytes at most | test_bundle.Open.test_read_bounded | PASS |
| Q123, Q126, §8 | §8 local assets are opened only after resolution inside the bundle (Q123). Q126 missing file -> browser error | test_bundle.Open.test_missing_file | PASS |
| Q123 | Q123: open the resolved path relative to the fixed bundle directory without following new symlinks. | test_bundle.Open.test_new_symlink_not_followed | PASS |
| Q123 | Q123: open the resolved path relative to the fixed bundle directory without following new symlinks. | test_bundle.Open.test_new_directory_symlink_not_followed | PASS |
| Q123 | Q123: read regular files only. | test_bundle.Open.test_regular_files_only | PASS |
| Q123, Q178, Q181 | Q123: a FIFO is not a regular file (Q181: Windows has no FIFOs; its non-regular files are covered by the Q178 Windows tests). | test_bundle.Open.test_fifo_rejected | PASS |
| Q106, Q178 | Q106: the bundle directory is fixed at startup; a directory put in its place later is never read. POSIX keeps reading the original directory through its descriptor. Q178: on Windows the session holds the folder open without delete sharing, so it cannot be moved at all. | test_bundle.Open.test_root_fixed_at_startup | PASS |
| Q178 | Q178: closing the bundle releases the folder so cleanup can run; a closed bundle reads nothing. | test_bundle.Open.test_close_releases_folder | PASS |
| §8 | §8 "including symlinks": a junction that points outside is rejected. | test_bundle.WindowsLinks.test_junction_escape_rejected | SKIP |
| Q123 | Q123: a legitimate in-bundle junction resolves to its target. | test_bundle.WindowsLinks.test_in_bundle_junction_resolved | SKIP |
| Q123, Q178 | Q123, Q178 step 2: a directory swapped for a junction after resolution is not followed. | test_bundle.WindowsLinks.test_swapped_junction_not_followed | SKIP |
| Q178 | Q178 step 2: a junction swapped in for the bundle root's child at the last component is refused too. | test_bundle.WindowsLinks.test_swapped_junction_as_last_component | SKIP |
| Q123 | Q123: a directory with a document name is not a regular file. | test_bundle.WindowsLinks.test_directory_named_like_a_document | SKIP |
| Q178 | Q178 step 1: the bundle folder cannot be replaced while it is held, so it cannot be swapped for a junction either. | test_bundle.WindowsLinks.test_root_cannot_be_replaced_while_open | SKIP |
| Q178 | Q178: the Windows module imports on every OS; its NTSTATUS mapping is checked everywhere (the system calls run only on Windows). | test_bundle.WinFsPure.test_status_mapping | PASS |
| §14, §8 | §14 scenario 2: "The transport records one approved POST with the seeded cookie." §8 "authorizes just one submission by POST to the destination in the installed grant". | test_broker.FormBinding.test_approved_post_with_seeded_cookie | PASS |
| §8 | §8 "The browser ignores input values and initial textarea text in forms with cap ... A submission sends only values entered through browser-controlled user input." | test_broker.FormBinding.test_initial_value_never_sent | PASS |
| Q115, §14 | §14 scenario 2: "Wrong form ... send nothing." Q115 DENY_FORM_BINDING. | test_broker.FormBinding.test_wrong_form | PASS |
| §14, §8 | §14 scenario 2: "unknown grant ... send nothing." §8 "A form with a missing or mismatched binding stays inert, even after a click or Enter." | test_broker.FormBinding.test_unknown_grant_and_missing_cap | PASS |
| §14, §5, §8 | §14 scenario 2: "unknown grant ... send nothing." §8 "A form with a missing or mismatched binding stays inert, even after a click or Enter." §5 "form submissions require an installed policy" | test_broker.FormBinding.test_no_policy_no_submission | PASS |
| §14, §8 | §14 scenario 2: "extra fields ... send nothing." §8 "denies the entire submission if an input or textarea is unnamed, duplicated, or unlisted, or if a listed field is missing." | test_broker.FormBinding.test_field_rules | PASS |
| Q27 | Q27: grant fields order, UTF-8, "+" for spaces, textarea CRLF. | test_broker.FormBinding.test_encoding_order_and_crlf | PASS |
| Q29, §14 | §14 scenario 2: "cross-origin credential requests send nothing." Q29: install failure (test_policy) plus a hand-built grant here. | test_broker.FormBinding.test_hand_built_cross_origin_credential_grant | PASS |
| Q28, §8 | §8 "A real click or Enter in the bound form authorizes just one submission"; Q28. | test_broker.FormBinding.test_one_submission_per_activation | PASS |
| Q28, §8 | §8 "A real click or Enter in the bound form authorizes just one submission"; Q28. | test_broker.FormBinding.test_in_flight_activation_ignored | PASS |
| Q28, §8 | §8 "A real click or Enter in the bound form authorizes just one submission"; Q28. Q28 | test_broker.FormBinding.test_button_type_button_never_submits | PASS |
| §14 | §14 scenario 2: "A redirect sends no follow-up and leaves the jar unchanged." | test_broker.FormBinding.test_redirect | PASS |
| Q31, §14 | §14 scenario 2: "A redirect sends no follow-up and leaves the jar unchanged." Q31 | test_broker.FormBinding.test_network_disabled | PASS |
| §14 | §14 scenario 2: "Hidden inputs ... fail parsing" and nothing reaches the transport. | test_broker.FormBinding.test_hidden_input_page_never_reaches_broker | PASS |
| §14 | §14 scenario 3: "With an empty jar, an approved same-origin form success can store a cookie for that origin. The browser shows status and retains the current page. A later approved same-origin POST uses the cookie." | test_broker.FormResponses.test_empty_jar_session_creation | PASS |
| R9-2 | Review finding (R9-20), full broker path: an approved form whose 2xx response sets a cookie with a 4,000-digit Max-Age completes normally; the cookie is stored with the capped expiry and the status is OK. | test_broker.FormResponses.test_huge_max_age_in_form_response | PASS |
| R9-2, §8 | Review finding (R9-20), full broker path: an approved form whose 2xx response sets a cookie with a 4,000-digit Max-Age completes normally; the cookie is stored with the capped expiry and the status is OK. §8 "The response body is discarded." | test_broker.FormResponses.test_response_body_discarded | PASS |
| §14 | §14 scenario 3: "Anonymous and failed responses leave the jar unchanged." | test_broker.FormResponses.test_failed_response_jar_unchanged | PASS |
| §14 | §14 scenario 3: "Anonymous and failed responses leave the jar unchanged." | test_broker.FormResponses.test_anonymous_response_jar_unchanged | PASS |
| §14 | §14 scenario 3: "Cookies expire as specified" (integration with sends) | test_broker.FormResponses.test_expired_cookie_not_sent | PASS |
| Q119, Q120 | Q119/Q120: "delivery unconfirmed" if sending began but no final response arrived; never retry a form POST automatically. | test_broker.FormResponses.test_delivery_unconfirmed_no_retry | PASS |
| Q119, Q120 | Q119/Q120: "delivery unconfirmed" if sending began but no final response arrived; never retry a form POST automatically. | test_broker.FormResponses.test_not_sent_on_early_transport_failure | PASS |
| Q120 | Q120: bounded in-memory log of kind, outcome, reason code; stderr gets the same sanitized output (no field values, no cookie values). | test_broker.FormResponses.test_log_bounded_and_sanitized | PASS |
| Q178, R9-1 | Q178 (R9-13 revised): a session closes its bundle explicitly, so the bundle folder is released when the session or test ends. | test_broker.SessionClose.test_close_releases_bundle | PASS |
| Q178, R9-1 | Q178 (R9-13 revised): a session closes its bundle explicitly, so the bundle folder is released when the session or test ends. | test_broker.SessionClose.test_context_manager_closes | PASS |
| Q28, §8 | §8 "A real click or Enter in the bound form authorizes just one submission"; Q28 "real click on a submit button in the form, or Enter in a text/password input in the form". The activated element may sit at any depth inside the form. | test_broker.FormActivation.test_nested_controls_find_their_form | PASS |
| Q15 | Q15 "a submit button outside a form is inert"; the same holds for Enter in an input outside a form. | test_broker.FormActivation.test_outside_a_form_is_inert | PASS |
| Q28, §7 | Q28 "type=\"button\" never submits"; "Enter in textarea inserts a newline"; §7 native button type defaults to button (Q28 "no script path"). None of these reach the broker. | test_broker.FormActivation.test_non_submit_activations_refused | PASS |
| Q28, §7 | Q28 "type=\"button\" never submits"; "Enter in textarea inserts a newline"; §7 native button type defaults to button (Q28 "no script path"). None of these reach the broker. Q28 | test_broker.FormActivation.test_textarea_enter_does_not_submit | PASS |
| §14, §8 | §14 scenario 4: "Image and link requests omit cookies and the Authorization and Referer headers." §8 "ignores Set-Cookie". | test_broker.Images.test_image_request_is_anonymous | PASS |
| §14, §8 | §14 scenario 4: "Image and link requests omit cookies and the Authorization and Referer headers." §8 "ignores Set-Cookie". | test_broker.Images.test_relative_image_resolves_against_document | PASS |
| Q32, §8 | §8 "follows no redirects"; Q32 status 200 only. | test_broker.Images.test_image_redirect_and_status | PASS |
| Q32 | Q32 changed: reads bounded by the per-image limit and the remaining budget; the extra byte read counts. | test_broker.Images.test_image_read_bounded | PASS |
| Q32 | Q32 changed: reads bounded by the per-image limit and the remaining budget; the extra byte read counts. | test_broker.Images.test_declared_oversize_not_read | PASS |
| Q32 | Q32 changed: reads bounded by the per-image limit and the remaining budget; the extra byte read counts. | test_broker.Images.test_network_disabled_images | PASS |
| Q123 | Q123 | test_broker.BundleDocuments.test_bundle_images | PASS |
| §14 | §14 scenario 4: "Local navigation requires .h598." | test_broker.BundleDocuments.test_local_navigation_rules | PASS |
| Q125, Q127, §14 | §14 scenario 4: "Local navigation requires .h598." Q125, Q127 | test_broker.BundleDocuments.test_local_navigation_and_fragment | PASS |
| §14, §8 | §14 scenario 4: "Local navigation requires .h598." §8 "handles same-document fragments locally" | test_broker.BundleDocuments.test_same_document_fragment | PASS |
| Q34, §14 | §14 scenario 4: "Local navigation requires .h598." Q34 | test_broker.BundleDocuments.test_bundle_to_network | PASS |
| Q112, §14 | §14 scenario 4: "Local navigation requires .h598." Q112 | test_broker.BundleDocuments.test_bundle_form_origin_null | PASS |
| Q129, §14 | §14 scenario 4: "Local navigation requires .h598." Q129 | test_broker.BundleDocuments.test_start_outside_bundle | PASS |
| §14 | §14 scenario 4: "A native navigation response goes to the parser." "Neither network response updates the cookie jar." | test_broker.Navigation.test_text_h598_parsed_and_jar_unchanged | PASS |
| Q33, §9 | §9 "accepts an omitted charset or UTF-8"; Q33. | test_broker.Navigation.test_media_types | PASS |
| Q33, §9 | §9 "accepts an omitted charset or UTF-8"; Q33. | test_broker.Navigation.test_two_content_type_headers | PASS |
| Q33, §8, §9 | §9 "accepts an omitted charset or UTF-8"; Q33. §8 "follows no redirects" | test_broker.Navigation.test_navigation_redirect_not_followed | PASS |
| Q33, §9 | §9 "accepts an omitted charset or UTF-8"; Q33. | test_broker.Navigation.test_navigation_status_and_size | PASS |
| §14 | §14 scenario 6 (native part): "Malformed native markup stops before page actions" — no image requests from a document that fails parsing. | test_broker.Navigation.test_parse_failure_stops_page_actions | PASS |
| §14, §6 | §14 scenario 6 (native part): "Malformed native markup stops before page actions" — no image requests from a document that fails parsing. §6 "holds it fixed" | test_broker.Navigation.test_policy_reselected_per_navigation | PASS |
| §10, §14 | §14 scenario 6 (native part): "Malformed native markup stops before page actions" — no image requests from a document that fails parsing. §10 "per navigation" | test_broker.Navigation.test_new_image_budget_per_navigation | PASS |
| Q124 | Q124 changed: fallbacks immediately; one bounded worker; results applied on the UI thread. | test_broker.ImageWorker.test_fallback_then_image | PASS |
| Q124 | Q124 changed: results from an earlier navigation are discarded. | test_broker.ImageWorker.test_stale_results_discarded | PASS |
| Q124, §10 | Q124 changed: one bounded worker queue (32 = §10 distinct image loads). | test_broker.ImageWorker.test_queue_bounded | PASS |
| Q120, §8 | §8 "A real click ... authorizes just one submission"; values from the browser-controlled field; status shown; page kept (Q120). | test_tk_broker.FormsInWindow.test_click_submit_sends_typed_value | PASS |
| Q120, §8 | §8 "A real click ... authorizes just one submission"; values from the browser-controlled field; status shown; page kept (Q120). | test_tk_broker.FormsInWindow.test_denied_form_status | PASS |
| Q120, §8 | §8 "A real click ... authorizes just one submission"; values from the browser-controlled field; status shown; page kept (Q120). | test_tk_broker.FormsInWindow.test_label_click_submits_approved_form | PASS |
| Q120, §8 | §8 "A real click ... authorizes just one submission"; values from the browser-controlled field; status shown; page kept (Q120). | test_tk_broker.FormsInWindow.test_label_click_denied_submit_sends_nothing | PASS |
| Q120, Q88, §8 | §8 "A real click ... authorizes just one submission"; values from the browser-controlled field; status shown; page kept (Q120). Q88 unchanged | test_tk_broker.FormsInWindow.test_label_for_field_still_focuses | PASS |
| Q28 | Q28: Enter in a text input submits; Enter in a textarea does not. | test_tk_broker.FormsInWindow.test_enter_key | PASS |
| Q28 | Q28: Enter in a text input submits; Enter in a textarea does not. | test_tk_broker.FormsInWindow.test_type_button_does_not_submit | PASS |
| Q88 | Q88: clicking a label focuses its for control. | test_tk_broker.FormsInWindow.test_label_focuses_control | PASS |
| §8 | §8 "External links use a separate user-activated navigation rule." | test_tk_broker.LinksInWindow.test_click_link_navigates | PASS |
| §8 | §8 "External links use a separate user-activated navigation rule." §8 same-document fragments locally | test_tk_broker.LinksInWindow.test_fragment_link_scrolls | PASS |
| Q128, §8 | §8 "External links use a separate user-activated navigation rule." Q128 | test_tk_broker.LinksInWindow.test_error_page_shown_with_status | PASS |
| Q124 | Q124: fallbacks immediately; worker result applied on the Tk thread. | test_tk_broker.ImagesInWindow.test_network_image_arrives_later | PASS |
| Q123, Q31 | Q123: --dump loads bundle images; network images need --network (Q31). | test_cli.Cli.test_dump_with_bundle_image | PASS |
| Q129 | Q129: a local start file outside the bundle root exits 1 with DENY_PATH. | test_cli.Cli.test_start_outside_bundle | PASS |
| §9 | §9: live HTTPS only with --network; without it nothing is sent. | test_cli.Cli.test_https_start_needs_network | PASS |
| R4-4, §10 | R4-4: parse failures exit 1; §10 error with a source location and reason. | test_cli.Cli.test_parse_failure_exit_code | PASS |
| Q141, Q43, §8 | Q141: --dump runs the scripts and dumps the settled page; Q43 --js-engine; §8 integrity errors leave the page visible. | test_cli.Cli.test_dump_runs_scripts | PASS |
| Q141, Q43, §8 | Q141: --dump runs the scripts and dumps the settled page; Q43 --js-engine; §8 integrity errors leave the page visible. Q43 | test_cli.Cli.test_unknown_engine | PASS |
| Q4, §6, §9 | §6 --policy/--bundle-root, §9 --network, Q4 --dump/--wbe-source. | test_cli.Cli.test_help_lists_flags | PASS |

## Stage 6: JS bridge, script integrity, engines (§8, §10, §11, §12, §14 scenarios 1, 5, 10)

| Spec § / decision | Requirement (quoted or decision) | Test | Status |
|---|---|---|---|
| §12, §6 | User requirement + §6/§12: compute the SHA-256 of examples/counter.js (UTF-8, LF endings, one final LF) and compare it with examples/policy.json. | test_script.Examples.test_counter_digest_matches_policy | PASS |
| Q42 | Q42: the mock holds a fixed trusted reference digest; the shipped counter.js hashes to it. | test_script.Examples.test_mock_reference_digest | PASS |
| Q131, Q142, §7 | Q131/Q142: counter.h598 is the §7 example with the Q131 line. | test_script.Examples.test_counter_page | PASS |
| §14 | §14 scenario 5: "The approved counter updates the display." | test_script.Counter.test_counter_updates_with_each_engine | PASS |
| §14, §8 | §14 scenario 5: "Changing its bytes without updating the policy produces an integrity error and no update." §8 "The page stays visible." | test_script.Counter.test_modified_counter_integrity_error | PASS |
| §8 | §8 "refuses to run application scripts when any approved file is missing"; user requirement: no scripts run, page stays visible. | test_script.Counter.test_missing_counter | PASS |
| Q42 | Q42: changing both the bundle script and its policy digest must still fail the mock check (DukPy runs operator-approved code). | test_script.Counter.test_mock_refuses_reapproved_changes | PASS |
| Q42 | Q42: changing both the bundle script and its policy digest must still fail the mock check (DukPy runs operator-approved code). Q42 | test_script.Counter.test_mock_requires_exactly_the_counter | PASS |
| §8 | §8 "The loader verifies the full ordered list before execution": a bad later script prevents the first from running. | test_script.Integrity.test_full_list_verified_before_any_runs | PASS |
| Q133, Q135 | Q133/Q135: invalidly encoded scripts and BOMs are E_INTEGRITY. | test_script.Integrity.test_encoding | PASS |
| Q134, §10 | §10 "256 KiB per bundled script and 1 MiB total approved script source per navigation"; Q134 E_LIMIT; at-limit passes. | test_script.Integrity.test_per_script_limit | PASS |
| Q134, §10 | §10 "256 KiB per bundled script and 1 MiB total approved script source per navigation"; Q134 E_LIMIT; at-limit passes. | test_script.Integrity.test_total_limit | PASS |
| §8 | §8 "then uses the same in-memory contents": replacing the file after verification does not change what runs. | test_script.Integrity.test_same_in_memory_contents | PASS |
| §5, §8 | §8 "then uses the same in-memory contents": replacing the file after verification does not change what runs. §5 | test_script.Integrity.test_policy_free_page_runs_nothing | PASS |
| §14, §8 | §8 "ui.setText displays the comment as characters ... stores a text node." §14 scenario 1: "The approved update displays the marker as plain text and creates no new element." | test_script.HostApi.test_set_text_marker_is_plain_text | PASS |
| Q38 | Q38 changed: only empty or text-only targets. | test_script.HostApi.test_set_text_targets | PASS |
| Q38, §14 | §14 scenario 1: "An unsupported host operation leaves the tree unchanged." Q38: tree unchanged on failure. | test_script.HostApi.test_unsupported_operation_leaves_tree_unchanged | PASS |
| §10 | §10 "16 KiB of UTF-8 per text update" | test_script.HostApi.test_text_update_limit | PASS |
| Q38 | Q38: the document's 10,000-node limit. | test_script.HostApi.test_node_limit | PASS |
| Q38 | Q38: the document's 10,000-node limit. Q38 strings only, no lone surrogates | test_script.HostApi.test_set_text_arguments | PASS |
| §12 | §12 "Read the current text of a supported non-password field." | test_script.HostApi.test_get_value | PASS |
| Q37 | Q37: click on type="button" buttons; input on text fields/textareas. | test_script.HostApi.test_on_targets | PASS |
| Q37 | Q37: click on type="button" buttons; input on text fields/textareas. Q37 | test_script.HostApi.test_callbacks_in_order_without_arguments | PASS |
| §12 | §12 "The browser supplies the events": input events after user edits. | test_script.HostApi.test_input_event_reads_user_value | PASS |
| Q138, §12, §14 | §12 "The runtime catches exceptions from approved scripts and callbacks and reports a browser-owned error." §14 scenario 10. Q138: stable codes, browser-owned messages, no raw exception text. | test_script.Errors.test_callback_exception_is_browser_error | PASS |
| Q139 | Q139 changed: keep updates before a throw, run the remaining callbacks, redraw at most once. | test_script.Errors.test_event_keeps_updates_runs_rest_one_redraw | PASS |
| §11 | §11 "groups updates from one event into a single redraw" | test_script.Errors.test_multiple_updates_single_repaint | PASS |
| §11 | §11 "groups updates from one event into a single redraw" | test_script.Errors.test_no_change_no_repaint | PASS |
| Q40 | Q40 changed: if startup fails, stop the remaining scripts and discard startup text changes and callbacks; keep the parsed page visible. | test_script.Errors.test_startup_failure_discards_changes | PASS |
| Q139, Q40 | Q40 changed: if startup fails, stop the remaining scripts and discard startup text changes and callbacks; keep the parsed page visible. Q139 applied to startup | test_script.Errors.test_startup_single_relayout | PASS |
| Q40 | Q40 changed: if startup fails, stop the remaining scripts and discard startup text changes and callbacks; keep the parsed page visible. Q40 | test_script.Errors.test_shared_global_scope_in_order | PASS |
| Q138, Q174 | Q138 "stable error codes and browser-owned messages. Raw exception text, tracebacks, and field values stay out of the status bar and logs." Stage 9 (Q174): a host function that fails with an unexpected (non-HostError) exception reaches JavaScript only as the browser-owned message. The injected error is harmless: it only raises. | test_script.Errors.test_unexpected_host_error_is_browser_owned | PASS |
| Q137, Q2, §12 | Q137: restrictions verified against real DukPy (§12 pinned DukPy; Q2 dukpy==0.5.1). | test_script.DukPyRestrictions.test_engine_is_real_dukpy | PASS |
| Q137, §12 | §12 "no network or module loading API"; Q137 disable module-loading and logging hooks. | test_script.DukPyRestrictions.test_no_module_loading_or_logging | PASS |
| Q137 | Q137: the callable allowlist is enforced in Python, including engine defaults. | test_script.DukPyRestrictions.test_engine_default_callables_blocked | PASS |
| Q137 | Q137: the callable allowlist is enforced in Python, including engine defaults. | test_script.DukPyRestrictions.test_environment_not_exposed | PASS |
| Q137 | Q137: the callable allowlist is enforced in Python, including engine defaults. | test_script.DukPyRestrictions.test_ui_frozen | PASS |
| Q137 | Q137: the dispatch helper may consume only a pending browser event for the active page. | test_script.DukPyRestrictions.test_forged_dispatch_runs_nothing | PASS |
| Q136, Q137 | Q137: the dispatch helper may consume only a pending browser event for the active page. Q136 | test_script.DukPyRestrictions.test_token_from_old_page_rejected | PASS |
| Q43 | Q43: never a silent fallback; E_ENGINE_UNAVAILABLE when DukPy is missing. | test_script.EngineSelection.test_dukpy_unavailable | PASS |
| Reading 2 | Reading 2 (Stage 6 close): keep the page static if the adapter cannot establish the tested allowlist. | test_script.EngineSelection.test_allowlist_not_established_keeps_page_static | PASS |
| Reading 2 | Reading 2 (Stage 6 close): keep the page static if the adapter cannot establish the tested allowlist. | test_script.EngineSelection.test_unknown_engine_rejected | PASS |
| Q183 | Q183 (HTML 5.98 rule): a real click on a label whose for names a button performs that button's click action. For an ordinary button that fires its approved click callbacks, once per label click. | test_tk_script.LabelForButton.test_label_click_fires_button_callback | PASS |
| §14 | §14 scenario 5 in the window: clicking "Add one" shows 1, then 2. | test_tk_script.CounterWindow.test_counter_click | PASS |
| §14 | §14 scenario 5: integrity error shown by the browser; page visible. | test_tk_script.CounterWindow.test_tampered_counter_status | PASS |
| §11, §14 | §11 / §14 scenario 10: multiple text updates from one event produce a single repaint. | test_tk_script.Repaint.test_single_redraw_per_event | PASS |
| §14 | §14 scenario 10: "An exception from an approved callback produces a browser error." | test_tk_script.Repaint.test_callback_error_in_status_bar | PASS |
| §12 | §12 input events from the editable field. | test_tk_script.Repaint.test_input_event | PASS |
| R6-4, §12 | R6-4: initial values and placeholders trigger no input event (§12). | test_tk_script.InputEvents.test_initial_values_and_placeholders_fire_nothing | PASS |
| R6-4, §12 | R6-4: a keyboard edit that changes the value fires one input event (§12). | test_tk_script.InputEvents.test_keyboard_edit | PASS |
| R6-4, §12 | R6-4: mouse paste fires input events on inputs and textareas (§12). | test_tk_script.InputEvents.test_mouse_paste_entry_and_textarea | PASS |
| R6-4 | R6-4: fire only when a user edit changes the value. | test_tk_script.InputEvents.test_key_without_change_fires_nothing | PASS |
| Q143, R5-4 | Q143/R5-4: settled --dump and Tk commands equal with identical inputs and recorded responses. | test_tk_script.SettledParity.test_network_image_settled_parity | PASS |
| Q141, Q143 | Q143/Q141: the CLI --dump (scripts run) equals the Tk window's settled commands. | test_tk_script.SettledParity.test_cli_dump_matches_window_for_counter | PASS |

## Stage 7: converter, report, output invariant (§10, §13, §14 scenarios 6-8)

| Spec § / decision | Requirement (quoted or decision) | Test | Status |
|---|---|---|---|
| Q145, §14 | §14 scenario 6: "Ordinary and malformed legacy inputs both produce valid, renderable native pages." Q145: both parser paths. | test_converter.Invariant.test_every_fixture_valid_and_renderable_with_both_parsers | PASS |
| Q145, §14, §9 | §14 scenario 6: "Ordinary and malformed legacy inputs both produce valid, renderable native pages." Q145: both parser paths. §9 bytes for the native parser | test_converter.Invariant.test_stage1_interface | PASS |
| §13 | §13 "Both paths serialize native pages as UTF-8." | test_converter.Invariant.test_utf8_output | PASS |
| Q145 | Q145: the standard-library fallback reports simpler recovery. | test_converter.Invariant.test_stdlib_fallback_reported | PASS |
| Q145, §13 | Q145: the standard-library fallback reports simpler recovery. §13 "when installed" | test_converter.Invariant.test_auto_prefers_html5lib | PASS |
| Q145 | Q145 changed: an explicit html5lib request without the dependency is an error. | test_converter.Invariant.test_explicit_html5lib_missing | PASS |
| §13, §14 | §13 "unsupported wrapper text survives" (§14 scenario 6). | test_converter.Invariant.test_wrapper_text_survives | PASS |
| §14 | §14 scenario 6: malformed input with recovery. | test_converter.Invariant.test_malformed_recovery | PASS |
| Q45 | Q45 changed: BOM first, then --encoding, then parser detection; the report records the encoding actually used. | test_converter.Encoding.test_bom_wins | PASS |
| Q45 | Q45 changed: BOM first, then --encoding, then parser detection; the report records the encoding actually used. | test_converter.Encoding.test_override_beats_detection | PASS |
| Q45 | Q45 changed: BOM first, then --encoding, then parser detection; the report records the encoding actually used. | test_converter.Encoding.test_detection | PASS |
| Q45 | Q45 changed: BOM first, then --encoding, then parser detection; the report records the encoding actually used. | test_converter.Encoding.test_stdlib_meta_prescan | PASS |
| Q45 | Q45 changed: BOM first, then --encoding, then parser detection; the report records the encoding actually used. | test_converter.Encoding.test_unknown_override_rejected | PASS |
| §14 | §14 scenario 7: "A legacy page with inert markers in a script element, event attribute, and executable URL keeps its visible text after conversion. The converter strips the active features and grants no script approval." Security at a glance: legacy_inert_markers.html. | test_converter.ActiveContent.test_inert_markers | PASS |
| §14 | §14 scenario 7: "A legacy page with inert markers in a script element, event attribute, and executable URL keeps its visible text after conversion. The converter strips the active features and grants no script approval." Security at a glance: legacy_inert_markers.html. | test_converter.ActiveContent.test_no_script_approval | PASS |
| Q146 | Q146 changed: diagnostics omit script bodies, event-handler values, form values, and URL queries. | test_converter.ActiveContent.test_report_privacy | PASS |
| Q147, §13 | §13 "extracts the title, unwraps html and body"; Q147 non-display head content discarded. | test_converter.Structure.test_title_and_head | PASS |
| Q147, §13 | §13 "turns table section wrappers into rows"; Q147 caption, colgroup. | test_converter.Structure.test_table_sections | PASS |
| §13 | §13 "maps dl, dt, and dd to blocks, sup and sub to inline text, and figure and figcaption to a section and paragraph." | test_converter.Structure.test_mappings | PASS |
| Q150, §13 | §13 "It adds a div or span where the native parent needs a valid container." Q150. | test_converter.Structure.test_valid_containers | PASS |
| Q150, §13 | §13 "It adds a div or span where the native parent needs a valid container." Q150. §13 "replaces unsupported embeds" | test_converter.Structure.test_embed_placeholders | PASS |
| Q150, §13, §8 | §13 "It adds a div or span where the native parent needs a valid container." Q150. §8 frames excluded | test_converter.Structure.test_frames_replaced | PASS |
| Q150, §13 | §13 "It adds a div or span where the native parent needs a valid container." Q150. | test_converter.Structure.test_line_breaks_and_rules | PASS |
| Q14, Q150, §7 | §7 "Links and buttons exclude interactive descendants." Q14 "a and button exclude them at any depth"; Q150. A direct child and a deeper descendant are both unwrapped and their text kept, without a fallback. | test_converter.Repair.test_interactive_inside_link_unwrapped | PASS |
| §7 | §7 "Links and buttons exclude interactive descendants." (button side). | test_converter.Repair.test_interactive_inside_button_unwrapped | PASS |
| §7 | §7 "Forms cannot nest." A nested form is unwrapped and its content kept inside the outer form. html5lib drops the inner start tag while parsing (HTML parsing rules), so only the standard-library path reports C_ELEMENT_UNWRAPPED. | test_converter.Repair.test_nested_form_unwrapped | PASS |
| §13, §7 | §7 "Lists contain li. Tables contain rows, and rows contain cells." "A list item must be inside a list, a row inside a table, and a cell inside a row." §13 "It adds a div or span where the native parent needs a valid container." Exact output for the standard-library parser, which keeps the misplaced nodes for repair; html5lib relocates them while parsing, so for it only validity and kept text are checked. | test_converter.Repair.test_structural_wrapping | PASS |
| Q50, §13 | §13 "removes ... legacy form destinations"; Q50 changed: cap stripped. | test_converter.Forms.test_form_destination_and_cap | PASS |
| Q47, Q48, §13 | §13 "It maps submit inputs to buttons with their label or the default 'Submit.' It preserves checkbox and radio state and labels as text and shows a select's visible option labels as text." Q47, Q48. | test_converter.Forms.test_control_mappings | PASS |
| §13, §8 | §13 "reports the removal of hidden inputs"; §8 "The parser rejects hidden inputs." | test_converter.Forms.test_hidden_input_removed | PASS |
| §13 | §13 "keeps supported form controls visible without a submission grant" | test_converter.Forms.test_controls_visible_and_values_kept | PASS |
| Q152, §13 | §13 "keeps the first occurrence of each valid ID and reports later duplicates"; Q152. | test_converter.AttributesAndIds.test_ids | PASS |
| §13 | §13 "Fragment and label references keep their first target. The converter drops and reports references whose target cannot be preserved." | test_converter.AttributesAndIds.test_references | PASS |
| §13 | §13 "Fragment and label references keep their first target. The converter drops and reports references whose target cannot be preserved." | test_converter.AttributesAndIds.test_named_anchor_becomes_id | PASS |
| Q151 | Q151: presentational attributes dropped and reported; img dimensions. | test_converter.AttributesAndIds.test_attributes | PASS |
| Q49, §13 | §13 "normalizes supported named colors and three-integer rgb() values with channels from 0 to 255 to #RRGGBB. It keeps other declarations that satisfy the native rules and reports unsupported declarations individually." Q49. | test_converter.Styles.test_colors_and_declarations | PASS |
| Q49 | Q49 changed: one declaration per property; !important beats normal, later wins; !important stripped and reported. | test_converter.Styles.test_winner_selection | PASS |
| Q147, §13 | §13 "removes and reports stylesheet links and style blocks"; Q147 changed: still reported from the head. | test_converter.Styles.test_stylesheets | PASS |
| Q147, §13 | §13 "removes and reports stylesheet links and style blocks"; Q147 changed: still reported from the head. | test_converter.Styles.test_all_named_colors | PASS |
| §13, §14 | §14 scenario 8: "HTTP link labels and image alt text remain visible without any request to those destinations." §13 "provides a placeholder when no alt text exists." | test_converter.Links.test_http_references_no_request | PASS |
| §13, §8 | §13 "keeps allowed local and HTTPS targets"; §8 canonical form. | test_converter.Links.test_https_kept_canonical | PASS |
| §13 | §13 "resolves ... relative remote references against the supplied source URL." | test_converter.Links.test_source_url | PASS |
| Q153, Q51 | Q153 changed: resolve relative to the input file, check bundle containment, then rewrite relative to the output file. Q51 changed: .html → .h598 only when the counterpart exists or is the output. | test_converter.Links.test_local_references | PASS |
| R9-1 | Review finding 4 (R9-18): a legacy empty named anchor stays a link target after conversion. A "#target" link scrolls to the line that holds it, in both parsers. | test_converter.Links.test_empty_named_anchor_is_a_scroll_target | PASS |
| Q178 | Q178 step 5: local references with Windows-unsafe names are removed on every OS (the same output everywhere). | test_converter.Links.test_windows_unsafe_local_names_removed | PASS |
| Q178 | Q178 step 5: local references with Windows-unsafe names are removed on every OS (the same output everywhere). | test_converter.Links.test_default_bundle_root_is_output_folder | PASS |
| Q178 | Q178 step 5: local references with Windows-unsafe names are removed on every OS (the same output everywhere). | test_converter.Links.test_symlink_escape | PASS |
| Q178 | Q178 step 5: local references with Windows-unsafe names are removed on every OS (the same output everywhere). | test_converter.Links.test_without_paths_local_refs_relative_to_cwd | PASS |
| Q46, §10 | §10 "Legacy source, 4 MiB, with diagnostic output if the input exceeds the limit." Q46: only the first 4 MiB are converted. | test_converter.Limits.test_input_limit | PASS |
| Q156 | Q156: depth over 64 unwrapped, text kept. | test_converter.Limits.test_depth | PASS |
| Q156, §13 | §13 "truncates it to the limits in Section 10"; Q156 changed: reserve room for the marker, measure the final escaped output, recheck references after truncation. | test_converter.Limits.test_node_limit_truncation | PASS |
| Q156, §13 | §13 "truncates it to the limits in Section 10"; Q156 changed: reserve room for the marker, measure the final escaped output, recheck references after truncation. | test_converter.Limits.test_byte_limit_truncation | PASS |
| Q156, §13 | §13 "truncates it to the limits in Section 10"; Q156 changed: reserve room for the marker, measure the final escaped output, recheck references after truncation. | test_converter.Limits.test_large_title_truncated | PASS |
| Q155 | Q155 changed: one simplification pass before the text-only fallback. | test_converter.Fallbacks.test_simplification_pass | PASS |
| Q156 | Q156 changed: the text fallback is built from already filtered content. | test_converter.Fallbacks.test_text_only_fallback | PASS |
| Q156 | Q156 changed: the text fallback is built from already filtered content. | test_converter.Fallbacks.test_diagnostic_page | PASS |
| Q156 | Q156 changed: the text fallback is built from already filtered content. | test_converter.Fallbacks.test_empty_input | PASS |
| Q44 | Q44 changed: exit 0 once the validated page and report are written. | test_converter.Cli.test_writes_page_and_report | PASS |
| Q44 | Q44 changed: reject collisions between input, output, and report paths before writing. | test_converter.Cli.test_collisions | PASS |
| Q44, R9-1 | Review finding 2 (R9-18), Q44: a hard link is the same file under another name. Output or report hard-linked to the input, or to each other, is a collision; nothing is written and the input is unchanged. | test_converter.Cli.test_hard_link_collisions | PASS |
| Q44, R9-1, §13 | Review finding 2 (R9-18), Q44: a hard link is the same file under another name. Output or report hard-linked to the input, or to each other, is a collision; nothing is written and the input is unchanged. §13 "Read and write errors remain operational failures." | test_converter.Cli.test_operational_failures | PASS |
| Q145, Q44, R9-1 | Review finding 2 (R9-18), Q44: a hard link is the same file under another name. Output or report hard-linked to the input, or to each other, is a collision; nothing is written and the input is unchanged. Q145 changed | test_converter.Cli.test_explicit_html5lib_missing | PASS |
| Q171, Q46, §10 | §10 'Legacy source, 4 MiB, with diagnostic output if the input exceeds the limit'; Q46/Q171: a bounded input prefix is converted, with a truncation report (C_INPUT_TRUNCATED) and a stderr notice. | test_converter.Cli.test_oversize_input_prefix_and_truncation_report | PASS |

## Stage 8: limits and diagnostics (§10, §14 scenario 10)

| Spec § / decision | Requirement (quoted or decision) | Test | Status |
|---|---|---|---|
| §10 | §10 values and the confirmed units (Stage 3) in the single source. | test_limits.Values.test_section_10_values | PASS |
| §10 | §10 values and the confirmed units (Stage 3) in the single source. | test_limits.Values.test_approved_non_spec_values | PASS |
| Q163 | Q163: shared imports; no component defines its own limit constant. | test_limits.Values.test_components_import_the_shared_module | PASS |
| Q163 | Q163: changing html598/limits.py changes each enforcing component. | test_limits.SharedSource.test_parser | PASS |
| Q163 | Q163: changing html598/limits.py changes each enforcing component. | test_limits.SharedSource.test_session_bundle_read_and_navigation_body | PASS |
| Q163 | Q163: changing html598/limits.py changes each enforcing component. | test_limits.SharedSource.test_host_api | PASS |
| Q163 | Q163: changing html598/limits.py changes each enforcing component. | test_limits.SharedSource.test_scripts | PASS |
| Q163 | Q163: changing html598/limits.py changes each enforcing component. | test_limits.SharedSource.test_images | PASS |
| Q163 | Q163: changing html598/limits.py changes each enforcing component. | test_limits.SharedSource.test_http | PASS |
| Q163 | Q163: changing html598/limits.py changes each enforcing component. | test_limits.SharedSource.test_request_deadline_and_dns_slots | PASS |
| Q163 | Q163: changing html598/limits.py changes each enforcing component. | test_limits.SharedSource.test_cookies | PASS |
| Q163 | Q163: changing html598/limits.py changes each enforcing component. | test_limits.SharedSource.test_policy_and_log_and_worker | PASS |
| Q163 | Q163: changing html598/limits.py changes each enforcing component. | test_limits.SharedSource.test_converter | PASS |
| Q166 | Q166: at-limit passes and over-limit fails, for the remaining gaps. | test_limits.Boundaries.test_network_document_at_and_over | PASS |
| Q166 | Q166: at-limit passes and over-limit fails, for the remaining gaps. | test_limits.Boundaries.test_bundle_document_at_and_over | PASS |
| Q166 | Q166: at-limit passes and over-limit fails, for the remaining gaps. | test_limits.Boundaries.test_deadline_below | PASS |
| Q166 | Q166: at-limit passes and over-limit fails, for the remaining gaps. | test_limits.Boundaries.test_deadline_exactly | PASS |
| Q166 | Q166: at-limit passes and over-limit fails, for the remaining gaps. | test_limits.Boundaries.test_deadline_over | PASS |
| Q166 | Q166: at-limit passes and over-limit fails, for the remaining gaps. | test_limits.Boundaries.test_converter_output_at_and_over | PASS |
| Q166 | Q166: at-limit passes and over-limit fails, for the remaining gaps. | test_limits.Boundaries.test_converter_title_at_and_over | PASS |
| R7-3 | R7-3: depth 56 kept, 57 flattened (stdlib tree: #document > div...). | test_limits.Boundaries.test_converter_depth_at_and_over | PASS |
| §10 | §10 16 KiB text update, through the Tk window (the page sees E_LIMIT). | test_limits.Boundaries.test_text_update_in_window | PASS |
| Q167 | Q167: bounds checked before the expensive step. | test_limits.EarlyChecks.test_document_size_before_decoding | PASS |
| Q167 | Q167: bounds checked before the expensive step. see also test_policy size test | test_limits.EarlyChecks.test_policy_size_before_parsing | PASS |
| Q167 | Q167: bounds checked before the expensive step. | test_limits.EarlyChecks.test_script_size_before_hashing | PASS |
| Q167 | Q167: bounds checked before the expensive step. | test_limits.EarlyChecks.test_bundle_document_read_bounded | PASS |
| Q167, §10 | Q167 changed: images check the remaining budget before fetching (§10 image budget). | test_limits.EarlyChecks.test_image_budget_before_fetching | PASS |
| Q167, §10 | Q167 changed: images reject an oversized declared length before reading the body (§10 "checks bounds before expensive work"). | test_limits.EarlyChecks.test_image_declared_length_before_body | PASS |
| Q166, §10 | Q166: every §10 limit row references existing at-limit and over-limit tests. | test_limits.Matrix.test_matrix_references_exist | PASS |
| Q164 | Q164: every code used is registered; every registered code is used. | test_diagnostics.Registry.test_registry_matches_source | PASS |
| Q160, Q162, Q53 | Q53/Q160-Q162: every registered code is in the decision log. | test_diagnostics.Registry.test_every_code_in_decision_log | PASS |
| Q160, Q162, Q53, §10 | Q53/Q160-Q162: every registered code is in the decision log. §10 names three codes | test_diagnostics.Registry.test_spec_codes_present | PASS |
| Q160, Q162, Q53 | Q53/Q160-Q162: every registered code is in the decision log. | test_diagnostics.Registry.test_entries_well_formed | PASS |
| Q164 | Q164: docs/DIAGNOSTICS.md is generated from the registry. | test_diagnostics.Registry.test_generated_doc_up_to_date | PASS |
| Q165 | Q165: every (code, exposure) pair has a check in Exposures below. | test_diagnostics.Registry.test_every_exposure_has_a_check | PASS |
| Q165 | Q165: each code checked where it is exposed. | test_diagnostics.Exposures.test_parser_codes_in_ui_and_cli | PASS |
| Q165, §10 | §10/Q165: E_LIMIT checked where exposed: ui + cli (oversize document), log (network body), page (text update). | test_diagnostics.Exposures.test_e_limit_exposures | PASS |
| Q165, R4-4, §10, §6 | §6/§10/Q165: policy codes checked where exposed (cli; exit 2 before any page, R4-4). | test_diagnostics.Exposures.test_policy_codes_in_cli | PASS |
| Q165, §10 | §10/Q165: DENY_NO_GRANT checked where exposed (ui, log). | test_diagnostics.FormExposures.test_no_grant | PASS |
| Q165, §10 | §10/Q165: DENY_FORM_BINDING checked where exposed (ui, log). | test_diagnostics.FormExposures.test_form_binding | PASS |
| Q165, §10 | §10/Q165: DENY_FIELDS checked where exposed (ui, log). | test_diagnostics.FormExposures.test_fields | PASS |
| Q165, §10 | §10/Q165: DENY_ACTIVATION checked where exposed (ui, log). | test_diagnostics.FormExposures.test_activation | PASS |
| Q165, §10 | §10/Q165: DENY_CREDENTIALS checked where exposed (ui, log). | test_diagnostics.FormExposures.test_credentials | PASS |
| Q165, §10 | §10/Q165: DENY_NETWORK_DISABLED checked where exposed (ui, log). | test_diagnostics.FormExposures.test_network_disabled | PASS |
| Q165, §10 | §10/Q165: DENY_REDIRECT checked where exposed (ui, log). | test_diagnostics.FormExposures.test_redirect | PASS |
| Q165, §10 | §10/Q165: E_HTTP_STATUS checked where exposed (ui, log). | test_diagnostics.FormExposures.test_status | PASS |
| Q165, §10 | §10/Q165: E_HTTP_FRAMING checked where exposed (ui, log). | test_diagnostics.FormExposures.test_framing | PASS |
| Q165, §10 | §10/Q165: E_TIMEOUT checked where exposed (ui, log). | test_diagnostics.FormExposures.test_timeout | PASS |
| Q165, §10 | §10/Q165: E_TRANSPORT checked where exposed (ui, log). | test_diagnostics.FormExposures.test_transport | PASS |
| Q165, §10 | §10/Q165: DENY_NOT_PUBLIC checked where exposed (ui, log). | test_diagnostics.FormExposures.test_not_public | PASS |
| Q165, §10 | §10/Q165: IGNORED_IN_FLIGHT checked where exposed (ui, log). | test_diagnostics.FormExposures.test_in_flight | PASS |
| Q165, §10 | §10/Q165: DENY_PATH checked where exposed (ui, cli). | test_diagnostics.NavigationExposures.test_deny_path | PASS |
| Q165, §10 | §10/Q165: DENY_EXTENSION checked where exposed (ui). | test_diagnostics.NavigationExposures.test_deny_extension | PASS |
| Q165, §10 | §10/Q165: E_NOT_FOUND checked where exposed (ui). | test_diagnostics.NavigationExposures.test_not_found | PASS |
| Q165, §10 | §10/Q165: E_MEDIA_TYPE checked where exposed (ui, log). | test_diagnostics.NavigationExposures.test_media_type | PASS |
| Q165, §10 | §10/Q165: DENY_NETWORK_DISABLED checked where exposed (cli). | test_diagnostics.NavigationExposures.test_network_disabled_cli | PASS |
| Q165, §10 | §10/Q165: E_URL checked where exposed (ui, cli). | test_diagnostics.NavigationExposures.test_e_url_start | PASS |
| Q165, §10 | §10/Q165: E_INTEGRITY checked where exposed (ui, log, cli). | test_diagnostics.ScriptExposures.test_integrity | PASS |
| Q165, §10 | §10/Q165: E_SCRIPT checked where exposed (ui, log). | test_diagnostics.ScriptExposures.test_script | PASS |
| Q165, §10 | §10/Q165: E_CALLBACK checked where exposed (ui, log). | test_diagnostics.ScriptExposures.test_callback | PASS |
| Q165, §10 | §10/Q165: E_ENGINE_UNSUPPORTED checked where exposed (ui, log). | test_diagnostics.ScriptExposures.test_engine_unsupported | PASS |
| Q165, §10 | §10/Q165: E_ENGINE_UNAVAILABLE checked where exposed (ui, log). | test_diagnostics.ScriptExposures.test_engine_unavailable | PASS |
| Q165, §10 | §10/Q165: E_HOST_TARGET checked where exposed (page). | test_diagnostics.ScriptExposures.test_host_target | PASS |
| Q165, §10 | §10/Q165: E_HOST_ARGUMENT checked where exposed (page). | test_diagnostics.ScriptExposures.test_host_argument | PASS |
| Q165, §10 | §10/Q165: DENY_PASSWORD checked where exposed (page). | test_diagnostics.ScriptExposures.test_password | PASS |
| Q160, Q165, §13 | §13/Q160/Q165: every converter code checked where exposed (the JSON report and its summary). | test_diagnostics.ReportExposures.test_every_converter_code_in_report | PASS |

## Stage 9: setup files and tools (Q169, Q170, Q172)

| Spec § / decision | Requirement (quoted or decision) | Test | Status |
|---|---|---|---|
| Q169 | Q169: the pin file is the recorded SHA. | test_setup_files.FetchWbe.test_pin_file | PASS |
| Q169 | Q169: an existing checkout at the pinned SHA is accepted unchanged. | test_setup_files.FetchWbe.test_existing_checkout_at_pin | PASS |
| Q169 | Q169: wrong SHA -> report the mismatch and stop before changing it. | test_setup_files.FetchWbe.test_wrong_sha_stops_without_changes | PASS |
| Q169 | Q169: a folder that is not a git checkout is left alone. | test_setup_files.FetchWbe.test_non_git_folder_left_alone | PASS |
| Q169 | Q169: vendor/wbe/ is ignored; vendor/WBE_PIN is not. The rules are checked in a throwaway repository holding this .gitignore, so the test works in any copy of the project (a clone or not). | test_setup_files.FetchWbe.test_ignore_rules | PASS |
| Q170 | Q170: .python-version and requirements-dev.txt. | test_setup_files.DevSetup.test_python_version_file | PASS |
| Q170 | Q170: .python-version and requirements-dev.txt. | test_setup_files.DevSetup.test_requirements_dev | PASS |
| Q170 | Q170: .python-version and requirements-dev.txt. | test_setup_files.DevSetup.test_all_pins_exact | PASS |
| Q172 | Q172: every discovered test appears in exactly one row. | test_setup_files.Traceability.test_every_test_mapped_once | PASS |
| Q172 | Q172: every generated row cites a spec section or a decision. | test_setup_files.Traceability.test_rows_cite_spec_or_decision | PASS |
| Q166, Q172, §10 | Q166, Q172: the §10 limits section appears once (an earlier ad hoc script appended it twice). | test_setup_files.Traceability.test_single_limits_section | PASS |
| Q172 | Stage 9 step 6 (Q172): the owner's final acceptance checklist maps each item to its evidence; the true clean-clone run is never marked PASS here. | test_setup_files.Traceability.test_acceptance_checklist | PASS |
| Q181 | Q181: only the platform skips documented in docs/PLATFORMS.md are accepted; any other skip fails the acceptance checklist. | test_setup_files.Traceability.test_only_documented_platform_skips | PASS |
| Q172 | Q172: manual checks keep their recorded status (never PASS by default). | test_setup_files.Traceability.test_manual_checks_not_verified | PASS |
| Q52, §14 | Q52, §14 "Performance validation": a one-run smoke check of the tool. | test_setup_files.Benchmark.test_benchmark_report | PASS |

## Stage 9: Windows, Linux and macOS portability (Q178-Q182)

| Spec § / decision | Requirement (quoted or decision) | Test | Status |
|---|---|---|---|
| Q181 | Q181 / owner requirement: files are read and written as UTF-8 on every OS, never with the platform's default code page. | test_portability.SourceRules.test_text_files_opened_as_utf8 | PASS |
| Q180, Q181 | Q180, Q181: no shell or /dev/null assumptions in code or tests. | test_portability.SourceRules.test_no_posix_shell_assumptions | PASS |
| Q180 | Q180: setup is a Python script, not a shell script. | test_portability.SourceRules.test_setup_script_is_python | PASS |
| Q179 | Q179: .gitattributes makes every checkout byte-identical, so the approved script digest and the byte-exact fixtures match on Windows. | test_portability.LineEndings.test_byte_exact_files_never_converted | PASS |
| Q179 | Q179: .gitattributes makes every checkout byte-identical, so the approved script digest and the byte-exact fixtures match on Windows. | test_portability.LineEndings.test_images_binary | PASS |
| Q179 | Q179: .gitattributes makes every checkout byte-identical, so the approved script digest and the byte-exact fixtures match on Windows. | test_portability.LineEndings.test_other_text_checked_out_with_lf | PASS |
| Q179 | Q179: the working copy of the approved script has the digest in the policy (it would not if Git converted it to CRLF). | test_portability.LineEndings.test_counter_digest_matches_policy | PASS |
| Q181 | Q181, owner requirement (same behaviour on every OS): the CLIs write UTF-8 even when the platform's stream encoding is a legacy code page, as for a redirected stream on Windows. PYTHONIOENCODING=cp1252 simulates that. | test_portability.CliOutput.test_browser_error_message_is_utf8 | PASS |
| Q181 | Q181, owner requirement (same behaviour on every OS): the CLIs write UTF-8 even when the platform's stream encoding is a legacy code page, as for a redirected stream on Windows. PYTHONIOENCODING=cp1252 simulates that. | test_portability.CliOutput.test_converter_error_message_is_utf8 | PASS |
| Q180 | Q180: the README security demos are prepared by one Python command on every OS (no rm/cp/printf/shasum). | test_portability.DemoSetup.test_demo_setup | PASS |
| Q181 | Q181: temporary Git repositories are removed on every OS. Git marks its object files read-only, which Windows refuses to delete; the cleanup makes only those files writable and retries. Any other cleanup error is raised. | test_portability.GitRepoCleanup.test_read_only_git_object_retried | PASS |
| Q181 | Q181: temporary Git repositories are removed on every OS. Git marks its object files read-only, which Windows refuses to delete; the cleanup makes only those files writable and retries. Any other cleanup error is raised. | test_portability.GitRepoCleanup.test_other_read_only_file_raises | PASS |
| Q181 | Q181: temporary Git repositories are removed on every OS. Git marks its object files read-only, which Windows refuses to delete; the cleanup makes only those files writable and retries. Any other cleanup error is raised. | test_portability.GitRepoCleanup.test_other_errors_raise | PASS |
| Q181 | Q181: temporary Git repositories are removed on every OS. Git marks its object files read-only, which Windows refuses to delete; the cleanup makes only those files writable and retries. Any other cleanup error is raised. | test_portability.GitRepoCleanup.test_whole_repository_removed | PASS |
| R9-2 | Review finding (R9-20): every README code block that uses demo-out/ creates it first with tools/demo_setup.py, so each example works on its own in a fresh checkout. | test_portability.ReadmeExamples.test_demo_out_blocks_are_self_contained | PASS |
| Q182 | Q182: tools/tk_smoke.py opens the counter page in the real Tk window, clicks "Add one" and sees the count change, on every OS. | test_portability.TkSmoke.test_tk_smoke_tool | PASS |

## Stage 7: real-world corpus (Q159)

| Spec § / decision | Requirement | Check | Status |
|---|---|---|---|
| §13, Q159 | 25 openly licensed public pages (snapshots in git-ignored realworld/) each convert with both parsers to a page that passes the native parser and renders headless | tools/run_corpus.py -> docs/CORPUS.md (last corpus run): 50/50 conversions valid + renders, 0 fallbacks, 2 truncated at the §10 limits | PASS |

## §10 limits: at-limit and over-limit evidence (Q166)

| §10 limit | Component | At-limit (passes) | Over-limit (fails) | Status |
|---|---|---|---|---|
| Native document 1 MiB | parser | test_parser.Limits.test_document_size_at_limit | test_parser.Limits.test_document_size_over_limit | PASS |
| Native document 1 MiB | bundle reader / session | test_limits.Boundaries.test_bundle_document_at_and_over | test_limits.Boundaries.test_bundle_document_at_and_over | PASS |
| Native document 1 MiB | network navigation | test_limits.Boundaries.test_network_document_at_and_over | test_limits.Boundaries.test_network_document_at_and_over | PASS |
| Native document 1 MiB | converter output | test_limits.Boundaries.test_converter_output_at_and_over | test_limits.Boundaries.test_converter_output_at_and_over | PASS |
| Legacy source 4 MiB (bounded input prefix with a truncation report) | converter | test_converter.Limits.test_input_limit | test_converter.Cli.test_oversize_input_prefix_and_truncation_report | PASS |
| 10,000 nodes | parser | test_parser.Limits.test_node_count_at_and_over_limit | test_parser.Limits.test_node_count_at_and_over_limit | PASS |
| 10,000 nodes | host API | test_script.HostApi.test_node_limit | test_script.HostApi.test_node_limit | PASS |
| 10,000 nodes | converter output | test_converter.Limits.test_node_limit_truncation | test_converter.Limits.test_node_limit_truncation | PASS |
| Depth 64 | parser | test_parser.Limits.test_depth_at_and_over_limit | test_parser.Limits.test_depth_at_and_over_limit | PASS |
| Depth 56 headroom (R7-3) | converter | test_limits.Boundaries.test_converter_depth_at_and_over | test_limits.Boundaries.test_converter_depth_at_and_over | PASS |
| 16 attributes (Q64 evidence) | parser | test_parser.Limits.test_attribute_count_at_and_over_limit | test_parser.Limits.test_attribute_count_at_and_over_limit | PASS |
| 16 KiB text update | host API | test_script.HostApi.test_text_update_limit | test_script.HostApi.test_text_update_limit | PASS |
| 16 KiB text update | Tk window | test_limits.Boundaries.test_text_update_in_window | test_limits.Boundaries.test_text_update_in_window | PASS |
| 256 KiB per script | script loader | test_script.Integrity.test_per_script_limit | test_script.Integrity.test_per_script_limit | PASS |
| 1 MiB total script | script loader | test_script.Integrity.test_total_limit | test_script.Integrity.test_total_limit | PASS |
| 2 MiB per image | image loader | test_images.Decoder.test_payload_at_and_over_limit | test_images.Decoder.test_payload_at_and_over_limit | PASS |
| 4,096 px per side | image loader | test_images.Decoder.test_side_limit | test_images.Decoder.test_side_limit | PASS |
| 8 million px per image | image loader | test_images.Decoder.test_pixel_limit | test_images.Decoder.test_pixel_limit | PASS |
| Final bitmap side/pixels (Q79) | image loader | test_images.DisplayBitmaps.test_final_bitmap_limits | test_images.DisplayBitmaps.test_final_bitmap_limits | PASS |
| 32 distinct loads | image budget | test_images.Budget.test_load_count_at_and_over_limit | test_images.Budget.test_load_count_at_and_over_limit | PASS |
| 16 MiB payload | image budget | test_images.Budget.test_payload_budget_at_and_over_limit | test_images.Budget.test_payload_budget_at_and_over_limit | PASS |
| 24 million decoded px | image budget | test_images.Budget.test_decoded_pixel_budget | test_images.Budget.test_decoded_pixel_budget | PASS |
| 24 million display px (Q82) | image budget | test_images.DisplayBitmaps.test_display_pixel_cap | test_images.DisplayBitmaps.test_display_pixel_cap | PASS |
| 5 s deadline (below 4.9 s / exactly 5.0 s / over 5.1 s) | HTTP client | test_limits.Boundaries.test_deadline_below | test_limits.Boundaries.test_deadline_over | PASS |
| 5 s deadline, exact 5.0 s cutoff | HTTP client | test_limits.Boundaries.test_deadline_below | test_limits.Boundaries.test_deadline_exactly | PASS |
| 64 KiB headers (Q114) | HTTP client | test_http.ResponseFraming.test_header_cap | test_http.ResponseFraming.test_header_cap | PASS |
| Response body bounded reads (Q32, R2) | HTTP client | test_http.ResponseFraming.test_body_limit | test_http.ResponseFraming.test_body_limit | PASS |
| 1 MiB policy file (Q105) | policy | test_policy.JsonAndLimits.test_size_at_and_over_limit | test_policy.JsonAndLimits.test_size_at_and_over_limit | PASS |
| Cookie caps (Q121) | cookie jar | test_cookies.Caps.test_per_origin_cap | test_cookies.Caps.test_header_cap | PASS |
| Cookie field 4 KiB (Q121) | cookie jar | test_cookies.Parsing.test_field_cap | test_cookies.Parsing.test_field_cap | PASS |
| Cookie Max-Age 400 days (R9-20) | cookie jar | test_cookies.Expiry.test_max_age_at_and_over_cap | test_cookies.Expiry.test_huge_max_age_capped | PASS |
| Title 1,024 chars (R7-1) | converter | test_limits.Boundaries.test_converter_title_at_and_over | test_limits.Boundaries.test_converter_title_at_and_over | PASS |

## Final acceptance checklist (Stage 9)

| Item | Evidence | Status |
|---|---|---|
| Required layout: `html598`, `converter`, `vendor/WBE_PIN`, `examples`, `tests/pages`, `tests/legacy`, `tests/TRACEABILITY.md`, `docs/DESIGN.md`, `docs/DECISIONS.md`, `README.md` (`vendor/wbe/` is fetched by `tools/fetch_wbe.py`, Q169, Q180) | files in the repository | PASS |
| `python -m unittest discover -v` with 0 failures, 0 errors, and no skips other than the platform-specific ones in `docs/PLATFORMS.md` (Q181) | the stage sections above; `docs/FINAL_RUN.txt` | PASS |
| Coverage report for `html598/` and `converter/` with uncovered lines justified (Q173-Q176) | `docs/COVERAGE.md` gap table | PASS |
| More than 20 real pages converted (Q159) | Stage 7 real-world corpus row; `docs/CORPUS.md` | PASS |
| Security demos record the expected diagnostic and exit code next to the observed result | README "Security demos" table | PASS |
| README "Sharing preference" line completed by the author (one YES or NO line) | README.md | PASS |
| DESIGN.md §14 Result column and Appendix A observed results | `docs/DESIGN.md` §14 table and Appendix A | PASS |
| Everything not verified is listed | Manual checks section below; README "Not verified" | PASS |
| README steps exactly as written on a true clean clone of an approved commit | needs an approved commit; the fresh-copy run is reported separately | NOT VERIFIED |

## Manual checks

| Spec § / decision | Check | Test | Status |
|---|---|---|---|
| §11, Q66-Q91 | Human sees the Stage 3 demo page and images in the Tk window on the Mac (screenshots can confirm layout and image rendering) | manual, owner | NOT VERIFIED |
| Q89 | Trackpad scrolling (Tk 9 `<TouchpadScroll>`) works on the Mac | manual, hands-on, owner | NOT VERIFIED |
| §12, §14 scenario 1 | The approved counter advances when clicked, judged by eye in the Tk window | manual, owner | NOT VERIFIED |
| §8, Q119, Q120 | Live HTTPS form POST to a real server | manual, live network | NOT VERIFIED |
| §8, Q81, Q124 | Live image loading over HTTPS in the Tk window | manual, live network | NOT VERIFIED |
| §13, Q159 | Converted corpus pages viewed in the Tk window | manual, owner | NOT VERIFIED |
| App. A, Stage 9 | README steps on a true clean clone of an approved commit | manual, needs an approved commit | NOT VERIFIED |
