---
name: linkify
description: >-
  Add inline internal links (Hugo relref) and relevant existing tags to a blog
  or reading post without altering the author's prose or adding a Related
  section. Use whenever the user asks to "linkify" a post or add tags and links
  to an existing markdown post in content/.
---

# Linkify

Enrich an existing Hugo post in `content/` with inline internal links and
relevant tags from the site's existing taxonomy, while keeping the author's
writing untouched.

## Workflow

1. **Read the target post** in `content/` to understand its topic, existing tags, and mentions.
2. **Inventory existing posts and tags** across `content/`:
   ```bash
   python3 -c "
   import glob, yaml
   tags = set()
   for p in sorted(glob.glob('content/**/*.md', recursive=True)):
       txt = open(p, encoding='utf-8').read()
       if txt.startswith('---\n'):
           end = txt.find('\n---\n', 4)
           if end != -1:
               fm = yaml.safe_load(txt[4:end]) or {}
               t = fm.get('tags') or []
               for x in t: tags.add(x)
               print(f'{p} | draft={fm.get(\"draft\", False)} | title={fm.get(\"title\")} | tags={t}')
   print('ALL TAGS:', sorted(tags))
   "
   ```
3. **Add inline links**:
   - Link relevant mentions in the existing text using Hugo's `relref` shortcode, e.g. `[Digital Garden]({{< relref "blog/Digital Garden.md" >}})` or `[The Shelf]({{< relref "The Shelf.md" >}})`.
   - Only use `relref` to link to published (`draft: false`) posts—linking a published post to a `draft: true` post causes `REF_NOT_FOUND` in production `hugo` builds.
   - Add external links only for well-known concepts/tools explicitly mentioned in the text when helpful.
   - **Do not** rewrite the author's prose or add a `## Related` section at the bottom—tags and inline links are enough. You may adjust the capitalization or spelling of a linked phrase to match its target title (e.g. `[The Shelf](...)` instead of `[the shelf](...)`).
4. **Update `tags` in frontmatter**:
   - Pick relevant tags from the site's existing tags (`ALL TAGS`), matching their exact casing (e.g. `AI`, `pkm`, `personal`).
   - Keep any tags the author already set.
5. **Verify**:
   - Run `hugo -D --quiet && hugo --quiet` to confirm both draft and production builds succeed with no broken `relref` links.
