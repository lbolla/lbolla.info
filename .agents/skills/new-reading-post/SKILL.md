---
name: new-reading-post
description: >-
  Automate creating Hugo book and article posts in content/reading/ with full
  frontmatter metadata (title, author, publication-date, cover image, external_url,
  tags). Use whenever the user says they are reading or read a book or article
  (e.g. "I am reading book XYZ", "I'm reading Dune", "I read this article ..."),
  or asks to create a new book or article page.
---

# New Reading Post

Create a ready-to-edit Hugo post in `content/reading/<slug>.md` using the
site's `book` or `article` archetype and populate all frontmatter attributes.

## Workflow

1. **Identify kind and inputs** from the user's message:
   - **Book**: `kind = book` (e.g., `"I am reading book XYZ"`).
   - **Article**: `kind = article` (e.g., `"I am reading article XYZ"` or a URL).
   - Extract any user-provided fields: title, author, URL, tags, rating, or whether it should be published immediately (`--publish`).

2. **Gather complete metadata**:
   - **For books**:
     - Run [create_reading_post.py](./scripts/create_reading_post.py) with `--auto` first, or look up the book via `search_web` if you need a better cover image or want to verify details.
     - Ensure `title`, `author`, `publication-date` (original publication year), `image` (a working cover image URL), and `external_url` are all populated.
     - Note: `layouts/shortcodes/book-header.html` only renders the cover image when `external_url` is non-empty, so always provide both `image` and `external_url` for books.
   - **For articles**:
     - If the user gave a URL, pass `--external-url <url> --auto` so the script extracts title, author, and year from the page metadata, and supplement with `search_web` if any field is missing.
     - If the user only gave a title, use `search_web` to find the article's `external_url`, exact `title`, `author`, and `publication-date`.

3. **Create the post**:
   Run the helper script from the repository root:

   ```bash
   python3 .agents/skills/new-reading-post/scripts/create_reading_post.py book \
     --title "Book Title" \
     --author "Author Name" \
     --year "2023" \
     --image "https://..." \
     --external-url "https://..." \
     --auto
   ```

   - Use `--tag <tag>` (repeatable) for any topic tags (e.g. `--tag AI --tag philosophy`).
   - Omit `--rating` unless the user gave a rating.
   - Leave `draft: true` (the default) so the user can edit the content before publishing, unless the user asks to publish it (`--publish`).

4. **Verify**:
   - Confirm the created file path in `content/reading/` and show the populated frontmatter to the user so they can start editing the body sections (`## Why`, `## What I liked`, `## What I disliked`, `## Quotes`).
