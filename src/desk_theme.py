"""Operator-only palettes. Broadcast artwork never consumes these colors."""
from pathlib import Path
import sys

PALETTES = {
    'dark': dict(bg='#181a1c', panel='#232628', field='#303537', input='#1c1f21',
                 alternate='#282b2d', hover='#3a4142', text='#eaece7', muted='#aeb5b1',
                 disabled='#878f8c', divider='#363a3c', border='#4a5051', accent='#a3c9b2',
                 selected='#374e42', selection_text='#dfefe4', selection_edge='#81b699',
                 row_selected='#374e42', row_text='#dfefe4', row_edge='#81b699',
                 primary='#a3c9b2', primary_text='#17261f', primary_hover='#b8dac6',
                 choice='#44664f', choice_text='#eaf3e9', toggle='#2d3a33', toggle_edge='#657d6e',
                 error='#f1a49e', success='#9ed2ac', pending='#e1bf85',
                 draft='#373024', published='#26392f',
                 riichi='#633c44', riichi_text='#ffe1df', riichi_edge='#cb858a',
                 tenpai='#57472e', tenpai_text='#f7e4b6', tenpai_edge='#ba9c61',
                 scroll_track='#252a2b', scroll_thumb='#77827d',
                 scroll_hover='#94a29a', scroll_pressed='#a9c3b3'),
    'light': dict(bg='#edf1f6', panel='#ffffff', field='#f8fafc', hover='#e7eff8',
                  text='#1f3044', muted='#5f6e80', border='#b8c6d6', accent='#176ca5',
                  selected='#e2eef9', primary='#176ca5', error='#b02d3d', success='#286840',
                  input='#f8fafc', alternate='#edf1f6', disabled='#5f6e80', divider='#b8c6d6',
                  selection_text='#1f3044', selection_edge='#176ca5',
                  row_selected='#176ca5', row_text='#ffffff', row_edge='#176ca5',
                  primary_text='#ffffff', primary_hover='#125f94', choice='#176ca5', choice_text='#ffffff',
                  toggle='#e2eef9', toggle_edge='#176ca5', pending='#176ca5',
                  riichi='#b23241', riichi_text='#ffffff', riichi_edge='#db6876',
                  tenpai='#916124', tenpai_text='#ffffff', tenpai_edge='#be975f',
                  draft='#edf5ff', published='#eaf5ee',
                  scroll_track='#e8eef5', scroll_thumb='#74879e',
                  scroll_hover='#61758d', scroll_pressed='#4c6179'),
}


def palette(settings):
    return PALETTES.get(settings.get('console_theme'), PALETTES['dark'])


def stylesheet(settings, *, control_font_height=None):
    c = dict(palette(settings))
    size_settings = settings if control_font_height is not None else {}
    from typography import desk_length

    def length(value, minimum=0):
        return desk_length(value, size_settings, minimum)

    font_height = control_font_height or 0
    field_y = length(2, 1)
    c.update(field_x=length(7, 4), field_y=field_y,
             field_min=max(font_height, length(28, 22)),
             primary_min=max(font_height, length(32, 24)),
             choice_x=length(4, 3), choice_y=length(3, 2),
             panel_padding=length(6, 3), dock_padding=length(7, 4),
             spin_min=max(font_height, length(30, 23)),
             step_width=length(28, 19), step_arrow=length(16, 11))
    c['step_gutter'] = 2 * c['step_width'] + length(4, 3)

    controls = Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parents[1])) / 'resources' / 'controls'
    theme = 'light' if settings.get('console_theme') == 'light' else 'dark'
    c['check_icon'] = (controls / 'checkbox-check.svg').as_posix()
    for symbol in ('plus', 'minus'):
        c['step_' + symbol] = (controls / f'step-{symbol}-{theme}.svg').as_posix()
        c['step_' + symbol + '_disabled'] = (controls / f'step-{symbol}-disabled.svg').as_posix()
    return '''
QMainWindow,QDialog{background:%(bg)s;color:%(text)s}
QWidget{color:%(text)s;selection-background-color:%(row_selected)s;selection-color:%(row_text)s;font-family:"Microsoft YaHei","Noto Sans CJK SC","Noto Sans CJK JP";font-size:12px}
QWidget#settingsPage,QWidget#settingsBody{background:%(bg)s}
QWidget#consoleHeader{background:%(panel)s;border-bottom:1px solid %(divider)s}
QGroupBox{background:%(panel)s;border:1px solid %(divider)s;border-radius:6px;margin-top:12px;padding:12px 9px 8px}
QGroupBox::title{subcontrol-origin:margin;left:12px;padding:0 5px;color:%(muted)s}
QGroupBox[tileTarget="true"]{border:2px solid %(accent)s}
QGroupBox[panelBody="true"]{margin-top:0;padding:%(panel_padding)dpx;border-radius:4px}
QGroupBox#doraPanel[panelBody="true"]{padding-top:0;padding-bottom:0}
QPushButton,QComboBox,QSpinBox[buttonSymbols="PlusMinus"],QSpinBox[buttonSymbols="UpDownArrows"],QDoubleSpinBox,QDateTimeEdit,QLineEdit,QKeySequenceEdit{border:1px solid %(border)s;border-radius:4px;background:%(field)s;color:%(text)s;min-height:%(field_min)dpx;padding:%(field_y)dpx %(field_x)dpx}
QPushButton[compactButton="true"]{min-height:%(field_min)dpx;padding:%(choice_y)dpx %(choice_x)dpx}
QComboBox,QSpinBox[buttonSymbols="PlusMinus"],QSpinBox[buttonSymbols="UpDownArrows"],QDoubleSpinBox,QDateTimeEdit,QLineEdit,QKeySequenceEdit{background:%(input)s}
QPushButton:hover{background:%(hover)s;border-color:%(muted)s}
QPushButton:checked{background:%(selected)s;color:%(selection_text)s;border-color:%(selection_edge)s}
QPushButton:disabled{color:%(disabled)s;background:%(panel)s;border-color:%(divider)s}
QPushButton[operatorChoice="true"]:checked{background:%(choice)s;color:%(choice_text)s;border:2px solid %(selection_edge)s;font-weight:600}
QPushButton[operatorChoice="true"]:checked:hover{border-color:%(accent)s}
QPushButton[operatorChoice="true"]:disabled{background:%(panel)s;color:%(disabled)s;border:1px solid %(divider)s}
QPushButton[currentSeat="true"]{background:%(selected)s;border:2px solid %(accent)s;font-weight:600}
QPushButton[displayToggle="true"]:!checked:hover{border:1px solid %(border)s}
QPushButton[displayToggle="true"]:checked,QPushButton[displayToggle="true"]:checked:hover{background:%(field)s;border:2px solid %(accent)s}
QPushButton[calledTile="true"]{border:2px solid %(accent)s}
QPushButton#tileChoice:hover{border:2px solid %(accent)s}
QPushButton#tileChoice:pressed{border:3px solid %(primary)s}
QToolButton#handEditAction,QToolButton#handEditApply{background:%(field)s;color:%(text)s;border:1px solid %(border)s;border-radius:3px}
QToolButton#handEditAction:hover{background:%(hover)s;border-color:%(accent)s}
QToolButton#handEditApply{background:%(primary)s;color:%(primary_text)s;border-color:%(primary)s;font-weight:600}
QToolButton#handEditAction:disabled,QToolButton#handEditApply:disabled{background:%(panel)s;color:%(muted)s;border-color:%(border)s}
QPushButton#primary{background:%(primary)s;color:%(primary_text)s;border-color:%(primary)s;min-height:%(primary_min)dpx}
QPushButton#primary:hover,QToolButton#handEditApply:hover{background:%(primary_hover)s}
QPushButton#primary:disabled{background:%(panel)s;color:%(disabled)s;border-color:%(divider)s}
QPushButton#riichi:checked{background:%(riichi)s;color:%(riichi_text)s;border-color:%(riichi_edge)s;font-weight:600}
QPushButton#tenpai:checked{background:%(tenpai)s;color:%(tenpai_text)s;border-color:%(tenpai_edge)s;font-weight:600}
QLabel#score{font-size:23px}QLabel#muted{color:%(muted)s;font-size:11px}
QLabel#error{color:%(error)s}QLabel#success{color:%(success)s}QLabel#sectionTitle{font-size:22px;font-weight:600}
QLabel#deltaPlus{color:%(success)s}QLabel#deltaMinus{color:%(error)s}
QLabel#draftPreview{background:%(draft)s;color:%(text)s;border-left:3px solid %(pending)s;padding:5px 7px}
QLabel#draftPreview[published="true"]{background:%(published)s;border-left-color:%(success)s}
QScrollArea{border:0;background:transparent}QScrollArea>QWidget>QWidget{background:%(panel)s}
QCheckBox{spacing:6px}QCheckBox::indicator{width:15px;height:15px;border:1px solid %(border)s;background:%(field)s;border-radius:3px}
QCheckBox::indicator:hover,QCheckBox:focus::indicator{border-color:%(accent)s}
QCheckBox::indicator:checked{background:%(choice)s;border:1px solid %(selection_edge)s;image:url("%(check_icon)s")}
QSpinBox[buttonSymbols="PlusMinus"],QSpinBox[buttonSymbols="UpDownArrows"],QDoubleSpinBox{padding:%(field_y)dpx %(step_gutter)dpx %(field_y)dpx %(field_x)dpx;min-height:%(spin_min)dpx}
QSpinBox#playerScore{background:%(input)s;color:%(text)s;min-height:%(field_min)dpx}
QSpinBox[buttonSymbols="PlusMinus"]::up-button,QSpinBox[buttonSymbols="UpDownArrows"]::up-button,QDoubleSpinBox::up-button{subcontrol-origin:border;subcontrol-position:center right;width:%(step_width)dpx;height:%(spin_min)dpx;background:%(field)s;border-left:1px solid %(border)s;border-top-right-radius:4px;border-bottom-right-radius:4px}
QSpinBox[buttonSymbols="PlusMinus"]::down-button,QSpinBox[buttonSymbols="UpDownArrows"]::down-button,QDoubleSpinBox::down-button{subcontrol-origin:border;subcontrol-position:center right;right:%(step_width)dpx;width:%(step_width)dpx;height:%(spin_min)dpx;background:%(field)s;border-left:1px solid %(border)s}
QDoubleSpinBox[compactUma="true"]{padding-right:48px}
QDoubleSpinBox[compactUma="true"]::up-button{width:22px}
QDoubleSpinBox[compactUma="true"]::down-button{right:22px;width:22px}
QSpinBox[buttonSymbols="PlusMinus"]::up-button:hover,QSpinBox[buttonSymbols="UpDownArrows"]::up-button:hover,QSpinBox[buttonSymbols="PlusMinus"]::down-button:hover,QSpinBox[buttonSymbols="UpDownArrows"]::down-button:hover,QDoubleSpinBox::up-button:hover,QDoubleSpinBox::down-button:hover{background:%(hover)s}
QSpinBox[buttonSymbols="PlusMinus"]::up-button:pressed,QSpinBox[buttonSymbols="UpDownArrows"]::up-button:pressed,QSpinBox[buttonSymbols="PlusMinus"]::down-button:pressed,QSpinBox[buttonSymbols="UpDownArrows"]::down-button:pressed,QDoubleSpinBox::up-button:pressed,QDoubleSpinBox::down-button:pressed{background:%(selected)s}
QSpinBox[buttonSymbols="PlusMinus"]::up-button:disabled,QSpinBox[buttonSymbols="UpDownArrows"]::up-button:disabled,QSpinBox[buttonSymbols="PlusMinus"]::down-button:disabled,QSpinBox[buttonSymbols="UpDownArrows"]::down-button:disabled,QDoubleSpinBox::up-button:disabled,QDoubleSpinBox::down-button:disabled{background:%(panel)s}
QSpinBox[buttonSymbols="PlusMinus"]::up-arrow,QSpinBox[buttonSymbols="UpDownArrows"]::up-arrow,QSpinBox[buttonSymbols="PlusMinus"]::down-arrow,QSpinBox[buttonSymbols="UpDownArrows"]::down-arrow,QDoubleSpinBox::up-arrow,QDoubleSpinBox::down-arrow{width:%(step_arrow)dpx;height:%(step_arrow)dpx}
QSpinBox[buttonSymbols="PlusMinus"]::up-arrow,QSpinBox[buttonSymbols="UpDownArrows"]::up-arrow,QDoubleSpinBox::up-arrow{image:url("%(step_plus)s")}
QSpinBox[buttonSymbols="PlusMinus"]::down-arrow,QSpinBox[buttonSymbols="UpDownArrows"]::down-arrow,QDoubleSpinBox::down-arrow{image:url("%(step_minus)s")}
QSpinBox[buttonSymbols="PlusMinus"]::up-arrow:disabled,QSpinBox[buttonSymbols="UpDownArrows"]::up-arrow:disabled,QDoubleSpinBox::up-arrow:disabled{image:url("%(step_plus_disabled)s")}
QSpinBox[buttonSymbols="PlusMinus"]::down-arrow:disabled,QSpinBox[buttonSymbols="UpDownArrows"]::down-arrow:disabled,QDoubleSpinBox::down-arrow:disabled{image:url("%(step_minus_disabled)s")}
QTextEdit,QPlainTextEdit{background:%(input)s;color:%(text)s;border:1px solid %(border)s;border-radius:4px;padding:6px}
QPushButton:focus,QLineEdit:focus,QComboBox:focus,QSpinBox:focus,QDoubleSpinBox:focus,QDateTimeEdit:focus,QTextEdit:focus,QPlainTextEdit:focus,QKeySequenceEdit:focus{border-color:%(accent)s}
QTabWidget::pane{border:1px solid %(divider)s;background:%(bg)s}
QTabBar{background:%(bg)s}
QTabBar::tab{background:%(panel)s;padding:7px 12px;color:%(muted)s;border-bottom:2px solid transparent}QTabBar::tab:selected{background:%(selected)s;color:%(selection_text)s;border-bottom-color:%(selection_edge)s}
QComboBox QAbstractItemView{background:%(field)s;color:%(text)s;selection-background-color:%(selected)s;selection-color:%(text)s}
QListWidget,QTreeWidget{background:%(panel)s;border:0;outline:0;padding:6px}
QListWidget::item,QTreeWidget::item{padding:10px 9px;min-height:22px;border-radius:4px}
QListWidget::item:hover:!selected,QTreeWidget::item:hover:!selected{background:%(hover)s}
QListWidget::item:selected,QTreeWidget::item:selected{background:%(selected)s;color:%(selection_text)s;border-left:3px solid %(selection_edge)s;padding-left:6px}
QTableWidget,QTableView{background:%(panel)s;alternate-background-color:%(alternate)s;gridline-color:%(divider)s;selection-background-color:%(row_selected)s;selection-color:%(row_text)s;border:1px solid %(divider)s}
QTableWidget::item:selected,QTableView::item:selected,QTableWidget::item:selected:!active,QTableView::item:selected:!active{background:%(row_selected)s;color:%(row_text)s;border-bottom:1px solid %(row_edge)s}
QHeaderView::section{background:%(field)s;color:%(text)s;padding:8px;border:0;border-bottom:1px solid %(divider)s}
QMenuBar,QMenu{background:%(panel)s;color:%(text)s}QMenu{border:1px solid %(border)s;padding:5px}
QMenu::item{padding:7px 22px}QMenu::item:selected,QMenuBar::item:selected{background:%(selected)s;color:%(selection_text)s}
QMenu::separator{height:1px;background:%(divider)s;margin:4px 7px}
QDockWidget{font-weight:500}QDockWidget::title{background:%(field)s;padding:%(dock_padding)dpx;border:1px solid %(border)s}
QToolButton#dockTitleAction{color:%(muted)s;background:transparent;border:0;border-radius:3px}
QToolButton#dockTitleAction:hover,QToolButton#dockTitleAction:focus{color:%(text)s;background:%(hover)s}
QToolButton#dockTitleAction:disabled{color:%(disabled)s}
QToolBar#operatorNavigation{background:%(panel)s;border:0;spacing:7px;padding:7px 0 7px 7px}
QToolBar#operatorNavigation QToolButton{background:%(panel)s;border:0;border-radius:4px;padding:12px 8px;color:%(text)s;text-align:left}
QToolBar#operatorNavigation QToolButton:hover{background:%(selected)s}
QToolBar#operatorPanelSwitches{background:%(panel)s;border:0;spacing:3px;padding:3px}
QToolBar#operatorPanelSwitches QToolButton{background:%(field)s;color:%(text)s;border:1px solid %(border)s;border-radius:3px;padding:4px 8px}
QToolBar#operatorPanelSwitches QToolButton:hover{background:%(hover)s;border-color:%(accent)s}
QToolBar#operatorPanelSwitches QToolButton:checked{background:%(toggle)s;border-color:%(toggle_edge)s;color:%(selection_text)s}
QWidget#navigationResizeHandle{background:transparent;border-right:2px solid %(divider)s}
QWidget#navigationResizeHandle:hover{background:%(accent)s}
QMainWindow::separator{width:5px;height:5px;background:%(bg)s}QMainWindow::separator:hover{background:%(accent)s}
QSplitter::handle{background:%(divider)s}
QToolTip{background:%(panel)s;color:%(text)s;border:1px solid %(border)s;padding:5px}
QScrollBar:vertical{width:9px;background:%(scroll_track)s;border-radius:4px}
QScrollBar::handle:vertical{background:%(scroll_thumb)s;min-height:26px;margin:0 1px;border-radius:3px}
QScrollBar::handle:vertical:hover{background:%(scroll_hover)s}
QScrollBar::handle:vertical:pressed{background:%(scroll_pressed)s}
QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical{background:transparent}
QScrollBar:horizontal{height:9px;background:%(scroll_track)s}
QScrollBar::handle:horizontal{background:%(scroll_thumb)s;min-width:24px;margin:1px 0;border-radius:3px}
QScrollBar::handle:horizontal:hover{background:%(scroll_hover)s}QScrollBar::handle:horizontal:pressed{background:%(scroll_pressed)s}
QScrollBar::add-page:horizontal,QScrollBar::sub-page:horizontal{background:transparent}
QScrollBar::add-line,QScrollBar::sub-line{width:0;height:0}
''' % c


def apply_theme(root, settings):
    """Always regenerate from tokens; font scaling is applied exactly once."""
    from typography import apply_desk, desk_stylesheet
    from PySide6.QtGui import QColor, QFont, QFontMetrics, QPalette
    settings = dict(settings)
    if root.property('settingsWindow'):
        settings['console_font_size'] = settings.get('settings_font_size', 14)
    colors = palette(settings)
    native = QPalette(root.palette())
    for role, token in ((QPalette.ColorRole.Window, 'bg'), (QPalette.ColorRole.Base, 'input'),
                        (QPalette.ColorRole.AlternateBase, 'alternate'), (QPalette.ColorRole.Text, 'text'),
                        (QPalette.ColorRole.WindowText, 'text'), (QPalette.ColorRole.Button, 'field'),
                        (QPalette.ColorRole.ButtonText, 'text'), (QPalette.ColorRole.Highlight, 'row_selected'),
                        (QPalette.ColorRole.HighlightedText, 'row_text'),
                        (QPalette.ColorRole.Link, 'accent'),
                        (QPalette.ColorRole.PlaceholderText, 'muted'), (QPalette.ColorRole.ToolTipBase, 'panel'),
                        (QPalette.ColorRole.ToolTipText, 'text')):
        native.setColor(role, QColor(colors[token]))
    for role in (QPalette.ColorRole.Text, QPalette.ColorRole.WindowText, QPalette.ColorRole.ButtonText):
        native.setColor(QPalette.ColorGroup.Disabled, role, QColor(colors['disabled']))
    font_height = None
    if root.property('deskScaleControls'):
        family = settings.get('console_font_family')
        font = QFont()
        font.setFamilies([family] if family else ['Microsoft YaHei', 'Noto Sans CJK SC', 'Noto Sans CJK JP'])
        font.setPixelSize(round(settings.get('console_font_size', 14)))
        font_height = QFontMetrics(font, root).height()
    source = stylesheet(settings, control_font_height=font_height)
    rendered = desk_stylesheet(source, settings)
    if root.styleSheet() != rendered: root.setStyleSheet(rendered)
    root._typography_base_style = source
    root._typography_rendered_style = rendered
    apply_desk(root, settings)
    # Repolishing a stylesheet restores Qt's previous native palette.
    if root.palette() != native: root.setPalette(native)
    # Qt's stylesheet palette can leave unstyled Link roles at the platform's
    # default blue. Painted recognition feedback needs the same theme accents.
    from PySide6.QtWidgets import QWidget
    for widget in root.findChildren(QWidget):
        if widget.window() is not root.window():
            continue
        if widget.property('typographyPreview'):
            continue
        inherited = widget.palette()
        accent, muted = QColor(colors['accent']), QColor(colors['muted'])
        if inherited.color(QPalette.ColorRole.Link) != accent or inherited.color(QPalette.ColorRole.PlaceholderText) != muted:
            inherited.setColor(QPalette.ColorRole.Link, accent)
            inherited.setColor(QPalette.ColorRole.PlaceholderText, muted)
            widget.setPalette(inherited)


def status(label, kind):
    label.setObjectName(kind)
    label.setStyleSheet('padding:4px')
    label.style().unpolish(label)
    label.style().polish(label)
