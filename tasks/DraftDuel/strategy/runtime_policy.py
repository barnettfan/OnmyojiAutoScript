"""Runtime adapters for the user-supplied 0.0.816 shared DraftDuel policy."""

from module.logger import logger
from tasks.DraftDuel.strategy import lineup
from tasks.DraftDuel.strategy.panel_weights import template_for


def _template_souls(offers, template_keys):
    if not template_keys:
        return {}
    result = {}
    for name in offers:
        row = template_for(name, template_keys.get(name))
        if row and isinstance(row.get('soul'), str):
            result[name] = row['soul']
    return result


def choose_pick(owner, offers, team=(), *, template_keys=None):
    """Use panel data only as a template quality signal, never as primary rank."""
    offers = tuple(offers)
    return lineup.choose_pick(offers, team=team,
                              template_souls=_template_souls(offers, template_keys or {}))


def choose_joint_pick(owner, own_offers, mate_offers, *, own=(), mate=(),
                      own_template_keys=None, mate_template_keys=None):
    """Jointly score both accounts' concurrent offers against their shared pool."""
    own_offers, mate_offers = tuple(own_offers), tuple(mate_offers)
    return lineup.choose_joint_pick(
        own_offers, mate_offers, own=own, mate=mate,
        own_template_souls=_template_souls(own_offers, own_template_keys or {}),
        mate_template_souls=_template_souls(mate_offers, mate_template_keys or {}),
    )


def _log_composition(names):
    counts = lineup.composition_counts(names)
    tags = [f'{label}×{counts[tag]}' for tag, label in lineup.ROLE_LABELS.items() if counts[tag]]
    logger.info(f'DraftDuel 0.0.816 闭环 | {", ".join(tags)} | '
                f'纯火×{counts["pure_fire"]} 保护×{counts["protect"]} 节奏×{counts["tempo"]}')


def plan_lineup(owner, available, *, team_size=3, locked=(), field_weights=None):
    result = lineup.plan_lineup(available, team_size=team_size, locked=locked,
                                field_weights=field_weights)
    _log_composition(result)
    return result


def plan_duel_lineup(owner, own, mate, *, locked=(), mate_locked=(), field_weights=None):
    best = lineup.plan_duel_lineup(own, mate, locked=locked, mate_locked=mate_locked,
                                   field_weights=field_weights, prioritize_minimum_roles=True)
    _log_composition(best[0] + best[1])
    return best
