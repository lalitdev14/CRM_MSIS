# MSIS + ITP pages for Django CMS

Two pages for Django CMS, each pasted into a **Snippet** plugin:

| Page | No-upload snippet | Snippet + uploaded files |
|------|-------------------|--------------------------|
| MSIS landing page | `standalone/msis-snippet.html` | `msis-snippet.html` with `assets/msis-cms.css`, `assets/msis-cms.js`, `assets/images/` |
| ITP course page   | `standalone/itp-snippet.html`  | `itp-snippet.html` with `assets/msis-cms.css`, `assets/itp-cms.css`, `assets/itp-cms.js` |

**Full-page versions** (`standalone/msis-fullpage-snippet.html`, `standalone/itp-fullpage-snippet.html`):
the whole redesign with its own header, side menu and footer. They hide everything the site
template draws around the snippet (header, menus, sidebar, footer) and keep the Django CMS toolbar.
Add them the same way. Use either the full-page or the in-column version on a page, not both.

The snippets hold **page content only**. The CMS template supplies the department header,
side menu and footer. Every CSS rule is scoped to `.msis-page`, so the snippets cannot
change the rest of the site.

## Page tree

Links between the two pages are relative, so nothing needs filling in:

1. Create the MSIS page anywhere in the tree.
2. Create the ITP page **next to the MSIS page** (both under MSIS), with the slug `itp`.
   The MSIS page is `.../masters-of-science-in-information-systems-msis/program-overview/`.

The MSIS page links to `../itp/`, and the ITP page links back with `../program-overview/`.

## Add a page (no uploads)

1. **Django administration → Snippets → Add Snippet.** Name it (e.g. "MSIS redesign"),
   paste the whole of `standalone/msis-snippet.html` into **HTML**, leave **Template**
   empty and save.
2. Open the MSIS page, switch to **Structure**, click **+** on the content placeholder,
   choose **Snippet** and pick "MSIS redesign". Check it, then publish.
3. Repeat with `standalone/itp-snippet.html` on the ITP page.

Use the Snippet plugin, not the Text plugin: the text editor strips `<style>` and
`<script>`, which removes the design and the interactive parts.

## Photos

The snippets carry no images. Cards show initials until a photo is added. Each card that
can take a photo has a comment directly above it starting with `PHOTO:`:

- **Advisor and leadership cards (HTML):** upload the image, put its URL in the `src` of the
  `<img>` line inside the comment, and use that line instead of the initials box below it.
- **Alumni, faculty and student lists (script):** paste the URL between the quotes of
  `photo:""` on the line below the comment.

## With uploaded files (smaller pages)

Upload the `assets/` folder somewhere the site serves files from (e.g. `/static/msis`),
then replace `__ASSET_BASE__` in `msis-snippet.html` / `itp-snippet.html` with that URL
(no trailing slash) and paste the snippet as above.

## What to check on a test page

- **Scripts run:** course search and filters, the Stern / Courant bar, the advisor finder,
  the trend tabs and the ITP project steps respond to clicks.
- **Look:** NYU Perstare headings and violet accents. If the font cannot load, the page
  falls back to Archivo / Inter.
- **Width:** content fits the CMS content column without a sideways scrollbar.

## Preview locally

Open `preview/msis.html` or `preview/itp.html`: each shows a snippet inside a stand-in CMS
page whose own styles deliberately clash, to show the snippets stay isolated.

## Regenerating

These files are generated from the site in the MSIS_Redesign repo. Copy this repo's
`build.py` and `README.md` into a `cms-ready/` folder at the root of that site, run
`python3 cms-ready/build.py`, and copy the generated files back here.
