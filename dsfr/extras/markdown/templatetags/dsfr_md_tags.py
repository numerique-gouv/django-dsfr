import re
import xml.etree.ElementTree as etree  # nosec B405 — used only to create elements, never to parse untrusted XML

from django import template
from django.utils.safestring import mark_safe
from markdown import markdown
from markdown.blockprocessors import BlockProcessor, BlockQuoteProcessor
from markdown.extensions import Extension
from markdown.extensions.admonition import AdmonitionProcessor
from markdown.extensions.attr_list import AttrListExtension
from markdown.extensions.nl2br import Nl2BrExtension
from markdown.extensions.tables import TableProcessor
from markdown.extensions.toc import TocExtension, TocTreeprocessor
from markdown.inlinepatterns import LINK_RE, LinkInlineProcessor

register = template.Library()


class DsfrTableProcessorMixin(BlockProcessor):
    dsfr_bordered = False

    def run(self, parent, *args):  # type: ignore
        super().run(parent, *args)

        # Build the DSFR-specific layers surrounding the <table>
        # cf https://www.systeme-de-design.gouv.fr/version-courante/fr/composants/tableau
        div = etree.SubElement(parent, "div")
        div.attrib["class"] = "fr-table"
        if self.dsfr_bordered:
            div.attrib["class"] += " fr-table--bordered"
        wrapper = etree.SubElement(div, "div")
        wrapper.attrib["class"] = "fr-table__wrapper"
        container = etree.SubElement(wrapper, "div")
        container.attrib["class"] = "fr-table__container"
        content = etree.SubElement(container, "div")
        content.attrib["class"] = "fr-table__content"

        # move the table from the parent to the lowest DSFR layer
        added_table = parent.find("table[last()]")
        parent.remove(added_table)
        content.append(added_table)


class DsfrTableProcessor(DsfrTableProcessorMixin, TableProcessor):  # type: ignore
    pass


class DsfrCalloutProcessor(AdmonitionProcessor):
    CLASSNAME = "fr-callout"
    CLASSNAME_TITLE = "fr-callout__title"

    def run(self, parent: etree.Element, *args) -> None:  # type: ignore
        super().run(parent, *args)
        div = parent.find("div")
        if any(
            dsfr_icon_suffix in div.attrib["class"]
            for dsfr_icon_suffix in ("-line", "-fill")
        ):
            div.attrib["class"] = div.attrib["class"].replace(" ", " fr-icon-")
        for child in div.findall("*"):
            if "class" in child.attrib:
                continue
            child.attrib["class"] = "fr-callout__text"


class DsfrHighlightProcessor(AdmonitionProcessor):
    CLASSNAME = "fr-highlight"
    RE = re.compile(r'(?:^|\n)!! ?([\w\-]+(?: +[\w\-]+)*)(?: +"(.*?)")? *(?:\n|$)')

    def test(self, parent, block):
        # override AdmonitionProcessor.test() since the "!!!" is hard-coded there since 3.11.4
        if "!!" in block and self.RE.search(block):
            return True
        else:
            return self.parse_content(parent, block)[0] is not None

    def get_class_and_title(self, match):
        return match.group(1).lower(), None


class DsfrQuoteProcessor(BlockQuoteProcessor):
    def run(self, parent: etree.Element, *args):  # type: ignore
        super().run(parent, *args)
        figure = etree.SubElement(parent, "figure", {"class": "fr-quote"})
        blockquote = parent.find("blockquote")
        parent.remove(blockquote)  # type: ignore
        figure.append(blockquote)  # type: ignore


class DsfrLinkProcessor(LinkInlineProcessor):
    def handleMatch(self, *args):  # type: ignore
        el, pos, idx = super().handleMatch(*args)
        if (
            hasattr(el, "attrib")
            and "href" in el.attrib
            and (
                el.attrib["href"].startswith("http://")
                or el.attrib["href"].startswith("https://")
            )
        ):
            el.attrib["target"] = "_blank"
            el.attrib["rel"] = "noopener external"
            el.attrib["title"] = f"{el.text.strip()} - nouvelle fenêtre"
        return el, pos, idx


class DsfrExtension(Extension):
    def extendMarkdown(self, md):
        md.inlinePatterns.register(DsfrLinkProcessor(LINK_RE, md), "link", 200)
        md.parser.blockprocessors.register(
            DsfrTableProcessor(md.parser, self.getConfigs()), "table", 100
        )
        md.parser.blockprocessors.register(
            DsfrCalloutProcessor(md.parser), "dsfr-callout", 100
        )
        md.parser.blockprocessors.register(
            DsfrHighlightProcessor(md.parser), "dsfr-highlight", 100
        )
        md.parser.blockprocessors.register(
            DsfrQuoteProcessor(md.parser), "dsfr-quote", 100
        )


class DsfrTocProcessor(TocTreeprocessor):
    def __init__(self, md, config):
        config.update(
            {
                "title": "Sommaire",
                "toc_class": "fr-summary",
                "title_class": "fr-summary__title",
            }
        )
        super().__init__(md, config)

    def run(self, doc):
        super().run(doc)
        toc = doc.find(f"div[@class = '{self.toc_class}']")
        toc.tag = "nav"
        toc.attrib["role"] = "navigation"
        toc.attrib["aria-labelledby"] = "fr-summary-title"
        title = toc.find(f"*[@class = '{self.title_class}']")
        title.tag = "h2"
        title.attrib["id"] = toc.attrib["aria-labelledby"]
        for ul in toc.findall(".//ul"):
            ul.tag = "ol"
        for a in toc.findall(".//a"):
            a.attrib["class"] = "fr-summary__link"


class DsfrTocExtension(TocExtension):
    TreeProcessorClass = DsfrTocProcessor


@register.filter(is_safe=True)
def dsfr_md(content: str) -> str:
    return mark_safe(  # nosec B308, B703 — output sanitized by pymdownx.striphtml extension
        markdown(
            content,
            extensions=[
                AttrListExtension(),
                DsfrExtension(),
                Nl2BrExtension(),
                "pymdownx.striphtml",
            ],
        )
    )


@register.filter(is_safe=True)
def dsfr_md_with_toc(content: str) -> str:
    return mark_safe(  # nosec B308, B703 — output sanitized by pymdownx.striphtml extension
        markdown(
            content,
            extensions=[
                AttrListExtension(),
                DsfrExtension(),
                DsfrTocExtension(),
                Nl2BrExtension(),
                "pymdownx.striphtml",
            ],
        )
    )
