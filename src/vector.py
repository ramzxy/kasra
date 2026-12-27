"""One contextual rule per input vector, dispatching additions to all units."""

from fontTools.ttLib.tables import otTables as ot


def vector_subtables(groups, weights, gap, unit_count, add, cov, recs):
    # A match starts at a single slot. The next 'gap' slots and all units
    # are font-private contiguous glyphs. Class zero matches every later
    # glyph (none of them are in this slot's alphabet). Never cross text.
    active = [(groups[k], row) for k, row in weights.items() if any(row)]
    out = []
    for start in range(0, len(active), 160):
        chunk = active[start : start + 160]
        table = ot.ContextSubst()
        table.Format = 2
        table.ClassDef = ot.ClassDef()
        table.ClassDef.classDefs = {
            g: i for i, (group, _) in enumerate(chunk, 1) for g in group
        }
        assert len(table.ClassDef.classDefs) == sum(len(group) for group, _ in chunk)
        table.Coverage = cov(table.ClassDef.classDefs)
        table.SubClassSet = [None]
        for group, row in chunk:
            assert len(row) == unit_count
            rule = ot.SubClassRule()
            rule.Class = [0] * (gap + unit_count)
            rule.GlyphCount = 1 + len(rule.Class)
            rule.SubstLookupRecord = recs(
                [(1 + gap + j, add(j, w)) for j, w in enumerate(row) if w]
            )
            rule.SubstCount = len(rule.SubstLookupRecord)
            entry = ot.SubClassSet()
            entry.SubClassRule = [rule]
            entry.SubClassRuleCount = 1
            table.SubClassSet.append(entry)
        table.SubClassSetCount = len(table.SubClassSet)
        out.append(table)
    return out
