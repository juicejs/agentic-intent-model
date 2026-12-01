# The site

`build.mjs` builds <https://intentmodel.org> from the files of this repository into `_site/`. GitHub Actions runs it on every push to `master` (`.github/workflows/pages.yml`) and publishes the result with GitHub Pages.

```bash
cd site && npm ci && cd ..
node site/build.mjs
python3 -m http.server 4173 --directory _site
```

What the build does:

- **Copies every published file as it is.** `specification.md` and every `.aim` file keep their bytes, so the canonical address <https://intentmodel.org/specification.md> serves the specification itself. The build stops if that copy differs.
- **Adds a page for each `.md` and each `.aim` file.** A `.aim` page shows the source with its lines numbered, and every `[verb](aim:…)` token links to the node, row or requirement it names when that is found in the same example.
- **Puts the landing page together from `README.md` and chapter 2 of the specification**: the paragraph that says what AIM is, the sections *Why AIM*, *File format at a glance*, *The roles*, *Meet Amy* and the newest *What's new*, and the five models with the words they were made from. A section that is missing is left out with a warning.
- **Draws pictures of each model** (`pictures.mjs`), from what its files declare and nothing else:
  - the *relation graph* of an intent: its facets, the edges it declares with their verbs, the `refs` and `holds` its Schemas derive, and a ✓ line on a node for each requirement it satisfies;
  - the *lifecycle* of each State: its states and moves, with the operation behind each move;
  - the *tree* of the intents of an example, by `parent` and namespace.

  They are plain SVG with a link on every box, so they read without a script. They stand on each intent's page, on each example's page and on the landing page.
- **Explains shared knowledge on the landing page in the specification's own sentences**: who said each line (chapters 1 and 6, with an entry of the diary) and the context of a node (chapter 10, with its five parts and its worked example drawn as a figure).
- **Lists the examples** from the folders under `examples/`: the version from each `AGENTS.md`, the summary from the root intent, the counts from the headings.
- **Links `§` references** to the specification in the documents that cite the current numbers (`specification.md`, `reference/diagnostics.md`, `reference/diagnostic-codes.md`, `guides/modelling.md`). Proposals and older examples cite the numbers of their own version and are left alone.
- **Checks every link between pages** and reports the ones that lead nowhere.

Nothing under `site/` holds text of the language. The pages are a projection of the repository: change the source and build again. `assets/` holds the stylesheet, the script and the icon.
