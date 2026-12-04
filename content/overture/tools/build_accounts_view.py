#!/usr/bin/env python3
"""Build the Overture TikTok accounts view.

Reads content/overture/accounts/accounts.json and writes
content/overture/accounts/index.html: one self-contained page, inline CSS,
no JavaScript and no external requests. Every value from the data is
HTML-escaped. Rerun after any change to accounts.json; never edit the
HTML by hand.

Usage: python3 content/overture/tools/build_accounts_view.py
"""
import html
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ACCOUNTS_DIR = os.path.normpath(os.path.join(HERE, '..', 'accounts'))
DATA = os.path.join(ACCOUNTS_DIR, 'accounts.json')
OUT = os.path.join(ACCOUNTS_DIR, 'index.html')

TITLE = 'Overture TikTok accounts'
INTRO = ('Who each account is for, the job it does for them and what it posts. '
         'Each account owns one audience, one energy level and its own pieces, '
         'so the same hook never reaches the same people twice.')
FOOTNOTE = ('Images are for internal planning only: Unsplash stock photos of real '
            'people, plus a supplied painting for the violinist. Don’t use them '
            'on TikTok or as profile pictures. Handles marked TBC are suggestions.')

# Persona fields, in display order: (key, label, extra CSS class)
PERSONA_FIELDS = [
    ('about', 'Who they are', ''),
    ('morning', 'Mornings now', ''),
    ('job', 'The job, in their words', ''),
    ('frustrations', 'Frustrations', ''),
    ('tiktok', 'On TikTok', ''),
    ('stops', 'What stops their scroll', ''),
    ('objections', 'Objections to paying', ''),
    ('fit', 'Where Overture fits', ''),
    ('voice', 'Account voice', ''),
    ('hook', 'Hook to test first', 'serif'),
]


def text(value):
    """A data value as display text: None and missing become empty, never 'None'."""
    if value is None:
        return ''
    return str(value).strip()


def esc(value):
    return html.escape(text(value), quote=True)


def image_html(acc, cls):
    """The account's image, or a plain placeholder box when the file isn't there."""
    rel = text(acc.get('image'))
    alt = 'Persona image for ' + text(acc.get('account'))
    if rel and os.path.isfile(os.path.join(ACCOUNTS_DIR, rel)):
        return '<img class="%s" src="%s" alt="%s" loading="lazy">' % (cls, esc(rel), html.escape(alt, quote=True))
    return '<div class="%s placeholder" role="img" aria-label="%s">Image to come</div>' % (
        cls, html.escape(alt + ' (not supplied yet)', quote=True))


def table_row(acc):
    credit = text(acc.get('image_credit'))
    label = text(acc.get('label'))
    handle = text(acc.get('handle'))
    sub = ''.join('<span class="sub">%s</span>' % html.escape(s) for s in (label, handle) if s)
    job = text(acc.get('job'))
    energy = text(acc.get('energy'))
    cells = [
        '<td class="c-photo" data-label="Persona">%s%s</td>' % (
            image_html(acc, 'thumb'),
            '<span class="credit">%s</span>' % html.escape(credit) if credit else ''),
        '<td class="c-account" data-label="Account"><strong>%s</strong>%s</td>' % (esc(acc.get('account')), sub),
        '<td data-label="Who it’s for">%s</td>' % esc(acc.get('who')),
        '<td data-label="Job, in their words">%s</td>' % (
            '<span class="serif">“%s”</span>' % html.escape(job) if job else ''),
        '<td data-label="Energy">%s</td>' % (
            '<span class="pill">%s</span>' % html.escape(energy) if energy else ''),
        '<td data-label="Lead pieces">%s</td>' % esc(acc.get('pieces')),
        '<td data-label="Core formats">%s</td>' % esc(acc.get('formats')),
    ]
    return '<tr>%s</tr>' % ''.join(cells)


def persona_card(acc):
    p = acc.get('persona') or {}
    name = text(p.get('persona'))
    age = text(p.get('age'))
    heading = name + (', ' + age if age else '')
    fields = []
    for key, label, cls in PERSONA_FIELDS:
        value = text(p.get(key))
        if not value:
            continue
        fields.append('<div class="field"><dt>%s</dt><dd%s>%s</dd></div>' % (
            html.escape(label), ' class="%s"' % cls if cls else '', html.escape(value)))
    role = text(p.get('role'))
    headline = text(p.get('headline'))
    return ''.join([
        '<article class="persona">',
        '<div class="persona-head">',
        image_html(acc, 'portrait'),
        '<div>',
        '<span class="sub">%s</span>' % esc(acc.get('account')),
        '<h3>%s</h3>' % html.escape(heading) if heading else '',
        '<p class="role">%s</p>' % html.escape(role) if role else '',
        '<p class="headline">%s</p>' % html.escape(headline) if headline else '',
        '</div></div>',
        '<dl class="fields">%s</dl>' % ''.join(fields) if fields else '',
        '</article>',
    ])


CSS = """
:root {
  --bg: #f7f6f2; --surface: #ffffff; --ink: #1d1f24; --muted: #6b6f78; --line: #e2e0da;
  --pill: #ece9e1; --pill-ink: #3c3f46; --accent: #8a5a2b;
  --serif: Georgia, 'Times New Roman', serif;
  --sans: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;
}
@media (prefers-color-scheme: dark) {
  :root {
    --bg: #15171b; --surface: #1d2026; --ink: #ecebe6; --muted: #9a9ea8; --line: #2e323a;
    --pill: #2c3038; --pill-ink: #dcdad3; --accent: #d9a46b;
  }
}
* { box-sizing: border-box; }
body { margin: 0; background: var(--bg); color: var(--ink); font: 15px/1.5 var(--sans); }
main { max-width: 1280px; margin: 0 auto; padding: 32px 16px 48px; }
h1 { font: 600 28px/1.2 var(--serif); margin: 0 0 8px; }
.intro { color: var(--muted); max-width: 70ch; margin: 0 0 28px; }
h2 { font: 600 21px/1.3 var(--serif); margin: 40px 0 16px; }
h3 { font-size: 18px; margin: 2px 0; }
.sub, .credit { display: block; color: var(--muted); font-size: 12.5px; line-height: 1.4; }
.credit { margin-top: 6px; font-size: 11.5px; }
.serif { font-family: var(--serif); }
.table-wrap { overflow-x: auto; border: 1px solid var(--line); border-radius: 12px; background: var(--surface); }
table { border-collapse: collapse; width: 100%; min-width: 1000px; }
th, td { text-align: left; vertical-align: top; padding: 14px 12px; border-bottom: 1px solid var(--line); }
th { font-size: 12px; font-weight: 600; color: var(--muted); text-transform: uppercase; letter-spacing: .04em; background: var(--surface); }
tbody tr:last-child td { border-bottom: 0; }
.c-photo { width: 152px; }
.c-account strong { display: block; margin-bottom: 2px; overflow-wrap: break-word; }
.thumb, .portrait { display: block; width: 128px; aspect-ratio: 4 / 5; object-fit: cover; border-radius: 10px; background: var(--pill); }
.portrait { width: 140px; flex: none; }
.placeholder { display: flex; align-items: center; justify-content: center; text-align: center; color: var(--muted); font-size: 12px; border: 1px dashed var(--muted); background: transparent; padding: 8px; }
.pill { display: inline-block; background: var(--pill); color: var(--pill-ink); border-radius: 999px; padding: 2px 10px; font-size: 12.5px; white-space: nowrap; }
.personas { display: grid; gap: 20px; }
.persona { background: var(--surface); border: 1px solid var(--line); border-radius: 12px; padding: 20px; }
.persona-head { display: flex; gap: 18px; align-items: flex-start; margin-bottom: 16px; }
.role { margin: 0 0 6px; color: var(--muted); }
.headline { margin: 0; }
.fields { display: grid; grid-template-columns: 1fr 1fr; gap: 14px 24px; margin: 0; }
.field dt { font-size: 12px; font-weight: 600; color: var(--muted); text-transform: uppercase; letter-spacing: .04em; margin-bottom: 2px; }
.field dd { margin: 0; }
.field dd.serif { font-size: 17px; }
.footnote { color: var(--muted); font-size: 13px; margin-top: 32px; border-top: 1px solid var(--line); padding-top: 14px; }
@media (max-width: 760px) {
  main { padding-top: 24px; }
  .table-wrap { border: 0; background: transparent; overflow: visible; }
  table { min-width: 0; }
  thead { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); }
  table, tbody, tr, td { display: block; }
  tbody { display: grid; gap: 14px; }
  tr { display: grid; grid-template-columns: 112px minmax(0, 1fr); column-gap: 14px; background: var(--surface); border: 1px solid var(--line); border-radius: 12px; padding: 14px; }
  td { grid-column: 2; padding: 0 0 10px; border: 0; }
  td:last-child { padding-bottom: 0; }
  td::before { content: attr(data-label); display: block; font-size: 11px; font-weight: 600; color: var(--muted); text-transform: uppercase; letter-spacing: .04em; }
  td.c-photo { grid-column: 1; grid-row: 1 / span 7; width: auto; padding: 0; }
  td.c-photo::before { display: none; }
  .thumb { width: 112px; }
  .fields { grid-template-columns: 1fr; }
  .persona-head { flex-direction: column; }
}
"""


def build(accounts):
    rows = ''.join(table_row(a) for a in accounts)
    cards = ''.join(persona_card(a) for a in accounts)
    head = ''.join('<th scope="col">%s</th>' % html.escape(h) for h in (
        'Persona', 'Account', 'Who it’s for', 'Job, in their words', 'Energy', 'Lead pieces', 'Core formats'))
    return '\n'.join([
        '<!doctype html>',
        '<html lang="en-GB">',
        '<head>',
        '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        '<meta name="color-scheme" content="light dark">',
        '<title>%s</title>' % html.escape(TITLE),
        '<!-- Generated by content/overture/tools/build_accounts_view.py from accounts.json. Do not edit by hand. -->',
        '<style>%s</style>' % CSS,
        '</head>',
        '<body><main>',
        '<h1>%s</h1>' % html.escape(TITLE),
        '<p class="intro">%s</p>' % html.escape(INTRO),
        '<div class="table-wrap"><table>',
        '<thead><tr>%s</tr></thead>' % head,
        '<tbody>%s</tbody>' % rows,
        '</table></div>',
        '<h2>Personas</h2>',
        '<div class="personas">%s</div>' % cards,
        '<p class="footnote">%s</p>' % html.escape(FOOTNOTE),
        '</main></body>',
        '</html>',
        '',
    ])


def main():
    with open(DATA, encoding='utf-8') as f:
        accounts = json.load(f)
    if not isinstance(accounts, list):
        sys.exit('accounts.json must be a list of accounts')
    page = build(accounts)
    with open(OUT, 'w', encoding='utf-8') as f:
        f.write(page)
    missing = [a.get('image') for a in accounts
               if not os.path.isfile(os.path.join(ACCOUNTS_DIR, text(a.get('image'))))]
    print('wrote %s (%d accounts)' % (os.path.relpath(OUT), len(accounts)))
    if missing:
        print('placeholder shown for missing image(s): ' + ', '.join(text(m) for m in missing))


if __name__ == '__main__':
    main()
