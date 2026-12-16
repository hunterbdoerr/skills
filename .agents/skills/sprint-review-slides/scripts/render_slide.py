#!/usr/bin/env python3
"""Render sprint review Markdown into an editable .pptx, one slide per input file.

Usage: render_slide.py team-a.md [team-b.md ...] -o slides.pptx [--format format.json]

Standard library only. All styling comes from format.json (units are points).
"""
import argparse
import fnmatch
import json
import math
import re
import sys
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

EMU = 12700  # per point
LINE_HEIGHT = 1.22
NS = ('xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
      'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
      'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"')
REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"


# ---------- Markdown -> data ----------

def parse(path):
    """Return {title, subtitle, projects: [{name, lines: [(kind, text)]}]}."""
    source = re.sub(r"<!--.*?-->", "", path.read_text(encoding="utf-8"), flags=re.S)
    slide = {"title": "", "subtitle": "", "projects": []}
    project = None
    for number, raw in enumerate(source.splitlines(), 1):
        text = raw.strip()
        if not text:
            continue
        text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
        heading = re.match(r"(#{1,4})\s+(.+)", text)
        bullet = re.match(r"[-*]\s+(.+)", text)
        if heading:
            level, value = len(heading[1]), heading[2]
            if level == 1:
                if slide["title"]:
                    sys.exit(f"{path}: more than one '# ' title; use one file per team")
                slide["title"] = value
            elif level == 2:
                project = {"name": value, "lines": []}
                slide["projects"].append(project)
            elif project is None:
                sys.exit(f"{path}: '{text}' appears before any '## Project'")
            else:
                project["lines"].append(("section" if level == 3 else "subsection", value))
        elif project is None:
            if bullet:
                sys.exit(f"{path}: '{text}' appears before any '## Project'")
            slide["subtitle"] = f'{slide["subtitle"]} {text}'.strip()
        elif bullet:
            indent = len(raw.expandtabs(4)) - len(raw.expandtabs(4).lstrip())
            project["lines"].append(("nested_item" if indent >= 2 else "item", bullet[1]))
        elif all(kind == "tagline" for kind, _ in project["lines"]):
            project["lines"].append(("tagline", text))
        else:
            project["lines"].append(("plain", text))
    if not slide["title"] or not slide["projects"]:
        sys.exit(f"{path}: needs a '# Title' and at least one '## Project'")
    return slide


# ---------- data -> styled paragraphs ----------

def find_status(heading, fmt):
    for status in fmt["statuses"].values():
        if any(fnmatch.fnmatchcase(heading.strip().lower(), h.lower()) for h in status["headings"]):
            return status
    return None


def project_status(project, fmt):
    """A tagline naming a status wins; otherwise derive it from the sections present."""
    present = set()
    for kind, text in project["lines"]:
        if kind == "tagline":
            for name, status in fmt["project_statuses"].items():
                if text.strip().lower() in (t.lower() for t in status["taglines"]):
                    return name
        elif kind in ("section", "subsection"):
            status = find_status(text.partition(": ")[0], fmt) or find_status(text, fmt)
            present.update(key for key, value in fmt["statuses"].items() if value is status)
    if "in_progress" in present:
        return "in_progress"
    if "blocked" in present:
        return "blocked"
    if "complete" in present:
        return "in_progress" if "next" in present else "done"
    if present & {"next", "later"}:
        return "new"
    return "paused" if "deprioritized" in present else "none"


def style_project(project, fmt, notes):
    """Turn a project's lines into paragraphs: dicts of runs plus layout."""
    styles = fmt["text"]

    def paragraph(kind, text, **extra):
        style = styles[kind]
        return dict({"text": text, "size": style["size"], "color": style["color"],
                     "bold": style["bold"], "indent": style["indent"],
                     "before": style["space_before"], "bullet": "",
                     "highlight": None}, **extra)

    result = [paragraph("project_name", project["name"])]
    status, in_subsection = None, False
    for kind, text in project["lines"]:
        if kind == "tagline":
            result.append(paragraph(kind, text))
        elif kind in ("section", "subsection"):
            in_subsection, inline = kind == "subsection", ""
            before, _, after = text.partition(": ")
            if after and find_status(before, fmt):  # "### Next: Planning" stays on one line
                text, inline = before, after
            status = find_status(text, fmt)
            label = text.upper() if styles[kind].get("uppercase") else text
            extra = {}
            if status:
                extra = {"color": status["color"], "highlight": status.get("highlight")}
                # Subsections carry the icon on their items instead of the heading.
                if status.get("icon") and not in_subsection:
                    label = f'{status["icon"]} {label}'
            else:
                notes.append(f'"{text}" in {project["name"]} is not a known status; '
                             "using the neutral heading style")
            if inline:
                extra["inline"] = {"text": inline, "size": styles["item"]["size"], "bold": False,
                                   "color": status.get("text_color") or styles["item"]["color"],
                                   "highlight": status.get("highlight")}
                label += ":"
            result.append(paragraph(kind, label, **extra))
        else:
            status_or_empty = status or {}
            bullet = status_or_empty.get("item_bullet", fmt["bullet"])
            if in_subsection and kind == "item" and status_or_empty.get("icon"):
                bullet = status_or_empty["icon"]
            # A leading **bold** item is a workstream title, so it has no bullet.
            if kind == "plain" or (kind == "item" and text.startswith("**")):
                bullet = ""
            style_kind = "item" if kind == "plain" else kind
            extra = {"bullet": bullet, "highlight": status_or_empty.get("highlight")}
            if status_or_empty.get("text_color"):
                extra["color"] = status_or_empty["text_color"]
            result.append(paragraph(style_kind, text, **extra))
    return result


# ---------- fitting ----------

def text_width(text, size, bold=False):
    """Approximate Inter's width, slightly generous so real text fits."""
    total = 0
    for char in text:
        if char in "iljtfrI.,;:'|!()[]/ -•":
            total += 0.34
        elif char in "mwMW@%&—":
            total += 0.88
        elif char.isupper():
            total += 0.70
        elif ord(char) > 0x2000:
            total += 1.0
        else:
            total += 0.59
    return total * size * (1.06 if bold else 1)


def bullet_gap(paragraph, scale):
    if not paragraph["bullet"]:
        return 0
    return (paragraph["size"] * scale) * (0.75 if paragraph["bullet"] == "•" else 1.25)


def text_height(paragraphs, width, scale):
    total = 0
    for p in paragraphs:
        size = p["size"] * scale
        room = width - p["indent"] * scale - bullet_gap(p, scale)
        lines, used = 1, 0
        words = p["text"].replace("**", "").split()
        if p.get("inline"):
            words += p["inline"]["text"].replace("**", "").split()
        for word in words:
            word_width = text_width(word + " ", size, p["bold"])
            if used and used + word_width > room:
                lines, used = lines + 1, 0
            used += word_width
            if used > room:  # a single word longer than the line
                lines += math.ceil(used / room) - 1
                used %= room
        total += lines * size * LINE_HEIGHT + p["before"] * scale
    return total


def stacked_boxes(styled, scale, top, cards, slide):
    """Stack cards of content-based height, each in the shortest column so far."""
    columns = cards["columns"]
    width = (slide["width"] - 2 * slide["margin_x"] - (columns - 1) * cards["gap_x"]) / columns
    padding = cards["padding_top"] + cards["padding_bottom"]
    stacks, used = [[] for _ in range(columns)], [0] * columns
    for index, paragraphs in enumerate(styled):
        height = text_height(paragraphs, width - 2 * cards["padding_x"], scale) + padding
        column = used.index(min(used))
        stacks[column].append((index, height))
        used[column] += height + cards["gap_y"]
    boxes = [None] * len(styled)
    available = slide["height"] - top - slide["margin_bottom"]
    for column, stack in enumerate(stacks):
        # Share leftover (or missing) space so every column ends at the same line.
        share = (available + cards["gap_y"] - used[column]) / max(1, len(stack))
        y = top
        for index, height in stack:
            boxes[index] = (slide["margin_x"] + column * (width + cards["gap_x"]), y,
                            width, height + share)
            y += height + share + cards["gap_y"]
    return boxes


def grid_boxes(count, top, cards, slide):
    columns = cards["columns_by_project_count"].get(str(count), 2)
    rows = math.ceil(count / columns)
    total_width = slide["width"] - 2 * slide["margin_x"]
    height = (slide["height"] - top - slide["margin_bottom"]
              - (rows - 1) * cards["gap_y"]) / rows
    boxes = []
    for index in range(count):
        row, column = divmod(index, columns)
        in_row = min(columns, count - row * columns)  # a short last row stretches
        width = (total_width - (in_row - 1) * cards["gap_x"]) / in_row
        boxes.append((slide["margin_x"] + column * (width + cards["gap_x"]),
                      top + row * (height + cards["gap_y"]), width, height))
    return boxes


# ---------- paragraphs -> DrawingML ----------

def emu(points):
    return int(round(points * EMU))


def fill(color):
    return f'<a:solidFill><a:srgbClr val="{color.lstrip("#")}"/></a:solidFill>'


def run_xml(text, p, scale, font, bold):
    highlight = ""
    if p["highlight"]:
        highlight = f'<a:highlight><a:srgbClr val="{p["highlight"].lstrip("#")}"/></a:highlight>'
    return (f'<a:r><a:rPr lang="en-US" sz="{round(p["size"] * scale * 100)}" b="{int(bold)}">'
            f'{fill(p["color"])}{highlight}<a:latin typeface="{escape(font)}"/>'
            f'<a:ea typeface="{escape(font)}"/><a:cs typeface="{escape(font)}"/></a:rPr>'
            f"<a:t>{escape(text)}</a:t></a:r>")


def paragraph_xml(p, scale, font):
    gap = bullet_gap(p, scale)
    bullet = (f'<a:buClr><a:srgbClr val="{p["color"].lstrip("#")}"/></a:buClr>'
              f'<a:buFont typeface="Arial"/><a:buChar char="{escape(p["bullet"])}"/>'
              if p["bullet"] else "<a:buNone/>")
    runs = "".join(run_xml(part, p, scale, font, p["bold"] or i % 2 == 1)
                   for i, part in enumerate(p["text"].split("**")) if part)
    if p.get("inline"):
        runs += run_xml(" " + p["inline"]["text"].replace("**", ""), p["inline"], scale, font, False)
    return (f'<a:p><a:pPr marL="{emu(p["indent"] * scale + gap)}" indent="{-emu(gap)}">'
            f'<a:lnSpc><a:spcPct val="100000"/></a:lnSpc>'
            f'<a:spcBef><a:spcPts val="{round(p["before"] * scale * 100)}"/></a:spcBef>'
            f'<a:spcAft><a:spcPts val="0"/></a:spcAft>{bullet}</a:pPr>{runs}</a:p>')


class Shapes:
    def __init__(self):
        self.next_id = 2

    def properties(self, name, tag, extra=""):
        self.next_id += 1
        name = escape(name, {'"': "&quot;"})
        return (f'<p:nv{tag}Pr><p:cNvPr id="{self.next_id}" name="{name}"/>'
                f"<p:cNv{tag}Pr{extra}/><p:nvPr/></p:nv{tag}Pr>")

    @staticmethod
    def position(box):
        x, y, w, h = map(emu, box)
        return f'<a:off x="{x}" y="{y}"/><a:ext cx="{w}" cy="{h}"/>'

    def rounded(self, name, box, color, radius, border=None):
        adjust = min(50000, int(radius / min(box[2], box[3]) * 100000))
        line = f'<a:ln w="9525">{fill(border)}</a:ln>' if border else "<a:ln><a:noFill/></a:ln>"
        return (f'<p:sp>{self.properties(name, "Sp")}<p:spPr><a:xfrm>{self.position(box)}</a:xfrm>'
                f'<a:prstGeom prst="roundRect"><a:avLst><a:gd name="adj" fmla="val {adjust}"/>'
                f"</a:avLst></a:prstGeom>{fill(color)}{line}</p:spPr>"
                f'<p:txBody><a:bodyPr/><a:lstStyle/><a:p><a:endParaRPr lang="en-US"/></a:p>'
                f"</p:txBody></p:sp>")

    def text(self, name, box, paragraphs, scale, font):
        body = "".join(paragraph_xml(p, scale, font) for p in paragraphs)
        text_box = ' txBox="1"'
        return (f'<p:sp>{self.properties(name, "Sp", text_box)}<p:spPr>'
                f"<a:xfrm>{self.position(box)}</a:xfrm>"
                f'<a:prstGeom prst="rect"><a:avLst/></a:prstGeom><a:noFill/></p:spPr>'
                f'<p:txBody><a:bodyPr wrap="square" lIns="0" tIns="0" rIns="0" bIns="0" anchor="t">'
                f"<a:noAutofit/></a:bodyPr><a:lstStyle/>{body}</p:txBody></p:sp>")

    def group(self, name, box, children):
        x, y, w, h = map(emu, box)
        return (f'<p:grpSp>{self.properties(name, "GrpSp")}<p:grpSpPr><a:xfrm>{self.position(box)}'
                f'<a:chOff x="{x}" y="{y}"/><a:chExt cx="{w}" cy="{h}"/></a:xfrm></p:grpSpPr>'
                f"{children}</p:grpSp>")


def tree(shapes=""):
    return ('<p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
            '<p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/>'
            f'<a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>{shapes}</p:spTree>')


def slide_xml(data, fmt, notes, warnings):
    cards, font, shapes = dict(fmt["cards"]), fmt["font"], Shapes()
    count = len(data["projects"])
    stacked = count >= cards["stacked"]["from_project_count"]
    if stacked:
        cards.update(cards["stacked"])
    subtitle = data["subtitle"] or fmt["default_subtitle"]
    cards_top = cards["top"] if subtitle else cards["top_without_subtitle"]
    if count > cards["max_per_slide"]:
        warnings.append(f'{count} projects exceeds the {cards["max_per_slide"]}-card limit; '
                        "combine smaller ones")

    styled = [style_project(project, fmt, notes) for project in data["projects"]]
    statuses = [project_status(project, fmt) for project in data["projects"]]
    notes.append("bar colors: " + ", ".join(
        f'{project["name"]} = {status}' for project, status in zip(data["projects"], statuses)))

    def layout(scale):
        boxes = (stacked_boxes(styled, scale, cards_top, cards, fmt["slide"]) if stacked
                 else grid_boxes(count, cards_top, cards, fmt["slide"]))
        return (boxes, [box[2] - 2 * cards["padding_x"] for box in boxes],
                [box[3] - cards["padding_top"] - cards["padding_bottom"] for box in boxes])

    # One scale for the whole slide, so text sizes match across cards.
    scale, smallest = 1.0, fmt["smallest_text_scale"]
    boxes, inner_widths, inner_heights = layout(scale)
    while scale > smallest and any(text_height(p, w, scale) > h + 0.01 for p, w, h
                                   in zip(styled, inner_widths, inner_heights)):
        scale = max(smallest, round(scale - 0.025, 3))
        boxes, inner_widths, inner_heights = layout(scale)
    for project, p, w, h in zip(data["projects"], styled, inner_widths, inner_heights):
        excess = text_height(p, w, scale) - h
        if excess > 0.01:
            lines = math.ceil(excess / (fmt["text"]["item"]["size"] * scale * LINE_HEIGHT))
            warnings.append(f'"{project["name"]}" overflows its card by about {lines} line(s); '
                            "shorten it")
    if scale < 1:
        notes.append(f"text scaled to {scale:.0%} to fit")

    margin = fmt["slide"]["margin_x"]
    width = fmt["slide"]["width"] - 2 * margin
    y, header = fmt["title"]["top"], ""
    for name, text in (("title", data["title"]), ("subtitle", subtitle)):
        if not text:
            continue
        style = fmt[name]
        bold = name == "title"
        size = min(style["size"], style["size"] * width / text_width(text, style["size"], bold))
        p = {"text": text, "size": size, "color": style["color"], "bold": bold, "indent": 0,
             "before": 0, "bullet": "", "highlight": None}
        height = style["size"] * LINE_HEIGHT + 2
        header += shapes.text(name.title(), (margin, y, width, height), [p], 1, font)
        y += height

    body = ""
    for i, (project, box) in enumerate(zip(data["projects"], boxes)):
        bar = cards["accent_bar_height"]
        x, top, w, h = box
        body += shapes.group(
            project["name"], box,
            shapes.rounded("Card", box, cards["fill"], cards["corner_radius"], cards["border"])
            + shapes.rounded("Accent", (x, top, w, bar),
                             fmt["project_statuses"][statuses[i]]["bar_color"], bar / 2)
            + shapes.text("Content", (x + cards["padding_x"], top + cards["padding_top"],
                                      inner_widths[i], inner_heights[i]), styled[i], scale, font))
    return (f'<p:sld {NS}><p:cSld><p:bg><p:bgPr>{fill(fmt["slide"]["background"])}<a:effectLst/>'
            f"</p:bgPr></p:bg>{tree(header + body)}</p:cSld>"
            "<p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sld>")


# ---------- package ----------

def theme_xml(font):
    names = ["dk1", "lt1", "dk2", "lt2", "accent1", "accent2", "accent3", "accent4", "accent5",
             "accent6", "hlink", "folHlink"]
    values = ["0F172A", "FFFFFF", "475569", "F1F5F9", "2563EB", "0D9488", "7C3AED", "EA580C",
              "DB2777", "CA8A04", "2563EB", "7C3AED"]
    colors = "".join(f'<a:{n}><a:srgbClr val="{v}"/></a:{n}>' for n, v in zip(names, values))
    face = f'<a:latin typeface="{escape(font)}"/><a:ea typeface=""/><a:cs typeface=""/>'
    solid = '<a:solidFill><a:schemeClr val="phClr"/></a:solidFill>'
    return (f'<a:theme {NS} name="Sprint Review"><a:themeElements>'
            f'<a:clrScheme name="Sprint Review">{colors}</a:clrScheme>'
            f'<a:fontScheme name="Sprint Review"><a:majorFont>{face}</a:majorFont>'
            f"<a:minorFont>{face}</a:minorFont></a:fontScheme>"
            f'<a:fmtScheme name="Sprint Review"><a:fillStyleLst>{solid * 3}</a:fillStyleLst>'
            f'<a:lnStyleLst>{f"<a:ln>{solid}</a:ln>" * 3}</a:lnStyleLst><a:effectStyleLst>'
            f'{"<a:effectStyle><a:effectLst/></a:effectStyle>" * 3}</a:effectStyleLst>'
            f"<a:bgFillStyleLst>{solid * 3}</a:bgFillStyleLst></a:fmtScheme>"
            "</a:themeElements></a:theme>")


def relationships(items):
    rows = "".join(f'<Relationship Id="{i}" Type="{REL}/{kind}" Target="{target}"/>'
                   for i, kind, target in items)
    return ('<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            f"{rows}</Relationships>")


def write_pptx(path, slides, fmt):
    numbers = range(1, len(slides) + 1)
    main = "application/vnd.openxmlformats-officedocument"
    parts = [("/ppt/presentation.xml", "presentationml.presentation.main"),
             ("/ppt/slideMasters/slideMaster1.xml", "presentationml.slideMaster"),
             ("/ppt/slideLayouts/slideLayout1.xml", "presentationml.slideLayout"),
             ("/ppt/theme/theme1.xml", "theme")]
    parts += [(f"/ppt/slides/slide{n}.xml", "presentationml.slide") for n in numbers]
    overrides = "".join(f'<Override PartName="{p}" ContentType="{main}.{t}+xml"/>' for p, t in parts)
    color_map = ('<p:clrMap bg1="lt1" tx1="dk1" bg2="lt2" tx2="dk2" '
                 + " ".join(f'accent{n}="accent{n}"' for n in range(1, 7))
                 + ' hlink="hlink" folHlink="folHlink"/>')
    slide_ids = "".join(f'<p:sldId id="{255 + n}" r:id="rId{n + 1}"/>' for n in numbers)
    files = {
        "[Content_Types].xml":
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" '
            'ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            f'<Default Extension="xml" ContentType="application/xml"/>{overrides}</Types>',
        "_rels/.rels": relationships([("rId1", "officeDocument", "ppt/presentation.xml")]),
        "ppt/presentation.xml":
            f'<p:presentation {NS}><p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="rId1"/>'
            f"</p:sldMasterIdLst><p:sldIdLst>{slide_ids}</p:sldIdLst>"
            f'<p:sldSz cx="{emu(fmt["slide"]["width"])}" cy="{emu(fmt["slide"]["height"])}"/>'
            '<p:notesSz cx="6858000" cy="9144000"/></p:presentation>',
        "ppt/_rels/presentation.xml.rels": relationships(
            [("rId1", "slideMaster", "slideMasters/slideMaster1.xml")]
            + [(f"rId{n + 1}", "slide", f"slides/slide{n}.xml") for n in numbers]
            + [(f"rId{len(slides) + 2}", "theme", "theme/theme1.xml")]),
        "ppt/slideMasters/slideMaster1.xml":
            f"<p:sldMaster {NS}><p:cSld>{tree()}</p:cSld>{color_map}"
            '<p:sldLayoutIdLst><p:sldLayoutId id="2147483649" r:id="rId1"/></p:sldLayoutIdLst>'
            "</p:sldMaster>",
        "ppt/slideMasters/_rels/slideMaster1.xml.rels": relationships(
            [("rId1", "slideLayout", "../slideLayouts/slideLayout1.xml"),
             ("rId2", "theme", "../theme/theme1.xml")]),
        "ppt/slideLayouts/slideLayout1.xml":
            f'<p:sldLayout {NS} type="blank"><p:cSld name="Blank">{tree()}</p:cSld>'
            "<p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sldLayout>",
        "ppt/slideLayouts/_rels/slideLayout1.xml.rels": relationships(
            [("rId1", "slideMaster", "../slideMasters/slideMaster1.xml")]),
        "ppt/theme/theme1.xml": theme_xml(fmt["font"]),
    }
    for n, xml in zip(numbers, slides):
        files[f"ppt/slides/slide{n}.xml"] = xml
        files[f"ppt/slides/_rels/slide{n}.xml.rels"] = relationships(
            [("rId1", "slideLayout", "../slideLayouts/slideLayout1.xml")])
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as package:
        for name, xml in files.items():
            package.writestr(name, '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n' + xml)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("drafts", nargs="+", type=Path, help="Markdown drafts, one per team")
    parser.add_argument("-o", "--output", required=True, type=Path)
    parser.add_argument("--format", type=Path,
                        default=Path(__file__).resolve().parent.parent / "format.json")
    args = parser.parse_args()
    fmt = json.loads(args.format.read_text(encoding="utf-8"))
    slides = []
    for draft in args.drafts:
        notes, warnings = [], []
        slides.append(slide_xml(parse(draft), fmt, notes, warnings))
        for label, messages in (("note", notes), ("WARNING", warnings)):
            for message in messages:
                print(f"{label}: {draft.name}: {message}")
    write_pptx(args.output, slides, fmt)
    print(f"Wrote {args.output} ({len(slides)} slide(s))")


if __name__ == "__main__":
    main()
