"""One isolated worker per corpus, with all historical follow-ups in execution order."""

from time import perf_counter

from .cell_projection import CellProjection
from .choice_catalog import follow as follow_catalog
from .core import chunks, claims, encoder, retrieve, source, vectors
from .snapshot import bundle
from .core import dependency_index as graph
from .declared_lists import DeclaredLists
from .definition_specificity import follow as follow_definition
from .discovery import expand_roles, fusion_expand, lexical_expand, sentence_followup
from .entity_paths import EntityPaths
from .explicit_table_refs import ExplicitTableRefs
from .outcome_followup import OutcomeFollowup
from .owned_row_tables import OwnedRowTables
from .owner_table_replay import build_table_index, recover
from .precision_qualifiers import PrecisionQualifiers
from .reference_binding import ReferenceBinding
from .reverse_constraints import ReverseConstraints
from .rule_family_dependencies import follow as rule_family
from .section_replay import discover
from .shared_concept_rules import follow as shared_concept
from .srd_condition_dependencies import ConditionDependencies
from .srd_path_rank import PathRank
from .srd_table_dependencies import TableDependencies
from .support_replay import follow_support
from .table_followup import TableFollowup
from .unit_conversion_followup import UnitConversionFollowup

path_rank = PathRank(graph, source["relations"], claims, vectors)
table_dependencies = TableDependencies(graph, source["relations"], chunks)
condition_dependencies = ConditionDependencies(graph, source["relations"], chunks)
structured = {}
if not bundle.get("source_only"):
    if not bundle.get("without_srd_routes"):
        from .action_conditions import follow as action_condition
        from .class_level_rules import follow as class_rules
        from .entity_glossary_exact_section import follow as glossary
        from .named_spell_dependencies import follow as named_spell_dependencies

        structured.update(
            class_rules=class_rules,
            glossary=glossary,
            action_condition=action_condition,
        )
    structured["shared_concept"] = shared_concept
    if not bundle.get("without_srd_routes"):
        structured["named_spell_dependencies"] = named_spell_dependencies
    structured["rule_family"] = rule_family
owner_tables = build_table_index(source)
entity_paths = EntityPaths(source, chunks)
reference_binding = ReferenceBinding(source, chunks)
reverse_constraints = ReverseConstraints()
declared_lists = DeclaredLists()
owned_rows = OwnedRowTables()
table_followup = TableFollowup()
outcome_followup = OutcomeFollowup()
explicit_refs = ExplicitTableRefs()
unit_conversion = UnitConversionFollowup()
projection = CellProjection(chunks)
qualifiers = PrecisionQualifiers()


def search(question):
    t = perf_counter()
    encoder.encode.cache_clear()
    row = retrieve(question)
    packet = set(row["ids"])
    pre = set(row["before_dependencies"])
    additions = lexical_expand(question, pre, packet) | fusion_expand(
        question, pre, packet
    )
    packet.update(additions)
    packet, role_trace = expand_roles(question, packet, False, False)
    path_additions = path_rank.follow(encoder.encode(question), packet)
    packet.update(path_additions)
    table_additions = table_dependencies.follow(question, packet)
    sentence_additions = sentence_followup(question, packet)
    packet.update(table_additions)
    packet.update(sentence_additions)
    spell_additions = {}
    packet.update(spell_additions)
    condition_additions = (
        {}
        if bundle.get("source_only")
        else condition_dependencies.follow(question, packet)
    )
    packet.update(condition_additions)
    structured_additions = {}
    shared_input = packet.copy()
    for name, follow in structured.items():
        initial = shared_input if name in {"class_rules", "glossary"} else packet
        stage_additions = follow(question, initial)
        structured_additions[name] = stage_additions
        packet.update(stage_additions)
    row["section_routes"] = discover(chunks, {**row, "ids": packet}, question)
    for route in row["section_routes"].values():
        packet.update(route)
    row["owner_table_routes"] = recover(
        owner_tables, chunks, {**row, "ids": packet}, question
    )
    packet.update(row["owner_table_routes"])
    row["entity_routes"] = entity_paths.follow(question, packet)
    packet.update(row["entity_routes"])
    row["reference_routes"] = reference_binding.follow(question, packet)
    packet.update(row["reference_routes"])
    row["definition_routes"] = follow_definition(question, packet, 16)
    row["support_routes"] = follow_support(question, packet, 16)
    packet.update(row["definition_routes"])
    packet.update(row["support_routes"])
    row["catalog_routes"] = follow_catalog(question, packet)
    packet.update(row["catalog_routes"])
    row["reverse_constraint_routes"] = reverse_constraints.follow(question, packet)
    packet.update(row["reverse_constraint_routes"])
    row["declared_list_routes"] = declared_lists.follow(packet)
    packet.update(row["declared_list_routes"])
    row["owned_row_routes"] = owned_rows.follow(question, packet)
    packet.update(row["owned_row_routes"])
    row["table_followup_routes"] = table_followup.follow(question, packet)
    packet.update(row["table_followup_routes"])
    row["outcome_followup_routes"] = outcome_followup.follow(question, packet)
    packet.update(row["outcome_followup_routes"])
    row["explicit_ref_routes"] = explicit_refs.follow(
        question, packet, row["shortlist"]
    )
    packet.update(row["explicit_ref_routes"])
    row["unit_conversion_routes"] = unit_conversion.follow(question, packet)
    packet.update(row["unit_conversion_routes"])
    row["row_definition_routes"] = qualifiers.definitions(question, packet)
    packet.update(row["row_definition_routes"])
    row["table_prose_routes"] = qualifiers.prose(question, packet)
    packet.update(row["table_prose_routes"])
    row["selected_cells"] = projection.select(question, packet)
    return {
        **row,
        "ids": sorted(packet),
        "role_routes": role_trace,
        "structured_additions": structured_additions,
        "condition_additions": condition_additions,
        "named_spell_additions": spell_additions,
        "table_additions": table_additions,
        "sentence_additions": sentence_additions,
        "path_additions": path_additions,
        "seed_query": additions,
        "elapsed_ms": (perf_counter() - t) * 1000,
    }
