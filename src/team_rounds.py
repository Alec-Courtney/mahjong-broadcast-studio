"""Manual team advancement. Only ranking views get a new scoring baseline."""
from __future__ import annotations

import copy
from decimal import Decimal, ROUND_HALF_UP

from event_metadata import now, validate_event, validate_round_settings
from ranking_order import ScoreTimeline, team_identity

ROUND_SETTINGS = ('team_plans', 'player_plans', 'team_baselines', 'planned_games', 'team_cutoff')
DEFAULT_NAMES = ('常规赛', '半决赛', '决赛')
NAME_LIMIT = 32


def default_name(number):
    return DEFAULT_NAMES[number-1] if 1 <= number <= len(DEFAULT_NAMES) else f'第 {number} 轮'


def round_name(event, number):
    return event.get('team_round_names', {}).get(str(number), default_name(number))


def renamed(event, number, text):
    names = dict(event.get('team_round_names', {}))
    text = text.strip()
    if not text or text == default_name(number):
        names.pop(str(number), None)
    else:
        names[str(number)] = text
    return names


def validate_names(names):
    if not isinstance(names, dict):
        raise ValueError('轮次名称设置无效')
    for key, value in names.items():
        if (not isinstance(key, str) or not key.isascii() or not key.isdecimal()
                or key.startswith('0') or len(key) > 5 or not isinstance(value, str)
                or not value.strip() or len(value) > NAME_LIMIT or not value.isprintable()):
            raise ValueError(f'轮次名称须为 1 至 {NAME_LIMIT} 个可显示的单行字符')


def half_points(points):
    value = (Decimal(str(points)) / 2).quantize(Decimal('0.1'), rounding=ROUND_HALF_UP)
    return float(value) or 0.


def cutoff(event):
    return event.get('team_cutoff', event.get('qualification_count', 0))


def cutoff_patch(event, count):
    """Setting a line also reveals the gap column on a customized team board."""
    from ranking_schema import columns
    patch = dict(team_cutoff=count)
    keys = columns(event, 'team')
    if count and 'cutoff_gap' not in keys:
        patch['report_columns'] = dict(event.get('report_columns', {}), team=keys+['cutoff_gap'])
    return patch


def current_number(state):
    return len(state['broadcast'].get('team_rounds', [])) + 1


def round_choices(state, event):
    n = current_number(state)
    return [(round_name(event, i) + ('（当前）' if i == n else ''), i) for i in range(n, 0, -1)]


def active_teams(state):
    rounds = state['broadcast'].get('team_rounds')
    return set(rounds[-1]['advanced']) if rounds else None


def table_already_counted(state):
    return any(state['id'] in stage['match_ids'] for stage in state['broadcast'].get('team_rounds', []))


def available_players(state):
    active = active_teams(state)
    return [p for p in state['broadcast']['roster']
            if not p.get('hidden') and (active is None or team_identity(p) in active)]


def validate_rounds(broadcast):
    from tournament import validate_roster
    from event_teams import assigned_team_id
    from ranking_schema import validate_baseline
    rounds = broadcast.get('team_rounds', [])
    if not isinstance(rounds, list):
        raise ValueError('团队轮次格式无效')
    seen = set()
    eligible = None
    for stage in rounds:
        if not isinstance(stage, dict):
            raise ValueError('团队轮次格式无效')
        ids, teams = stage.get('match_ids'), stage.get('advanced')
        if (not isinstance(ids, list) or not all(isinstance(i, str) for i in ids)
                or seen.intersection(ids) or len(set(ids)) != len(ids)):
            raise ValueError('半庄所属轮次无效')
        seen.update(ids)
        if (not isinstance(teams, list) or not teams or not all(isinstance(i, str) and i for i in teams)
                or len(set(teams)) != len(teams) or eligible is not None and not set(teams) <= eligible):
            raise ValueError('晋级队伍名单无效')
        eligible = set(teams)
        if (not isinstance(stage.get('roster'), list) or not isinstance(stage.get('teams'), dict)
                or not isinstance(stage.get('settings'), dict) or set(stage['settings']) != set(ROUND_SETTINGS)):
            raise ValueError('轮次名册或设置无效')
        validate_roster(stage)
        if not eligible <= {assigned_team_id(p) for p in stage['roster'] if not p.get('hidden')}:
            raise ValueError('晋级队伍不在该轮名册中')
        for p in stage['roster']:
            validate_baseline(p)
        validate_round_settings(stage['settings'])


def historical_view(state, event, number):
    """Keep all hands through the selected round for cumulative technical rates."""
    n = current_number(state)
    if number is None or number == n:
        return state, event
    if not 1 <= number < n:
        raise ValueError('请选择有效的榜单轮次')
    b = state['broadcast']
    rounds = b['team_rounds']
    stage = rounds[number-1]
    ids = {i for r in rounds[:number] for i in r['match_ids']}
    view = dict(b, matches=[m for m in b['matches'] if m['id'] in ids],
                team_rounds=rounds[:number-1], teams=stage['teams'], roster=stage['roster'])
    return dict(state, broadcast=view), dict(event, **stage['settings'])


def scoring_view(state, event=None):
    """Replay each closed round by ID. Corrections change points, never the manual list."""
    b = state['broadcast']
    rounds = b.get('team_rounds')
    if not rounds:
        return state, event
    from ranking_reports import confirmed_matches
    from tournament import _standing_field

    matches = {m['id']: m for m in confirmed_matches(state)}
    first = rounds[0]
    opening = dict(roster=first['roster'], config=first['settings'])
    field = _standing_field({'broadcast': opening}, 'team', [])
    for stage in rounds:
        for identity in stage['advanced']:
            field.setdefault(identity, dict(id=identity, points=0.))
        ledger = ScoreTimeline(field.values())
        for identity in stage['match_ids']:
            match = matches.pop(identity, None)
            if match:
                ledger.record(match, 'team')
        field = {i: dict(id=i, points=half_points(round(ledger.points[i], 4))) for i in stage['advanced']}
    bases = {i: dict(points=row['points'], games=0,
                     name=b.get('teams', {}).get(i, {}).get('name', i)) for i, row in field.items()}
    roster = [dict(p, base_points=0., games=0, result_baseline={},
                   hidden=p.get('hidden', False) or team_identity(p) not in field) for p in b['roster']]
    view = dict(b, roster=roster, matches=list(matches.values()),
                config=dict(b['config'], team_baselines=bases), round_teams=list(field))
    view['previous_round_table'] = table_already_counted(state)
    view.pop('team_rounds')
    return dict(state, broadcast=view), dict(event, team_baselines=bases) if event is not None else None


def _save(model, state, event):
    from tournament import validate_broadcast
    validate_broadcast(state)
    validate_event(event, state)
    model.engine.validate(state)
    event['updated_at'] = now()
    model._publish(model.state, state, copy.deepcopy(model.settings), model.last_info,
                   [], [], None, 'team_round', event=event, display=True)


def advance(model, selected, *, next_cutoff=0, planned_games=0, next_name=None):
    from match_service import require_completed_match
    from ranking_reports import confirmed_matches, active_team_rows
    if (model.event or {}).get('kind') != 'team_league':
        raise ValueError('只有团队积分赛可以分轮晋级')
    require_completed_match(model.state)
    state, event = copy.deepcopy((model.state, model.event))
    b = state['broadcast']
    if state['phase'] != 'finished' and (state.get('pot') or any(
            p.get('riichi') or p.get('melds') for p in state['players'])):
        raise ValueError('请先处理当前半庄')
    rows = active_team_rows(state, event)
    eligible = {team_identity(p) for p in available_players(state)}
    eligible.intersection_update(r['id'] for r in rows if not r['id'].startswith('unassigned:'))
    if not selected or not set(selected) <= eligible or len(set(selected)) != len(selected):
        raise ValueError('请手动勾选有可用选手的晋级队伍')
    if next_cutoff and next_cutoff >= len(selected):
        raise ValueError('下一轮晋级线须小于晋级队数，或设为 0')
    current, _ = scoring_view(state)
    matches = confirmed_matches(current)
    has_baseline = not b.get('team_rounds') and any(r['played'] or r['points'] for r in rows)
    if not matches and not has_baseline:
        raise ValueError('本轮还没有已确认的成绩')
    keys = ('id', 'name', 'team', 'team_id', 'color', 'hidden', 'status', 'games',
            'base_points', 'result_baseline', 'stats', 'baseline_stats')
    settings = {key: copy.deepcopy(event.get(key, {})) for key in ('team_plans','player_plans','team_baselines')}
    settings.update(planned_games=event.get('planned_games', 0), team_cutoff=cutoff(event))
    stage = dict(match_ids=[m['id'] for m in matches], advanced=list(selected), settings=settings,
                 roster=[{k: p[k] for k in keys if k in p} for p in b['roster']],
                 teams={i: {k: t[k] for k in ('name','color') if k in t} for i,t in b.get('teams', {}).items()})
    b.setdefault('team_rounds', []).append(copy.deepcopy(stage))
    if next_name is not None:
        event['team_round_names'] = renamed(event, current_number(state), next_name)
    event.update(cutoff_patch(event, next_cutoff), planned_games=planned_games, team_plans={}, player_plans={})
    _save(model, state, event)


def reopen(model):
    from match_service import require_completed_match
    from ranking_reports import confirmed_matches
    if (model.event or {}).get('kind') != 'team_league' or current_number(model.state) == 1:
        raise ValueError('没有可撤回的晋级名单')
    require_completed_match(model.state)
    if confirmed_matches(scoring_view(model.state)[0]):
        raise ValueError('本轮已有确认成绩，不能撤回晋级')
    state, event = copy.deepcopy((model.state, model.event))
    previous = state['broadcast']['team_rounds'].pop()
    for key in ('team_cutoff', 'planned_games', 'team_plans', 'player_plans'):
        event[key] = previous['settings'][key]
    _save(model, state, event)
