# Section Mark Identity Design

## Goal

Require every `SECTION_MARK` block-reference instance to own a non-empty section identifier while remaining compatible with common enterprise CAD attribute-tag variants.

## Evidence Basis

DXF `ATTRIB` entities are text values associated with tags and are normally attached to an `INSERT`. The tag is defined by the block template rather than by a universal section-mark standard. Therefore the rule must use a controlled semantic alias list instead of assuming one globally fixed tag.

Primary references:

- [ezdxf ATTRIB documentation](https://ezdxf.readthedocs.io/en/stable/blocks/attrib.html)
- [ezdxf block attribute concepts](https://ezdxf.readthedocs.io/en/stable/concepts/blocks.html)
- [Autodesk attribute definition reference](https://help.autodesk.com/view/OARX/2024/ITA/?caas=caas%2Fdocumentation%2FCIV3D%2F2014%2FITA%2FfilesACD%2FGUID-63FE1010-F9D4-46CF-A246-CAAAFA60560B-htm.html)

## Accepted Tags

The canonical semantic field is "section identifier". The first supported aliases are:

- `SEC_ID`
- `SECTION_ID`
- `SEC_NO`
- `SECTION_NO`

Tags are normalized to uppercase alphanumeric characters before comparison. This accepts harmless formatting variants such as `section-id` or `Section No`, but does not use fuzzy matching or inspect arbitrary text.

## Instance Association

The rule uses `ATTRIB.geometry.parentHandle` to associate an identifier with one exact `SECTION_MARK` CAD handle. When parent handles exist, only unmatched section marks generate issues.

Legacy parsed records without parent handles keep conservative behavior:

- no populated accepted identifier anywhere: report every section mark;
- at least one populated accepted identifier: do not claim per-instance completeness.

## Shared Rule Support

The existing weld-symbol rule and the new section-mark rule have the same ownership algorithm. A shared helper in `BaseReviewRule` will:

1. select block-reference instances by block-name token;
2. select populated attributes by normalized tag aliases;
3. match attributes to block references by parent handle;
4. apply the legacy fallback when no attribute carries a parent handle.

This helper remains deterministic and does not infer relationships from coordinates.

## Verification

- Unit tests cover mixed section marks where only one owns a valid alias.
- Unit tests prove an alternate alias such as `SECTION_NO` is accepted.
- Existing weld-symbol tests continue to pass through the shared helper.
- A new golden DXF contains two `SECTION_MARK` instances, one with `SEC_ID` and one without an identifier.
- Golden E2E verifies the issue points to the unmatched instance and that a matched sibling exists.
- The full MVP acceptance runner remains the final release gate.
