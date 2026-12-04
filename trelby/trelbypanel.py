import wx

from trelby.trelbyctrl import MyCtrl


class MyPanel(wx.Panel):

    VIEW_EDITOR = "editor"
    VIEW_SCENE_BOARD = "scene_board"
    VIEW_CHARACTER_BOARD = "character_board"
    VIEW_REPORTS_BOARD = "reports_board"

    def __init__(self, parent, id, gd):
        wx.Panel.__init__(
            self,
            parent,
            id,
            style=wx.WANTS_CHARS | wx.NO_BORDER,
        )
        self.gd = gd
        self.boardPanel = None
        self.charBoardPanel = None
        self.reportsBoardPanel = None
        self.activeView = self.VIEW_EDITOR

        self.rootSizer = wx.BoxSizer(wx.VERTICAL)
        self.editorSizer = wx.BoxSizer(wx.HORIZONTAL)

        self.scrollBar = wx.ScrollBar(self, -1, style=wx.SB_VERTICAL)
        self.ctrl = MyCtrl(self, -1, gd)

        self.editorSizer.Add(self.ctrl, 1, wx.EXPAND)
        self.editorSizer.Add(self.scrollBar, 0, wx.EXPAND)

        self.rootSizer.Add(self.editorSizer, 1, wx.EXPAND)

        self.scrollBar.Bind(wx.EVT_COMMAND_SCROLL, self.ctrl.OnScroll)
        self.scrollBar.Bind(wx.EVT_SET_FOCUS, self.OnScrollbarFocus)

        self.SetSizer(self.rootSizer)

    def OnScrollbarFocus(self, event):
        self.ctrl.SetFocus()

    def isBoardVisible(self):
        return self.activeView == self.VIEW_SCENE_BOARD

    def isCharacterBoardVisible(self):
        return self.activeView == self.VIEW_CHARACTER_BOARD

    def isReportsBoardVisible(self):
        return self.activeView == self.VIEW_REPORTS_BOARD

    def focusActiveView(self):
        if self.activeView == self.VIEW_SCENE_BOARD and self.boardPanel is not None:
            self.boardPanel.SetFocus()
        elif (
            self.activeView == self.VIEW_CHARACTER_BOARD
            and self.charBoardPanel is not None
        ):
            self.charBoardPanel.SetFocus()
        elif (
            self.activeView == self.VIEW_REPORTS_BOARD
            and self.reportsBoardPanel is not None
        ):
            self.reportsBoardPanel.SetFocus()
        else:
            self.ctrl.SetFocus()

    def _hideBoards(self):
        if self.boardPanel is not None:
            self.boardPanel.Hide()
        if self.charBoardPanel is not None:
            self.charBoardPanel.Hide()
        if self.reportsBoardPanel is not None:
            self.reportsBoardPanel.Hide()

    def showBoard(self):
        if self.boardPanel is None:
            from trelby.sceneboard import SceneBoardPanel

            self.boardPanel = SceneBoardPanel(
                self,
                self.gd,
                self.ctrl,
                onOpenScene=self.openLineInEditor,
                onBack=self.showEditor,
            )
            self.rootSizer.Add(self.boardPanel, 1, wx.EXPAND)

        self._hideBoards()
        self.activeView = self.VIEW_SCENE_BOARD
        self.rootSizer.Show(self.editorSizer, False, recursive=True)
        self.boardPanel.Show()
        self.boardPanel.refreshBoard()
        self.Layout()
        self.boardPanel.SetFocus()

        if self.gd.mainFrame is not None:
            self.gd.mainFrame._syncBoardMenuState()

    def showCharacterBoard(self):
        if self.charBoardPanel is None:
            from trelby.characterboard import CharacterBoardPanel

            self.charBoardPanel = CharacterBoardPanel(
                self,
                self.gd,
                self.ctrl,
                onOpenLine=self.openLineInEditor,
                onBack=self.showEditor,
            )
            self.rootSizer.Add(self.charBoardPanel, 1, wx.EXPAND)

        self._hideBoards()
        self.activeView = self.VIEW_CHARACTER_BOARD
        self.rootSizer.Show(self.editorSizer, False, recursive=True)
        self.charBoardPanel.Show()
        self.charBoardPanel.refreshBoard()
        self.Layout()
        self.charBoardPanel.SetFocus()

        if self.gd.mainFrame is not None:
            self.gd.mainFrame._syncBoardMenuState()

    def showReportsBoard(self, area=None):
        if self.reportsBoardPanel is None:
            from trelby.reportsboard import ReportsBoardPanel

            self.reportsBoardPanel = ReportsBoardPanel(
                self,
                self.gd,
                self.ctrl,
                onOpenLine=self.openLineInEditor,
                onBack=self.showEditor,
            )
            self.rootSizer.Add(self.reportsBoardPanel, 1, wx.EXPAND)

        self._hideBoards()
        self.activeView = self.VIEW_REPORTS_BOARD
        self.rootSizer.Show(self.editorSizer, False, recursive=True)
        self.reportsBoardPanel.Show()
        self.reportsBoardPanel.refreshBoard()
        if area:
            self.reportsBoardPanel.selectTabByArea(area)
        self.Layout()
        self.reportsBoardPanel.SetFocus()

        if self.gd.mainFrame is not None:
            self.gd.mainFrame._syncBoardMenuState()

    def showEditor(self):
        if self.activeView == self.VIEW_EDITOR:
            return

        self.activeView = self.VIEW_EDITOR
        self._hideBoards()
        self.rootSizer.Show(self.editorSizer, True, recursive=True)
        self.Layout()
        self.ctrl.updateScreen()
        self.ctrl.SetFocus()

        if self.gd.mainFrame is not None:
            self.gd.mainFrame._syncBoardMenuState()

    def toggleBoard(self):
        if self.activeView == self.VIEW_SCENE_BOARD:
            self.showEditor()
        else:
            self.showBoard()

    def toggleCharacterBoard(self):
        if self.activeView == self.VIEW_CHARACTER_BOARD:
            self.showEditor()
        else:
            self.showCharacterBoard()

    def toggleReportsBoard(self):
        if self.activeView == self.VIEW_REPORTS_BOARD:
            self.showEditor()
        else:
            self.showReportsBoard()

    def openLineInEditor(self, targetLine):
        self.showEditor()
        if 0 <= targetLine < len(self.ctrl.sp.lines):
            self.ctrl.sp.line = targetLine
            self.ctrl.sp.column = 0
            self.ctrl.makeLineVisible(targetLine)
            self.ctrl.updateScreen()
        self.ctrl.SetFocus()

    def refreshBoardIfVisible(self):
        if self.activeView == self.VIEW_SCENE_BOARD and self.boardPanel is not None:
            self.boardPanel.refreshBoard()
        elif (
            self.activeView == self.VIEW_CHARACTER_BOARD
            and self.charBoardPanel is not None
        ):
            self.charBoardPanel.refreshBoard()
        elif (
            self.activeView == self.VIEW_REPORTS_BOARD
            and self.reportsBoardPanel is not None
        ):
            self.reportsBoardPanel.refreshBoard()

    def refreshBoardLanguage(self):
        if self.boardPanel is not None:
            self.boardPanel.refreshLanguage()
        if self.charBoardPanel is not None:
            self.charBoardPanel.refreshLanguage()
        if self.reportsBoardPanel is not None:
            self.reportsBoardPanel.refreshLanguage()
