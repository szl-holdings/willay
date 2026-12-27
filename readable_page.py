"""Offline static HTML display for the bounded Willay readable evidence flow."""
import html
import json
import sys

from evidence_flow import MAX_BYTES, check_flow
from readable_flow import ReadableError, lower_readable

MAX_HTML_BYTES = 2 * 1024 * 1024

# All CSS, SVG decoration and copy are local, static source.
_HEAD = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>Willay evidence page</title>
<style>
:root{color-scheme:light;--paper:#fffaf0;--ink:#20262d;--cord:#785c36}
*{box-sizing:border-box}
body{margin:0;background:var(--paper);color:var(--ink);font:1rem/1.6 system-ui,sans-serif}
main{max-width:72rem;margin:auto;padding:clamp(1rem,3vw,2.5rem)}
h1,h2,h3{line-height:1.25;overflow-wrap:anywhere}
h1{font-size:clamp(1.75rem,4vw,2.5rem)}
h3{font-size:1.1rem;margin-top:0}
a{color:#194e72;text-decoration:underline}
a:focus-visible{outline:3px solid #194e72;outline-offset:3px}
.card{background:white;border:1px solid #826d4d;border-radius:.6rem;padding:1rem;margin:0 0 1rem;overflow-wrap:anywhere}
.state{font-weight:700;border-left:.5rem solid var(--cord)}
.warning{background:#fff3db;border-left:.5rem solid #825600}
.graph{list-style:none;margin:0;padding:0 0 0 .75rem;border-left:.25rem solid var(--cord)}
.graph>.card{position:relative;margin-left:1.25rem}
.connector{position:absolute;left:-1.5rem;top:1rem;width:1.5rem;height:1.5rem;color:var(--cord)}
.refs,.labels{padding-left:1.5rem}
.outputs{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,16rem),1fr));gap:1rem}
.outputs>.card{margin:0}
.meta{font-size:.9rem;overflow-wrap:anywhere}
code{font:inherit;font-family:ui-monospace,monospace;overflow-wrap:anywhere}
</style></head><body><main>
<header><h1>Willay evidence page</h1><p>Declared sources, connected records, readable outputs. Static, local display only.</p></header>
"""
_TAIL = "</main></body></html>\n"
_EDGE = (
    '<svg class="connector" aria-hidden="true" focusable="false" viewBox="0 0 24 24">'
    '<path d="M1 0 V12 H23" fill="none" stroke="currentColor" stroke-width="2"/>'
    '<circle cx="22" cy="12" r="2" fill="currentColor"/></svg>'
)
_AUTHORITY = (
    '<section class="card" aria-labelledby="authority"><h2 id="authority">Authority</h2>'
    '<p>These are structural labels, not confirmation of factual claims.</p>'
    '<ul><li>Measurement verified: <strong>false</strong></li>'
    '<li>Proof verified: <strong>false</strong></li>'
    '<li>Production authority: <strong>false</strong></li></ul></section>'
)
_NOTE = (
    '<p class="meta">Modern linked records and readable pages are design analogies, '
    'not historical glyphs, translation, decipherment or a reconstruction of either '
    'Andean khipu or Maya codices. Source identifiers may be sensitive.</p>'
)


def _esc(value):
    return html.escape(value, quote=True)


def _link(name):
    safe = _esc(name)
    return f'<a href="#node-{safe}"><code>{safe}</code></a>'


def _labels(values):
    # Caller-controlled strings have already passed the exact checker; still escape.
    return '<ul class="labels">' + ''.join(
        f'<li>{_esc(value)} (declared)</li>' for value in values
    ) + '</ul>'


def _hold(reason, line=None):
    # No source line or identifier is echoed in a HOLD document.
    detail = f'<p>Reason: <code>{_esc(reason)}</code></p>'
    if type(line) is int:
        detail += f'<p>Source line: {line}</p>'
    body = ('<section role="status" class="card warning"><h2>HOLD</h2>'
            '<p>Input could not be displayed as a checked graph.</p>' +
            detail + '</section>' + _AUTHORITY + _NOTE)
    return "HOLD", (_HEAD + body + _TAIL).encode("utf-8")


def render_readable_html(raw):
    """Return (status, UTF-8 HTML bytes); never perform retrieval or execution."""
    try:
        lowered = lower_readable(raw)
    except ReadableError as err:
        return _hold(err.reason, err.line)
    checked = check_flow(lowered)
    if checked["status"] != "STATIC_CHECKED_UNQUALIFIED":
        return _hold(checked["reason"])
    # Use only the exact canonical, accepted IR.
    doc = json.loads(lowered)
    parts = [
        '<section role="status" class="card state"><h2>Static checked, unqualified</h2>'
        '<p>Graph structure checked; not production readiness or truth.</p></section>',
        '<section aria-labelledby="graph"><h2 id="graph">Record connections</h2>'
        '<p>Each source declares a label. Links and joins point to earlier records.</p>'
        '<ol class="graph" aria-label="Records in dependency order">',
    ]
    for item in doc["inputs"]:
        name = _esc(item["id"])
        label = item["label"]
        unavailable = label == "Unavailable"
        classes = "card warning" if unavailable else "card"
        parts.append(
            f'<li class="{classes}" id="node-{name}">{_EDGE}'
            f'<h3>Source <code>{name}</code></h3><p>Declared label: '
            f'<strong>{_esc(label)}</strong></p>' +
            ('<p>Unavailable evidence; do not treat it as present.</p>' if unavailable else '') +
            '</li>'
        )
    for node in doc["nodes"]:
        name = _esc(node["id"])
        op = "Link" if node["op"] == "alias" else "Join"
        refs = ''.join(f'<li>{_link(ref)}</li>' for ref in node["refs"])
        parts.append(
            f'<li class="card" id="node-{name}">{_EDGE}<h3>{op} <code>{name}</code></h3>'
            f'<p>Earlier records:</p><ul class="refs">{refs}</ul></li>'
        )
    parts.append('</ol></section><section aria-labelledby="outputs">'
                 '<h2 id="outputs">Output pages</h2><div class="outputs">')
    for output in checked["outputs"]:
        unavailable = output["contains_unavailable"]
        classes = "card warning" if unavailable else "card"
        availability = ("Contains Unavailable: yes. Missing evidence remains visible."
                        if unavailable else "Contains Unavailable: no. This is not verification.")
        parts.append(
            f'<article class="{classes}"><h3>Show {_link(output["id"])}</h3>'
            f'<p><strong>{availability}</strong></p><p>Reachable declared labels:</p>'
            f'{_labels(output["source_labels"])}</article>'
        )
    parts.extend(['</div></section>', _AUTHORITY,
                  f'<p class="meta">Canonical IR SHA-256: <code>{_esc(checked["ir_sha256"])}</code></p>',
                  _NOTE])
    page = (_HEAD + ''.join(parts) + _TAIL).encode("utf-8")
    if len(page) > MAX_HTML_BYTES:
        return _hold("DISPLAY_BYTE_LIMIT")
    return "STATIC_CHECKED_UNQUALIFIED", page


def main():
    # Read only stdin, and cap the input before parsing.
    if len(sys.argv) != 1:
        status, page = _hold("STDIN_ONLY")
    else:
        try:
            status, page = render_readable_html(sys.stdin.buffer.read(MAX_BYTES + 1))
        except OSError:
            status, page = _hold("INPUT_UNAVAILABLE")
    sys.stdout.buffer.write(page)
    return 0 if status == "STATIC_CHECKED_UNQUALIFIED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
