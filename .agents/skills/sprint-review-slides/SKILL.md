---
name: sprint-review-slides
description: Draft sprint review slides for an engineering team in a consistent one-slide-per-team format, with one card per project, as an editable .pptx that imports into Google Slides. Use when the user wants to prepare, draft, update, or restyle a sprint review, sprint demo, or end-of-sprint project status slide for any team, including when they only paste rough notes or tickets and mention the sprint review. Also use to change the format of these slides.
---

# Sprint Review Slides

Turn rough sprint notes into one slide per team. Write the content as Markdown, let the user correct it, then render it with the bundled script. The script owns layout and styling, which is what keeps slides consistent across teams and sprints.

## Workflow

### 1. Gather

- Establish the team name, the sprint number, and what happened on each project. Use what the user supplied; pull from trackers, repositories, or meetings only when they ask or point to them.
- Look in `output_dir` from [format.json](format.json) for the team's most recent draft (`<team-slug>/sprint-<number>.md`). Use it for project names and order, which set each card's color, and as a checklist: ask what became of anything that was in progress, next, or blocked and is missing from the new notes. Do not carry old items forward as if they were current.
- Ask about gaps in one short batch. If the user wants a draft now, proceed and list the gaps when you present it.

### 2. Draft

Write `<output_dir>/<team-slug>/sprint-<number>.md` using the syntax below. Do not overwrite a draft for the same sprint without reading it first, since the user may have edited it.

- Report only what the sources support. Never upgrade a status, or invent a date, metric, or project. "Merged" and "done" do not mean "released". Work awaiting routine QA or release is in progress, with the state in parentheses; reserve blocked for work that cannot move.
- Write for people outside the team: name the outcome or capability, not the ticket. Keep the team's own product names and abbreviations.
- Aim for one line per item, about 60 characters with two columns (2 or 4 cards) or 45 with three, with no closing period. Keep dates and blocking reasons in parentheses.
- Order sections as finished, in progress, next, blocked. Omit empty sections.
- Give substantial work its own card and collect small or unrelated items in a final "Other Work" card. Four cards read best; six is the limit.

### 3. Render and check

```bash
python3 <skill-dir>/scripts/render_slide.py <draft.md> -o <draft.pptx>
```

Pass several drafts to get one file with a slide per team. Resolve every `WARNING` by tightening the wording; ask before dropping content. A `note` about an unknown status is fine for a deliberate heading such as "MVP Scope", but check it is not a typo.

On macOS, `qlmanage -t -s 1600 -o <temp-dir> <draft.pptx>` produces a PNG to inspect. Its bullets sit too far left and it substitutes a serif font when Inter is not installed; neither problem is in the file.

### 4. Hand off

Show the Markdown content in the reply so the user can correct it there, link the `.pptx`, and list any gaps or assumptions. Always include these steps, because the obvious shortcut fails: copying the slide out of Keynote, PowerPoint, or a preview and pasting it into Google Slides produces an uneditable image.

1. Do not open the `.pptx` to copy from it. Open the destination deck in Google Slides.
2. Choose **File > Import slides > Upload** and select the `.pptx`.
3. Select the slide, keep **Keep original theme** checked, and choose **Import slides**.

The result is native text boxes and shapes. To copy and paste instead, first upload the `.pptx` to Google Drive and open it with Google Slides; copying from that tab into another Google Slides deck stays editable. Each project is one group, so a single card can be copied this way.

For corrections before importing, edit the Markdown and render again.

## Draft syntax

[assets/example.md](assets/example.md) is a complete example.

| Markdown | Result |
|---|---|
| `# Team - Sprint Review 12` | Slide title |
| Text under the title | Subtitle; omit to use the default |
| `## Project` | A card |
| Text directly under the project | Colored tagline for a milestone or overall state |
| `### Heading` | Section |
| `#### Heading` | Section within a section |
| `- Item` | Bullet |
| `- **Workstream**` | Bold line without a bullet, for grouping |
| Two-space indented `- Item` | Detail under the item above |
| `- One • Two • Three` | Several short items sharing a line |
| `<!-- comment -->` | Not rendered |

Choose the shape each project needs rather than forcing them to match:

- **Simple list**: status sections with bullets.
- **Several workstreams**: status sections with bold workstream lines and indented details.
- **Milestone-driven**: a tagline with the target date, a scope section such as `### MVP Scope` holding `#### Complete` and `#### In Progress`, then `### Post-MVP`.
- **One-liner**: a tagline or a couple of bullets with no sections.

Headings listed under `statuses` in `format.json` get that status's color and icon. `*` matches anything, so `Post-*` covers "Post-MVP" and "Post-Pilot". Any other heading works and gets the neutral style.

## Changing the format

When the user asks for a lasting format change, edit the source and re-render an example to check it:

- Colors, fonts, text sizes, spacing, columns, icons, status names, default subtitle, and save location: [format.json](format.json). Sizes are in points. To add a status, copy an existing entry under `statuses`.
- Wording, ordering, and content rules: the Draft section above.
- A new kind of visual element: `scripts/render_slide.py`.

For a one-time change, copy `format.json` beside the draft, edit the copy, and pass it with `--format`.
