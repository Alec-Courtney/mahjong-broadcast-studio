"""Manual rounds keep the scoring ledger separate from cumulative hand stats."""
import copy
import os
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QInputDialog

import ranking_reports as reports
import team_rounds as rounds
import tournament
from event_history import EventHistoryDialog
from event_results import prepare_result, record_result
from event_store import EventStore
from event_workspace import EventWorkspaceDialog
from model import Model
from sidebar_paging import sidebar_page_data
from team_round_controls import AdvanceDialog

APP = QApplication.instance() or QApplication([])


class TeamRoundTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=ROOT/'tests')
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.model = Model(self.root)
        self.store = EventStore(self.model)
        self.store.create('分轮测试', 'team_league')
        roster = [dict(id=f'p{i}', name=f'选手{i}', team_id=team, team=team,
                       games=2, base_points=3.5, stats=dict(hands=20, wins=5),
                       result_baseline=dict(counts=[1,0,1,0], max_score=43000))
                  for i,team in enumerate('ABCDEFGHABCD')]
        self.model.configure_broadcast(dict(roster=roster, seats=['p0','p1','p2','p3']))
        self.store.update(qualification_count=4, team_cutoff=2, planned_games=10,
                          team_baselines={'H':dict(points=-21.3, games=4),'G':dict(points=21.3)})
        self.first = self.record(['p0','p1','p2','p3'])

    def record(self, seats):
        record = prepare_result(self.model,seats,[40100,31000,20000,8900])
        record_result(self.store,record)
        return record

    def report(self, mode='team', n=None):
        return reports.report(self.model.state, self.model.event, mode, round_number=n)

    def check_live(self, mode):
        rows = tournament.standings(self.model.state, mode)
        self.assertEqual([(r['id'],r['points'],r['games']) for r in rows],
                         [(r['id'],r['points'],r['played']) for r in self.report(mode)['rows']
                          if not r.get('eliminated_round')])

    def test_manual_list_is_independent_of_cutoff_and_baselines(self):
        before = self.report()
        original = copy.deepcopy(self.model.state['broadcast'])
        rows = before['rows']
        self.assertEqual(before['cutoff'], 2)
        for r in rows:self.assertEqual(r['cutoff_gap'], round(r['points']-rows[1]['points'],4))
        rounds.advance(self.model, ['B','C','D','G','H'], next_cutoff=3, planned_games=5)
        self.assertEqual(self.model.state['broadcast']['roster'],original['roster'])
        self.assertEqual(self.model.state['broadcast']['matches'],original['matches'])
        self.assertEqual(self.report(n=1)['rows'], rows)
        self.assertEqual(self.report(n=1)['cutoff'],2)
        self.assertEqual(self.report()['cutoff'],3)
        report=self.report()
        teams={r['id']:r for r in report['rows'] if not r.get('eliminated_round')}
        self.assertEqual(set(teams),set('BCDGH'))
        out=report['rows'][5:]
        self.assertEqual([r['id'] for r in out], [r['id'] for r in rows if r['id'] not in teams])
        self.assertEqual([r['rank'] for r in out], [6,7,8])
        for row in out:
            self.assertEqual(row['eliminated_round'],1)
            self.assertIsNone(row['cutoff_gap'])
            self.assertIsNone(row['leader_gap'])
            old=next(r for r in rows if r['id']==row['id'])
            for key in ('points','games','counts'):self.assertEqual(row[key],old[key])
            for key in report['columns']:
                self.assertEqual(reports.report_cell_fill(report,row,key),reports.ELIMINATED_FILL)
                self.assertEqual(reports.report_cell_color(report,row,key),reports.ELIMINATED_TEXT)
        sidebar=sidebar_page_data(self.model,'team')
        self.assertEqual([(r['id'],r['points']) for r in sidebar['all_rows']],
                         [(r['id'],r['points']) for r in report['rows'][:5]])
        self.assertEqual(teams['H']['points'],-10.7)
        self.assertEqual(teams['G']['points'],10.7)
        self.assertEqual(teams['G']['games'],'0/5')
        for r in self.report('individual')['rows']:
            self.assertEqual([r[k] for k in ('points','raw_points','played','first','second','third','fourth')], [0]*7)
            self.assertEqual((r['max_score'],r['hands'],r['win_rate']), (None,20,.25))
        self.check_live('team')
        self.check_live('individual')
        self.assertIsNone(tournament.table_standings(self.model.state,'team')[0]['rank'])
        self.assertEqual(len(tournament.qualification(self.model.state)['rows']),4)
        with self.assertRaisesRegex(ValueError,'晋级队伍'):self.record(['p0','p1','p2','p3'])
        self.model.matches.start_with_seats(['p1','p2','p3','p7'])
        self.assertTrue(all(r['rank'] for r in tournament.table_standings(self.model.state, 'team')))
        self.assertEqual(len(tournament.qualification(self.model.state)['rows']),4)

    def test_three_rounds_correction_penalty_reload_and_backup(self):
        self.assertIn('常规赛', self.report()['title'])
        rounds.advance(self.model,list('ABCDE'),next_cutoff=1)
        self.assertIn('半决赛', self.report('individual')['title'])
        second = self.record(['p0','p1','p2','p4'])
        self.assertEqual(self.report('individual')['rows'][0]['raw_points'],15.1)
        points = {r['id']:r['points'] for r in self.report()['rows'] if not r.get('eliminated_round')}
        carried = rounds.half_points(next(r['points'] for r in self.report(n=1)['rows'] if r['id']=='A'))
        earned = next(r['points'] for r in second['results'] if r['team_id']=='A')
        sidebar = sidebar_page_data(self.model,'team')['all_rows']
        self.assertEqual({r['id']:r['points'] for r in sidebar}, points)
        self.assertEqual(next(r['points'] for r in sidebar if r['id']=='A'),round(carried+earned,4))
        self.assertFalse(any('cutoff_gap' in row or 'eliminated_round' in row for row in sidebar))
        with self.assertRaises(ValueError):rounds.reopen(self.model)
        rounds.advance(self.model,list('ABCE'))
        self.assertIn('决赛',self.report()['title'])
        self.assertEqual(rounds.default_name(4),'第 4 轮')
        self.assertEqual(self.report()['cutoff'],0)
        self.assertEqual(self.report(n=2)['cutoff'],1)
        self.assertEqual([r.get('eliminated_round') for r in self.report()['rows']], [None]*4+[2,1,1,1])
        self.assertEqual({r['id']:r['points'] for r in self.report()['rows'] if not r.get('eliminated_round')},
                         {i:rounds.half_points(points[i]) for i in 'ABCE'})
        self.model.records.save_penalty(self.first['id'], scope='team', target='A', points=4,
                                        time='2026-12-15T09:00:00+08:00',reason='判罚',note='')
        self.assertEqual(self.report()['rows'][0]['points'],rounds.half_points(points['A'])-1)
        change = prepare_result(self.model,second['seats'],[9000,20000,31000,40000],match_id=second['id'])
        record_result(self.store,change)
        self.assertEqual(rounds.active_teams(self.model.state),set('ABCE'))
        self.check_live('team')
        before = [self.report(n=i)['rows'] for i in (1,2,3)]
        self.model = Model(self.root)
        self.store = EventStore(self.model)
        self.assertEqual([self.report(n=i)['rows'] for i in (1,2,3)],before)
        file = self.root/'rounds.mjbackup'
        self.model.export_data(file)
        self.store.import_new(file)
        self.assertEqual([self.report(n=i)['rows'] for i in (1,2,3)],before)

    def test_rollback_and_failed_save(self):
        before = copy.deepcopy((self.model.state,self.model.event))
        with patch.object(self.model,'_save_snapshot',side_effect=OSError('失败')):
            with self.assertRaises(OSError):rounds.advance(self.model,list('ABCD'))
        self.assertEqual((self.model.state,self.model.event),before)
        for teams in [[],['W'],['A','A']]:
            with self.assertRaises(ValueError):rounds.advance(self.model,teams)
        original = self.report()
        rounds.advance(self.model,list('ABCD'))
        with self.assertRaises(ValueError):rounds.advance(self.model,list('ABCD'))
        rounds.reopen(self.model)
        self.assertEqual(self.report()['rows'],original['rows'])
        self.assertEqual(self.report()['cutoff'],2)
        self.assertFalse(self.model.undo)
        self.store.create('个人', 'individual_league')
        with self.assertRaises(ValueError):rounds.advance(self.model,list('ABCD'))

    def test_live_hands_cross_rounds_only_in_technical_columns(self):
        def finish():
            self.model.field('roundIndex',7)
            self.model.field('dealer',3)
            self.model.settle(dict(type='ron',winner=0,loser=1,han=3,fu=30),None)
            self.model.matches.confirm_finished()
        def player(n):
            return next(r for r in self.report('individual',n)['rows'] if r['id']=='p0')
        self.model.riichi(0)
        with self.assertRaises(ValueError):rounds.advance(self.model,list('ABCD'))
        finish()
        old=player(1)
        self.assertEqual(old['hands'],21)
        archived=copy.deepcopy(self.model.state['broadcast']['matches'])
        rounds.advance(self.model,list('ABCD'))
        self.assertIsNone(tournament.final_settlement_summary(self.model.state,'team'))
        self.assertEqual(tournament._projected_standings(self.model.state,'team'),
                         tournament.standings(self.model.state,'team'))
        self.assertEqual(player(2)['riichi'],1)
        self.model.matches.start_next()
        self.assertEqual(archived,self.model.state['broadcast']['matches'])
        finish()
        self.assertEqual(player(1),old)
        row=player(2)
        self.assertEqual((row['played'],row['first'],row['hands'],row['wins']), (1,1,22,7))
        self.check_live('team')
        self.check_live('individual')

    def test_stage_validation_and_custom_columns(self):
        self.store.update(report_columns={'team':['rank','team','points']})
        rounds.advance(self.model, list('ABCD'), next_cutoff=2)
        self.assertIn('cutoff_gap',self.report()['columns'])
        for patch_values in [dict(advanced=['B','missing']),dict(advanced=['B','B']),
                             dict(match_ids=['same','same']),dict(settings={})]:
            state=copy.deepcopy(self.model.state)
            state['broadcast']['team_rounds'][0].update(patch_values)
            with self.assertRaises(ValueError):tournament.validate_broadcast(state)

    def test_names_persist_and_do_not_change_results(self):
        first = self.report()['rows']
        self.store.update(team_round_names=rounds.renamed(self.model.event,1,'  秋季联赛  '))
        rounds.advance(self.model,list('ABCD'),next_name='总决赛')
        self.assertEqual(self.report(n=1)['rows'],first)
        with self.assertRaises(ValueError):self.store.update(team_round_names={'2':'a\nb'})
        with self.assertRaises(ValueError):self.store.update(team_round_names={'1':'名'*33})
        filename=self.root/'named.mjbackup'
        self.model.export_data(filename)
        self.store.import_new(filename)
        self.assertIn('秋季联赛',self.report(n=1)['title'])
        self.assertIn('总决赛',self.report('individual')['title'])
        rounds.reopen(self.model)
        self.assertEqual(self.report()['rows'],first)
        self.store.update(team_round_names=rounds.renamed(self.model.event,1,''))
        self.assertIn('常规赛',self.report()['title'])

    def test_workspace_cutoff_preview_history_and_export(self):
        w = EventWorkspaceDialog(model=self.model)
        self.addCleanup(w.deleteLater)
        w.nav.setCurrentRow(3)
        with patch.object(QInputDialog,'getInt',return_value=(1,True)):
            w.cutoff_button.click()
        self.assertEqual(w.report_data['cutoff'],1)
        self.assertEqual(self.model.event['qualification_count'],4)
        dialog=AdvanceDialog(w)
        self.assertEqual(dialog.next_name.text(),'半决赛')
        dialog.next_name.setText('季后赛')
        self.assertEqual(dialog.selected_ids(),[])
        for i in range(1,6):dialog.teams.item(i,0).setCheckState(Qt.CheckState.Checked)
        self.assertTrue(dialog.confirm.isEnabled())
        dialog.accept()
        self.assertTrue(dialog.result(),dialog.error.text())
        self.assertEqual(w.report_round.currentData(),2)
        self.assertEqual(w.report_round.currentText(),'季后赛（当前）')
        self.assertEqual(w.report_table.rowCount(),8)
        self.assertEqual(w.report_table.item(5,1).background().color().name(),reports.ELIMINATED_FILL)
        self.assertEqual(AdvanceDialog(w).teams.rowCount(),5)
        w.preview_report()
        preview=w.report_preview
        self.addCleanup(preview.close)
        preview.round.setCurrentIndex(1)
        preview.round.activated.emit(1)
        self.assertEqual(w.report_table.rowCount(),8)
        self.assertFalse(w.advance_button.isEnabled())
        self.assertFalse(w.manual_result_button.isEnabled())
        self.assertIn('常规赛',preview.data['title'])
        with patch.object(QInputDialog,'getText',return_value=('预选赛',True)):
            w.rename_round_button.click()
        self.assertEqual(w.report_round.currentData(),1)
        self.assertEqual(w.report_round.currentText(),'预选赛')
        self.assertEqual(preview.round.currentText(),'预选赛')
        self.assertIn('预选赛',w.report_filename())
        self.assertIn('预选赛',preview.data['title'])
        self.assertIn('季后赛',self.report()['title'])
        layout=reports.report_layout(preview.data)
        y=layout['top']+layout['header_height']+layout['heights'][0]
        self.assertEqual(preview.image.pixelColor(layout['margin']+25,y).name(),'#d33130')
        history=EventHistoryDialog(w,self.model.state,self.model.event)
        history.ranking_round.setCurrentIndex(1)
        history.ranking_mode.setCurrentIndex(1)
        self.assertEqual(history.ranking_table.rowCount(),8)
        path=self.root/'history.xlsx'
        reports.export_xlsx(self.model.state,self.model.event,path,round_number=1)
        with zipfile.ZipFile(path) as book:
            for number in (1,2):
                self.assertIn('预选赛',book.read(f'xl/worksheets/sheet{number}.xml').decode())
        reports.export_xlsx(self.model.state,self.model.event,path)
        with zipfile.ZipFile(path) as book:
            self.assertIn(reports.ELIMINATED_FILL[1:].upper(),book.read('xl/styles.xml').decode())
        self.assertEqual(rounds.current_number(self.model.state),2)
        self.assertEqual(len(tournament.standings(self.model.state,'team')),5)
        w._allow_close=True
        w.close()
