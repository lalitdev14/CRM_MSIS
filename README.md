# MSIS + ITP pages for Django CMS

Two pages, ready to paste into Django CMS as a test:

| Page | Snippet to paste | Needs these files |
|------|------------------|-------------------|
| MSIS landing page | `msis-snippet.html` | `assets/msis-cms.css`, `assets/msis-cms.js`, `assets/images/` |
| ITP course page   | `itp-snippet.html`  | `assets/msis-cms.css`, `assets/itp-cms.css`, `assets/itp-cms.js` |

The snippets hold **page content only**. The Courant header, the side menu and the footer
are left out, because the CMS site already provides them (and the soft root menu replaces
our side menu). In-page tabs (Overview, Why Now, ...) stay at the top of each page.

**Safe to drop into the site:** every CSS rule is scoped to `.msis-page`, so these styles
cannot change the department's header, footer or other pages. Dark-mode rules are removed
so the content always matches a light CMS theme.

## Quickest: no uploads (`standalone/`)

If your CMS admin has **Snippets** but no media library (Filer), use the files in
`standalone/`. Each one has the styles, scripts and photos built in, so nothing needs
uploading.

1. In **Django administration → Snippets → Add**, give it a name (e.g. "MSIS page").
2. Open `standalone/msis-snippet.html` in a text editor and replace the page URLs:
   `__MSIS_URL__`, `__ITP_URL__`, `__STUDENTS_URL__` (use `#` if the page doesn't exist yet).
3. Paste the whole file into the snippet's **HTML** field and save.
4. Open the page in the CMS, switch to **Structure**, click **+** on the content
   placeholder, choose **Snippet** and pick "MSIS page". Save, check it, then publish.
5. Repeat with `standalone/itp-snippet.html` for the ITP page.

To change a photo later, rebuild with `build.py` (photos are embedded when it runs).

## With uploads (smaller pages)

## 1. Upload the assets

Upload the whole `assets/` folder somewhere the site serves files from, for example:

- the project's static folder, served at `/static/msis/`, or
- django-filer / the media folder, e.g. `/media/msis/`.

Note the URL of that folder, e.g. `/static/msis`. This is your **asset base**.

## 2. Set up the pages in the page tree

1. Create a page **MSIS** and, in its advanced settings, tick **Soft root**.
2. Under it, create **ITP Capstone** (and later Current Students, etc.).
3. Note each page's URL, e.g. `/msis/` and `/msis/itp/`.

## 3. Fill in the placeholders

Open each snippet in a text editor and replace these tokens (find and replace all):

| Token | Replace with | Example |
|-------|--------------|---------|
| `__ASSET_BASE__`   | URL of the uploaded assets folder (no trailing slash) | `/static/msis` |
| `__MSIS_URL__`     | URL of the MSIS CMS page | `/msis/` |
| `__ITP_URL__`      | URL of the ITP CMS page | `/msis/itp/` |
| `__STUDENTS_URL__` | URL of the student profiles page (or `#` for now) | `/msis/students/` |

Only the two snippet files need editing. The `.js` files read the asset base and ITP URL
from the snippet's wrapper (`data-asset-base`, `data-itp-url`), so they need no changes.

Tip: if the Snippet plugin renders Django templates on your site, you can use
`{% static 'msis/msis-cms.css' %}`-style tags instead of the asset base token.

## 4. Paste into the page

1. Edit the MSIS page, add a **Snippet** plugin (`djangocms-snippet`) to the main content
   placeholder, and paste the whole edited `msis-snippet.html` into it.
2. Do the same on the ITP page with `itp-snippet.html`.
3. Publish and check the page.

Use the Snippet plugin, not the Text (CKEditor) plugin: the text editor strips `<script>`
tags and rewrites HTML, which breaks the interactive parts.

## 5. What to check on the test pages

- **Scripts run:** course search and filters, the Stern / Courant bar, the advisor finder,
  the trend tabs and the ITP project steps should all respond to clicks.
  If nothing responds, the site is stripping scripts.
- **Look:** headings in Open Sans, red and purple accents, photos showing.
  If fonts differ, the site may block Google Fonts; the page then uses Helvetica / Arial.
- **Width:** content should fit the CMS content column without a sideways scrollbar.
- **Editing:** content is raw HTML in the snippet, so text edits mean editing that HTML.

## Preview locally

Open `preview/msis.html` or `preview/itp.html` in a browser. Each shows a snippet inside a
stand-in CMS page whose own styles deliberately clash (serif font, green links, blue
headings) to prove the snippets stay isolated.

## Regenerating

These files are generated from the full site in the MSIS_Redesign repo
(https://github.com/lalitdev14/MSIS_Redesign). To regenerate after changing that site,
copy this repo's contents into a `cms-ready/` folder at the root of MSIS_Redesign and run:

```bash
python3 cms-ready/build.py
```

then copy the updated files back here.
