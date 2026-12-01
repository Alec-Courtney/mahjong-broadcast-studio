"""The UI-only entry point keeps its match state apart from the event library."""
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT/'src')]
from PySide6.QtCore import QEvent
from PySide6.QtWidgets import QApplication
from console import Console
from overlays import OverlayManager
from run import StudioWindows, create_model

APP = QApplication.instance() or QApplication([])


class StandaloneDeskTests(unittest.TestCase):
    def test_managed_startup_reads_active_event_instead_of_an_obsolete_root_session(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'tests') as folder:
            root = Path(folder)
            model = create_model(root)
            model.set_score(0, 41000)
            identity = model.event['id']
            (root/'session.json').write_text('broken obsolete session', encoding='utf-8')
            reopened = create_model(root)
            self.assertEqual(reopened.event['id'], identity)
            self.assertEqual(reopened.state['players'][0]['score'], 41000)
            self.assertEqual((root/'session.json').read_text(encoding='utf-8'), 'broken obsolete session')

    def test_workbench_starts_without_capture_and_hands_its_event_and_drafts_to_one_console(self):
        from event_workspace import ResultsDialog
        from system_settings import SystemSettingsDialog
        with tempfile.TemporaryDirectory(dir=ROOT/'tests') as folder:
            model=create_model(folder)
            studio=StudioWindows(model)
            try:
                with patch('overlays.OverlayManager',side_effect=AssertionError('capture started while managing events')):
                    home=studio.start()
                    for page in (1,2,3,4,5,0):home.nav.setCurrentRow(page)
                    home.new_name.setText('第二赛事');home.create_event()
                    with patch.object(ResultsDialog,'exec',return_value=0):home.show_confirmed_results()
                    with patch.object(SystemSettingsDialog,'exec',return_value=0):home.open_system_settings()
                    self.assertTrue(home.isVisible());self.assertIsNone(studio.console)
                home.nav.setCurrentRow(1)
                home.event_name.setText('待保存的赛事名')
                home.broadcast_setup_button.click()
                desk=studio.console
                self.assertTrue(desk.isVisible())
                self.assertIs(desk.event_workspace,home)
                self.assertIs(home.broadcast_settings.tabs.currentWidget(),home.broadcast_settings.categories['presentation'])
                self.assertEqual(home.event_name.text(),'待保存的赛事名')
                self.assertIn('general',home.dirty_sections())
                home.save_general()
                self.assertEqual(model.event['name'],'待保存的赛事名')
                home.go_to_desk()
                self.assertFalse(home.isVisible())
                self.assertIs(studio.open_desk(),desk)
            finally:
                if studio.console:
                    studio.console.close();studio.console.deleteLater()
                if studio.workbench:studio.workbench.deleteLater()
                studio.close()
                APP.sendPostedEvents(None,QEvent.Type.DeferredDelete);APP.processEvents()

    def test_global_startup_choice_survives_restart_and_ui_only_opens_the_desk(self):
        from system_settings import SystemSettingsDialog
        with tempfile.TemporaryDirectory(dir=ROOT/'tests') as folder:
            model=create_model(folder)
            studio=StudioWindows(model)
            home=studio.start()
            settings=SystemSettingsDialog(home)
            try:
                settings.startup_page.setCurrentIndex(settings.startup_page.findData('console'))
                self.assertTrue(settings.apply())
            finally:
                settings.close();settings.deleteLater();home.close();home.deleteLater();studio.close()
            for standalone in (False,True):
                saved=create_model(folder,ui_only=standalone)
                self.assertEqual(saved.settings['startup_page'],'console')
                if standalone:saved.settings['startup_page']='events'
                studio=StudioWindows(saved)
                with patch.object(studio,'open_desk') as open_desk:
                    studio.start()
                    open_desk.assert_called_once_with()
                    self.assertIsNone(studio.workbench)
                studio.close()
            APP.sendPostedEvents(None,QEvent.Type.DeferredDelete);APP.processEvents()

    def test_ui_only_starts_without_touching_even_a_broken_library(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'tests') as folder:
            root = Path(folder)
            (root/'library.json').write_text('broken library', encoding='utf-8')
            model = create_model(root, ui_only=True)
            self.assertTrue(model.ui_only)
            self.assertIsNone(model.event_store)
            self.assertIsNone(model.event)
            model.set_score(0, 42000)
            model.setting('console_theme', 'light')
            model.save()
            restarted = create_model(root, ui_only=True)
            self.assertEqual(restarted.state['players'][0]['score'], 42000)
            self.assertEqual(restarted.settings['console_theme'], 'light')
            self.assertEqual((root/'library.json').read_text(encoding='utf-8'), 'broken library')
            self.assertFalse((root/'events').exists())

    def test_ui_only_shows_table_controls_without_event_navigation(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'tests') as folder:
            model = create_model(Path(folder), ui_only=True)
            model.settings['show_overlays'] = False
            manager = OverlayManager(model)
            main = Console(model, manager)
            try:
                for key in ('events', 'reports', 'event_settings', 'matches'):
                    self.assertNotIn(key,main.management_actions)
                self.assertFalse(main.new_match_button.isHidden())
                self.assertIn('独立导播', main.event_label.text())
                main.new_event_match()
                self.assertIsNone(model.event_store)
                self.assertFalse((Path(folder)/'library.json').exists())
            finally:
                main.workspace.dispose(); main.shortcuts.dispose(); main.language_controller.dispose()
                APP.removeEventFilter(main)
                main.hide(); main.deleteLater(); manager.close()
                APP.sendPostedEvents(None, QEvent.Type.DeferredDelete); APP.processEvents()


if __name__ == '__main__':
    unittest.main()
