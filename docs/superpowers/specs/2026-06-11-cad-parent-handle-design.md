# CAD Attribute Parent Handle Design

## Goal

Preserve the owning `INSERT` handle on parsed `ATTRIB` entities so deterministic rules can associate block attributes with one exact block-reference instance.

## Selected Approach

CAD Worker will add `geometry.parentHandle` to every parsed `ATTRIB`. The value is the DXF handle of the model-space `INSERT` that owns the attribute.

This uses the existing `WorkerEntity.geometry` and `ParsedEntity.rawJson` contract. It does not add a database column or schema migration. The entity API already exposes the geometry map, so the relationship remains inspectable without another DTO field.

Alternatives rejected:

- A dedicated database column is explicit but expands H2, DM8, JPA, DTO, migration, and compatibility work without a current query requirement.
- Inferring ownership from block name or coordinates is ambiguous and would create non-auditable associations.

## Data Flow

1. `cad_worker.app.parser._entity_records()` reads the model-space `INSERT` handle.
2. Each owned `ATTRIB` is normalized with both `blockName` and `geometry.parentHandle`.
3. Spring Boot stores the complete worker entity JSON in `ParsedEntity.rawJson`.
4. `WeldSymbolCodeRule` reads each `WELD_SYMBOL` entity's `cadHandle`.
5. The rule accepts that symbol only when a non-empty `WELD_CODE` attribute has the same `parentHandle`.

## Compatibility

Old parsed records may not contain `parentHandle`. If all weld attributes lack this field, the rule retains the existing version-level fallback:

- no populated `WELD_CODE` anywhere: report each weld symbol;
- at least one populated `WELD_CODE`: do not claim per-symbol completeness.

Once parent handles are present, the rule performs strict per-instance matching and reports only unmatched symbols.

## Verification

- Parser unit test proves `ATTRIB.geometry.parentHandle == INSERT.handle`.
- Rule tests cover two weld symbols where only one has a matching code.
- Existing version-level tests continue to pass for legacy raw JSON without parent handles.
- Golden E2E contains a mixed weld-symbol case and verifies the issue points to the unmatched `INSERT`.
- Full MVP acceptance remains the final gate.

