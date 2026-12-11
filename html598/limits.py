"""The single source of limits (Decision Q163).

Spec §10: "The parser, converter, host API, and renderer share the schema and
limits below." Components read these names at the point of use
(``limits.NAME``), so a value changed here changes every component that
enforces it. Limits with different purposes keep separate names even when
their values match (Q163).
"""
KIB = 1024
MIB = 1024 * KIB

# -- §10 "Input and output" ------------------------------------------------
NATIVE_DOCUMENT_BYTES = 1 * MIB        # parser, bundle reader, navigation body, converter output
LEGACY_SOURCE_BYTES = 4 * MIB          # converter input (Q46: first 4 MiB converted)

# -- §10 "Native tree" ------------------------------------------------------
NATIVE_MAX_NODES = 10_000              # parser, host API (Q38), converter output
NATIVE_MAX_DEPTH = 64                  # parser (root depth 1, Q21, Q57)
NATIVE_MAX_ATTRIBUTES = 16             # parser (Q64)

# -- §10 "Text updates and scripts" ----------------------------------------
TEXT_UPDATE_BYTES = 16 * KIB           # ui.setText, UTF-8
SCRIPT_BYTES = 256 * KIB               # per bundled script
SCRIPT_TOTAL_BYTES = 1 * MIB           # all approved script source per navigation

# -- §10 "Image payload" -----------------------------------------------------
IMAGE_PAYLOAD_BYTES = 2 * MIB          # per image
IMAGE_MAX_SIDE = 4096                  # pixels per side (decoded and final bitmap, Q79)
IMAGE_MAX_PIXELS = 8_000_000           # per decoded image and final bitmap (Q79)

# -- §10 "Image budget" (per navigation) -------------------------------------
IMAGE_MAX_LOADS = 32                   # distinct attempts, failures included (Q82)
IMAGE_TOTAL_PAYLOAD_BYTES = 16 * MIB   # bytes consumed by the reader (R2, R5-1)
IMAGE_DECODED_PIXELS = 24_000_000      # decoded source pixels
IMAGE_DISPLAY_PIXELS = 24_000_000      # retained display bitmaps (Q82, R1)

# -- §10 "Network deadline" ---------------------------------------------------
REQUEST_DEADLINE_SECONDS = 5           # one monotonic deadline per request (Q113)

# -- Approved limits that are not in §10 --------------------------------------
RESPONSE_HEADER_BYTES = 64 * KIB       # status line + headers (Q114)
CHUNK_LINE_BYTES = 4096                # per chunk-size / trailer line (Q161)
DNS_OUTSTANDING = 4                    # concurrent DNS lookups (Q113)
IMAGE_WORKER_QUEUE = 32                # background image jobs (Q124)
COOKIE_FIELD_BYTES = 4096              # per Set-Cookie field (Q121)
COOKIES_PER_ORIGIN = 16                # (Q121)
COOKIES_PER_SESSION = 256              # (Q121)
COOKIE_HEADER_BYTES = 8192             # per outgoing Cookie header (Q121)
COOKIE_MAX_AGE_SECONDS = 400 * 24 * 3600   # Max-Age cap, RFC 6265bis (R9-20)
POLICY_FILE_BYTES = 1 * MIB            # installed policy, checked before parsing (Q105)
BROKER_LOG_ENTRIES = 256               # bounded in-memory log (Q120)
CONVERTER_TITLE_CHARS = 1024           # converted page titles (R7-1)
CONVERTER_LEGACY_DEPTH = 56            # legacy nesting headroom for repair (R7-3)
