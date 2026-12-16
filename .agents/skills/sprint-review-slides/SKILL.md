---
name: sprint-review-slides
description: Draft sprint review slides for an engineering team in a consistent one-slide-per-team format, with one card per project, as an editable .pptx that imports into Google Slides. Keeps a record of each sprint and checks the new draft against the last one for inconsistencies and gaps. Use when the user wants to prepare, draft, update, or restyle a sprint review, sprint demo, or end-of-sprint project status slide for any team, including when they only paste rough notes or tickets and mention the sprint review. Also use to change the format of these slides.
---

# Sprint Review Slides

Turn rough sprint notes into one slide per team. Write the content as Markdown, let the user correct it, then render it with the bundled script. The script owns layout and styling, which is what keeps slides consistent across teams and sprints.

## Workflow

### 1. Gather

- Establish the team name, the sprint number, and what happened on each project. Use what the user supplied; pull from trackers, repositories, or meetings only when they ask or point to them.
- Load the previous sprint's record: the highest-numbered `<output_dir>/<team-slug>/sprint-<number>.md` below the current sprint, with `output_dir` from [format.json](format.json) and the team name in lowercase with hyphens. Use it for project names and order, and to see what was in progress, next, or blocked. Leave items the user did not mention off the slide and raise them in the review. For items they did mention, descriptive detail such as a blocking reason may come from the record; list it as carried over so they can confirm it.
- If sprint numbers are missing between that record and the current sprint, treat the new review as covering the whole period and compare against the older record. Ask whether the sprints were skipped unless the record or the user already says so, then note it in the new record. Never create a record for a skipped sprint.
- If there is no record, ask for last sprint's slide as text or a screenshot and save it as that sprint's record. Continue without it if the user has none.
- Settle the sprint number, project list, and any other slide-wide question first. Then collect details one project at a time, as described below. If the user wants a draft now, proceed and leave the gaps for the final review.

#### Project by project

The user thinks through one project at a time, so never send questions about several projects in one message.

1. Go in the user's project order, with "Other Work" last. Open each message with the project name and its place in the list, such as "ReForm (3 of 5)".
2. Show what the last record says about that project, then ask only what is still unknown: what finished, what is in progress, what is next, what is blocked and on what, and any target date. Ask about unresolved items by name. Keep it to a few short questions.
3. Wait for the answer. Follow up on the same project only if something would change the slide, such as complete versus released. Accept "same", "skip", and "unknown", and keep unknowns for the final review.
4. Play back that project's card in one or two lines so the user can correct it, and ask about the next project in the same message.

Skip projects the user's notes already cover fully. If an answer mentions another project, keep it and do not ask for it again. If the user answers several projects at once, take them all and continue with whatever is left. After the last project, ask once whether anything is missing, then draft.

### 2. Draft

Write `<output_dir>/<team-slug>/sprint-<number>.md` using the syntax below. Do not overwrite a draft for the same sprint without reading it first, since the user may have edited it.

- Report only what the sources support. Never upgrade a status, or invent a date, metric, or project. "Merged" and "done" do not mean "released". Work awaiting routine QA or release is in progress, with the state in parentheses; reserve blocked for work that cannot move.
- Write for people outside the team: name the outcome or capability, not the ticket. Keep the team's own product names and abbreviations.
- Aim for one line per item, about 60 characters, or 45 on a three-card slide, with no closing period. Keep dates and blocking reasons in parentheses.
- Order sections as finished, in progress, next, deprioritized, blocked. Omit empty sections.
- End the file with the sprint notes described under Sprint record.
- Give substantial work its own card and collect small or unrelated items in a final "Other Work" card. Four cards read best; eight is the limit. With five or more, cards stack in two columns sized to their content, so keep small projects to one line each.

### 3. Render and check

```bash
python3 <skill-dir>/scripts/render_slide.py <draft.md> -o <draft.pptx>
```

Save the `.pptx` beside the draft. Pass several drafts to get one file with a slide per team. Resolve every `WARNING` by tightening the wording; ask before dropping content. A `note` about an unknown status is fine for a deliberate heading such as "MVP Scope", but check it is not a typo.

On macOS, `qlmanage -t -s 1600 -o <temp-dir> <draft.pptx>` produces a PNG to inspect. Its bullets sit too far left and it substitutes a serif font when Inter is not installed; neither problem is in the file.

### 4. Review for inconsistencies and gaps

Once the slide renders, reread the draft against the user's notes and the previous sprint's record, using the checklist below. Do this every time, even when the draft looks clean, because dropped work and slipped dates are easy to miss while writing.

**Against the previous sprint**
- Every item that was in progress, next, or blocked is accounted for: finished, still moving, or deliberately dropped.
- No status moved backward, such as complete to in progress, without a reason.
- Target dates that changed are called out, and dates that have passed have an outcome.
- Work planned for a skipped sprint, such as "Upcoming in 41", has an outcome.
- Items unchanged since last sprint, or blocked again, have an explanation.
- Nothing already reported as finished is reported again as new. Moving from complete to released is progress, not a repeat, but confirm it.
- Projects and workstreams keep the same names.
- Questions left open in the last record are answered.

**Within this sprint**
- Everything in the user's notes is on the slide or listed as left off.
- No item appears under two statuses, and taglines agree with the items below them.
- Remaining scope is plausible for the target date.
- Blocked items say what they are waiting on, and weekdays match their dates, taking the year from today's date. If they disagree, show the date without the weekday until it is confirmed.

Fix your own drafting mistakes and render again. Do not resolve a factual conflict by guessing: otherwise leave the slide matching the user's latest notes and report the conflict. Without a previous record, say that comparison was not possible.

### 5. Hand off

Show the Markdown content in the reply so the user can correct it there, and link the `.pptx`. Then report the review grouped by project, in slide order. Label each finding and name the item and what conflicts or is missing:

- **Inconsistency**: facts that disagree.
- **Gap**: facts that are missing, including details carried over from the last record.

End by asking the questions for the first project with findings only, then work through the rest one project at a time as in Gather.

Report only findings that could change the slide or draw a question in the review. If there are none, say so in one line. Update the draft and its sprint notes as answers come in, and render again once the last project is settled or the user wants to see it.

Include these steps in full when the team has no earlier record, and afterward as a one-line reminder to import rather than paste. The obvious shortcut fails: copying the slide out of Keynote, PowerPoint, or a preview and pasting it into Google Slides produces an uneditable image.

1. Do not open the `.pptx` to copy from it. Open the destination deck in Google Slides.
2. Choose **File > Import slides > Upload** and select the `.pptx`.
3. Select the slide, keep **Keep original theme** checked, and choose **Import slides**.

The result is native text boxes and shapes. To copy and paste instead, first upload the `.pptx` to Google Drive and open it with Google Slides; copying from that tab into another Google Slides deck stays editable. Each project is one group, so a single card can be copied this way.

For corrections before importing, edit the Markdown and render again. Ask the user to send back any content they change in Google Slides, so the record matches what was presented.

## Sprint record

The draft is also the permanent record that the next sprint is compared with, so keep it after the slide is delivered. End it with a comment holding what the slide leaves out:

```markdown
<!--
Sprint notes
Skipped: Sprint 41 had no review; this one covers both
Left off the slide: Logging cleanup (too small)
Dropped: CSV import (replaced by the API)
Changed: Pilot target moved from 1/15 to 1/29 (vendor delay)
Carried over, unconfirmed: SSO is waiting on IT
Open questions:
- Is the audit log required for the pilot?
-->
```

Include only the lines that apply. When the user answers a question, remove it from the open list and record the answer under the matching line. Records can hold internal details, so keep them in `output_dir` and never copy them into a repository or this skill.

## Draft syntax

[assets/example.md](assets/example.md) is a complete example.

| Markdown | Result |
|---|---|
| `# Team - Sprint Review 12` | Slide title |
| Text under the title | Subtitle; optional, so follow the team's last record |
| `## Project` | A card |
| Text directly under the project | Tagline for a milestone or overall state |
| `### Heading` | Section |
| `### Next: Planning` | Status and short text on one line |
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
- **One-liner**: a tagline, and a single line such as `### Next: Planning and scoping`.

The bar on top of each card shows the project's status: yellow for new, blue for in progress, green for done, red for blocked, gray for paused or unknown. A tagline that is exactly `New`, `In Progress`, `Done`, `Blocked`, or `Paused` sets it. Otherwise it comes from the sections: any in-progress work means in progress, then blocked, then finished work (in progress if more is next, else done), then only upcoming work means new. The renderer prints the result for each card; check it against what the user said, and set it with a tagline when it is wrong.

Headings listed under `statuses` in `format.json` get that status's color and icon. `*` matches anything, so `Post-*` covers "Post-MVP" and "Post-Pilot". Any other heading works and gets the neutral style.

## Changing the format

When the user asks for a lasting format change, edit the source and re-render an example to check it:

- Colors (bar colors are under `project_statuses`), fonts, text sizes, spacing, columns, icons, status names, default subtitle, and save location: [format.json](format.json). Sizes are in points. To add a status, copy an existing entry under `statuses`.
- Wording, ordering, and content rules: the Draft section above.
- What the final review checks: the checklist in the Review section above.
- A new kind of visual element: `scripts/render_slide.py`.

For a one-time change, copy `format.json` beside the draft, edit the copy, and pass it with `--format`.
