from pathlib import Path

from fontTools.designspaceLib import DesignSpaceDocument, InstanceDescriptor
from fontTools.pens.recordingPen import DecomposingRecordingPointPen
from fontmake.instantiator import Instantiator
from ufoLib2 import Font
from ufoLib2.objects import Kerning
from ufomerge import merge_ufos


SOURCE = Path("sources")
FAMILY = "M PLUS U Code"
PREFIX = "MPLUSUCode"
OUTPUT = SOURCE / PREFIX / "merged_ufo"


def interpolate_from(path):
    doc = DesignSpaceDocument.fromfile(path)
    doc.loadSourceFonts(Font.open)
    doc.rules = []
    return Instantiator.from_designspace(doc, do_kerning=False)


def merge_japanese(code, japanese):
    # Keep the native outlines of fullwidth forms that reference replaced Latin glyphs.
    for glyph in japanese:
        if glyph.name not in code and any(c.baseGlyph in code for c in glyph.components):
            pen = DecomposingRecordingPointPen(japanese)
            glyph.drawPoints(pen)
            glyph.clearContours()
            glyph.clearComponents()
            pen.replay(glyph.getPointPen())
    merge_ufos(code, japanese, layout_handling="ignore", existing_handling="skip")


def build_sources():
    latin = SOURCE / "MPLUS1Code"
    # M PLUS 1 Code already selects the width-500 masters and the matching weight rules.
    doc = DesignSpaceDocument.fromfile(latin / "MPLUS1Code.designspace")
    kana = interpolate_from(SOURCE / "MPLUSU/masters/MPLUSU.designspace")
    kanji = interpolate_from(SOURCE / "MPLUSKanji/masters/M+1p.designspace")
    features = (SOURCE / "scripts/code.fea").read_text(encoding="utf-8")
    OUTPUT.mkdir(parents=True, exist_ok=True)

    for source in doc.sources:
        filename = Path(source.filename).name
        location = InstanceDescriptor(
            location=source.location, familyName=FAMILY, styleName=source.styleName
        )
        path = OUTPUT / filename.replace("MPLUS1Code", PREFIX)
        print(f"- {filename} -> {path}")
        with Font.open(latin / "masters" / filename) as code:
            merge_japanese(code, kana.generate_instance(location))
            merge_japanese(code, kanji.generate_instance(location))
            code.features.text = features
            code.kerning = Kerning()
            code.info.familyName = FAMILY
            code.info.styleMapFamilyName = FAMILY
            code.info.postscriptFontName = None
            code.info.openTypeNamePreferredFamilyName = None
            code.info.openTypeNamePreferredSubfamilyName = None
            code.info.openTypeNameUniqueID = None
            code.info.postscriptIsFixedPitch = False
            # DirectWrite recognizes PANOSE's monospaced proportion without a globally fixed pitch.
            code.info.openTypeOS2Panose = [2, 0, 0, 9, 0, 0, 0, 0, 0, 0]
            code.save(path, overwrite=True, validate=False)
        source.path = str(path.resolve())
        source.familyName = FAMILY
        source.name = f"{FAMILY} {source.styleName}"

    for instance in doc.instances:
        instance.familyName = FAMILY
        instance.name = f"{FAMILY} {instance.styleName}"
        instance.styleMapFamilyName = instance.styleMapFamilyName.replace("M PLUS 1 Code", FAMILY)
        instance.path = instance.path.replace("MPLUS1Code-", f"{PREFIX}-")

    doc.write(OUTPUT / f"{PREFIX}.designspace")


if __name__ == "__main__":
    build_sources()
