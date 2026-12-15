"""Round selection, manual advancement and the visual cutoff in ranking tables."""
from PySide6.QtCore import Qt, QSignalBlocker
from PySide6.QtGui import QColor, QPen
from PySide6.QtWidgets import QDialog, QHeaderView, QLabel, QLineEdit, QStyledItemDelegate, QVBoxLayout

import ranking_reports as reports
import team_rounds
from event_teams import assigned_team_id
from ui_widgets import button, integer, item, note, row, size_dialog, table


class CutoffDelegate(QStyledItemDelegate):
    def paint(self, painter, option, index):
        super().paint(painter, option, index)
        if index.row() + 1 == self.parent().property('cutoff'):
            painter.save()
            painter.setPen(QPen(QColor('#d33130'), 3))
            rect = option.rect.adjusted(0, 0, 0, -1)
            painter.drawLine(rect.bottomLeft(), rect.bottomRight())
            painter.restore()


def load_rounds(combo, state, event, number=None):
    current = team_rounds.current_number(state)
    combo.setVisible(event['kind'] == 'team_league')
    reset = combo.property('eventId') != event['id'] or combo.count() != current
    if reset or combo.property('roundNames') != event.get('team_round_names', {}):
        with QSignalBlocker(combo):
            selected = current if reset else combo.currentData()
            combo.setProperty('eventId', event['id'])
            combo.setProperty('roundNames', event.get('team_round_names', {}))
            combo.setProperty('i18n_literal', True)
            combo.clear()
            for label, value in team_rounds.round_choices(state, event):
                combo.addItem(label, value)
            combo.setCurrentIndex(combo.findData(selected))
    if number is not None:
        with QSignalBlocker(combo):
            combo.setCurrentIndex(combo.findData(number))


class AdvanceDialog(QDialog):
    def __init__(self, workspace):
        super().__init__(workspace)
        self.model = workspace.model
        self.source = self.model.state, self.model.event
        self.number = team_rounds.current_number(self.model.state)
        self.setWindowTitle(team_rounds.round_name(self.model.event, self.number)+' · 手动选择晋级队伍')
        size_dialog(self, 800, 640)
        layout = QVBoxLayout(self)
        layout.addWidget(note('勾选进入下一轮的队伍。红线只作参考，可跨线选择，队数不限。'))
        data = reports.report(*self.source, 'team')
        eligible = {assigned_team_id(p) for p in team_rounds.available_players(self.model.state)}
        self.teams = table(['晋级', '排名', '队伍', '本轮积分', '距晋级线', '下轮带入'])
        self.teams.setItemDelegate(CutoffDelegate(self.teams))
        self.teams.setProperty('cutoff', data['cutoff'])
        self.teams.horizontalHeader().setStretchLastSection(False)
        self.teams.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        candidates = [r for r in data['rows'] if not r.get('eliminated_round')]
        self.teams.setRowCount(len(candidates))
        for index, team in enumerate(candidates):
            check = item('', team['id'], editable=False)
            check.setCheckState(Qt.CheckState.Unchecked)
            if team['id'] not in eligible:
                check.setFlags(Qt.ItemFlag.NoItemFlags)
                check.setToolTip('请先为队伍分配可用选手')
            self.teams.setItem(index, 0, check)
            for column, key in enumerate(('rank','team','points','cutoff_gap'), 1):
                cell = item(reports.display(key, team[key]), editable=False)
                reports.style_table_item(cell, data, team, key, index)
                self.teams.setItem(index, column, cell)
            carry = item(f"{team_rounds.half_points(team['points']):+.1f}", editable=False)
            carry.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.teams.setItem(index, 5, carry)
        layout.addWidget(self.teams, 1)
        self.summary = QLabel()
        layout.addWidget(self.summary)
        self.next_name = QLineEdit(team_rounds.round_name(self.model.event, self.number+1))
        self.next_name.setMaxLength(team_rounds.NAME_LIMIT)
        self.next_name.setPlaceholderText(team_rounds.default_name(self.number+1))
        layout.addLayout(row('下轮名称', self.next_name))
        self.next_line = integer(0, 200)
        self.next_line.setSpecialValueText('不设线')
        self.next_line.setSuffix(' 名后')
        self.plan = integer(0, 1000000)
        self.plan.setSpecialValueText('未设置')
        layout.addLayout(row('下轮晋级线', self.next_line, '下轮每队计划场次', self.plan, 1))
        layout.addWidget(note('晋级队积分折半，四舍五入到 0.1 pt。未勾选的队伍保留出局成绩，在下一轮灰显。'
                              '个人积分、素点、场次和顺位重新统计，技术数据继续累计。下轮录入成绩前可撤回晋级。'))
        self.error = note('')
        self.error.setObjectName('error')
        layout.addWidget(self.error)
        self.confirm = button('确认进入下一轮', self.accept)
        self.confirm.setObjectName('primary')
        layout.addLayout(row(button('取消', self.reject), 1, self.confirm))
        self.teams.itemChanged.connect(self.update_count)
        self.teams.cellClicked.connect(self.toggle_team)
        self.update_count()

    def toggle_team(self, index, column):
        cell = self.teams.item(index, 0)
        if column and cell.flags() & Qt.ItemFlag.ItemIsEnabled:
            checked = cell.checkState() == Qt.CheckState.Checked
            cell.setCheckState(Qt.CheckState.Unchecked if checked else Qt.CheckState.Checked)

    def selected_ids(self):
        return [cell.data(Qt.ItemDataRole.UserRole) for i in range(self.teams.rowCount())
                if (cell := self.teams.item(i, 0)).checkState() == Qt.CheckState.Checked]

    def update_count(self, *_):
        count = len(self.selected_ids())
        self.summary.setText(f'已选 {count} 队')
        self.confirm.setEnabled(count > 0)

    def accept(self):
        if self.source != (self.model.state, self.model.event):
            self.error.setText('赛事或成绩已改变，请重新打开晋级名单')
            return
        try:
            team_rounds.advance(self.model, self.selected_ids(), next_cutoff=self.next_line.value(),
                                planned_games=self.plan.value(), next_name=self.next_name.text())
        except (ValueError, OSError) as error:
            self.error.setText(str(error))
            return
        super().accept()
