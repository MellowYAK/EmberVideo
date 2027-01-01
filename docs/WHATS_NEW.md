# What's new: a picture and a text for every feature

The page "What's new and versions" and the update card show what changed in each version. Every new feature adds two files in the same commit:

- `assets/whats-new/<id>.webp`: a picture, 1280x720, under 150 KB. A screenshot of the English interface where the new part is clear. No private data and no names or faces of real people. A feature that cannot be photographed may have a drawing or no picture.
- `assets/whats-new/<id>.json`: `id`, `version` ("next" until release), `kind` (`new`, `better` or `fixed`), `order`, `title` (up to 60 characters) and `text` (up to 300) in `en`, `ru` and `he`, and an optional `link` inside the studio.

Run the release script with the Python of Ember's `.venv`, because it needs the installed packages. At release, after the version and the texts of `release-notes.json` are set, run `python scripts/stamp_whats_new.py <version> <date>`. It writes the version on the new features and adds them to `release-notes.json`, so that people see them in the update card before they install.
