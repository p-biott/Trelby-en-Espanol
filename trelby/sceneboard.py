import wx

import trelby.scenecards as scenecards
import trelby.screenplay as screenplay
from trelby.line import Line

CARD_WIDTH = 285
CARD_HEIGHT = 232
CARD_GAP = 14
TEXT_DARK = (31, 35, 40)
TEXT_MUTED = (95, 103, 112)
DROP_HIGHLIGHT = (37, 99, 235)
DRAG_PREFIX = "trelby-scene-card:"
DRAG_THRESHOLD = 6
AUTOSCROLL_MARGIN = 48


class _ColorSwatch(wx.Window):
    def __init__(self, parent, colorKey, fillRgb, borderRgb, selected, onSelect):
        wx.Window.__init__(self, parent, -1, size=(18, 18))
        self.colorKey = colorKey
        self.fillColour = wx.Colour(*fillRgb)
        self.borderColour = wx.Colour(*borderRgb)
        self.selected = selected
        self._onSelect = onSelect

        self.SetMinSize((18, 18))
        self.SetMaxSize((18, 18))
        self.SetToolTip(scenecards.get_color_label(colorKey))
        self.SetCursor(wx.Cursor(wx.CURSOR_HAND))

        self.Bind(wx.EVT_PAINT, self._onPaint)
        self.Bind(wx.EVT_LEFT_DOWN, self._onClick)

    def setSelected(self, selected):
        if self.selected != selected:
            self.selected = selected
            self.Refresh(False)

    def _onClick(self, event):
        self._onSelect(self.colorKey)

    def _onPaint(self, event):
        dc = wx.PaintDC(self)
        w, h = self.GetClientSize()
        dc.SetBackground(wx.Brush(self.GetParent().GetBackgroundColour()))
        dc.Clear()

        if self.selected:
            pen = wx.Pen(wx.Colour(*TEXT_DARK), 2)
        else:
            pen = wx.Pen(self.borderColour, 1)

        dc.SetPen(pen)
        dc.SetBrush(wx.Brush(self.fillColour))
        dc.DrawRoundedRectangle(2, 2, w - 4, h - 4, 3)


class _HeaderButton(wx.Window):
    def __init__(self, parent, kind, tooltip, onClick):
        wx.Window.__init__(self, parent, -1, size=(24, 22))
        self.kind = kind
        self._onClick = onClick
        self._hover = False

        self.SetMinSize((24, 22))
        self.SetMaxSize((24, 22))
        self.SetToolTip(tooltip)
        self.SetCursor(wx.Cursor(wx.CURSOR_HAND))

        self.Bind(wx.EVT_PAINT, self._onPaint)
        self.Bind(wx.EVT_LEFT_UP, self._onLeftUp)
        self.Bind(wx.EVT_ENTER_WINDOW, self._onEnter)
        self.Bind(wx.EVT_LEAVE_WINDOW, self._onLeave)

    def _onEnter(self, event):
        self._hover = True
        self.Refresh(False)

    def _onLeave(self, event):
        self._hover = False
        self.Refresh(False)

    def _onLeftUp(self, event):
        self._onClick(event)

    def _onPaint(self, event):
        dc = wx.PaintDC(self)
        w, h = self.GetClientSize()
        bg = self.GetParent().GetBackgroundColour()
        if self._hover:
            r = max(0, bg.Red() - 18)
            g = max(0, bg.Green() - 18)
            b = max(0, bg.Blue() - 18)
            dc.SetBackground(wx.Brush(wx.Colour(r, g, b)))
        else:
            dc.SetBackground(wx.Brush(bg))
        dc.Clear()

        dc.SetPen(wx.Pen(wx.Colour(*TEXT_DARK), 2))
        if self.kind == "goto":
            dc.DrawLine(7, 15, 16, 6)
            dc.DrawLine(10, 6, 16, 6)
            dc.DrawLine(16, 6, 16, 12)
        elif self.kind == "delete":
            dc.DrawLine(8, 7, 16, 15)
            dc.DrawLine(16, 7, 8, 15)


class _DragHandle(wx.Window):
    def __init__(self, parent, tooltip):
        wx.Window.__init__(self, parent, -1, size=(14, 22))
        self.SetMinSize((14, 22))
        self.SetMaxSize((14, 22))
        self.SetToolTip(tooltip)
        self.SetCursor(wx.Cursor(wx.CURSOR_SIZING))
        self.Bind(wx.EVT_PAINT, self._onPaint)

    def _onPaint(self, event):
        dc = wx.PaintDC(self)
        dc.SetBackground(wx.Brush(self.GetParent().GetBackgroundColour()))
        dc.Clear()
        col = wx.Colour(*TEXT_MUTED)
        dc.SetPen(wx.Pen(col, 1))
        dc.SetBrush(wx.Brush(col))
        for y in (6, 11, 16):
            dc.DrawRectangle(3, y, 2, 2)
            dc.DrawRectangle(8, y, 2, 2)


class _SceneCardDropTarget(wx.TextDropTarget):
    def __init__(self, cardWidget, boardPanel, textCtrl=None):
        wx.TextDropTarget.__init__(self)
        self._card = cardWidget
        self._board = boardPanel
        self._textCtrl = textCtrl

    def _isSelfDrag(self):
        return self._board._draggingIdx == self._card.sceneIdx

    def OnEnter(self, x, y, defResult):
        if self._board._draggingIdx is not None:
            if not self._isSelfDrag():
                self._card.setDropHighlight(True)
                return wx.DragMove
            return wx.DragNone
        return defResult

    def OnDragOver(self, x, y, defResult):
        if self._board._draggingIdx is not None:
            self._board.autoScrollForDrag()
            if not self._isSelfDrag():
                self._card.setDropHighlight(True)
                return wx.DragMove
            return wx.DragNone
        return defResult

    def OnLeave(self):
        self._card.setDropHighlight(False)

    def OnDropText(self, x, y, data):
        self._card.setDropHighlight(False)
        if not isinstance(data, str):
            return False
        if not data.startswith(DRAG_PREFIX):
            if self._textCtrl is not None:
                self._textCtrl.WriteText(data)
                return True
            return False
        try:
            fromIdx = int(data[len(DRAG_PREFIX) :])
        except ValueError:
            return False
        if fromIdx == self._card.sceneIdx:
            return False
        wx.CallAfter(self._board.moveScene, fromIdx, self._card.sceneIdx)
        return True


class _BoardScrollDropTarget(wx.TextDropTarget):
    def __init__(self, boardPanel):
        wx.TextDropTarget.__init__(self)
        self._board = boardPanel

    def OnDragOver(self, x, y, defResult):
        self._board.autoScrollForDrag()
        return wx.DragNone

    def OnDropText(self, x, y, data):
        return False


class SceneCardWidget(wx.Panel):
    def __init__(
        self,
        parent,
        boardPanel,
        sceneIdx,
        sceneNum,
        heading,
        startLine,
        card,
        onChange,
        onColorChange,
        onOpenScene,
    ):
        wx.Panel.__init__(self, parent, -1, size=(CARD_WIDTH, CARD_HEIGHT))
        self.SetMinSize((CARD_WIDTH, CARD_HEIGHT))

        self.boardPanel = boardPanel
        self.sceneIdx = sceneIdx
        self.sceneNum = sceneNum
        self.heading = heading
        self.startLine = startLine
        self.colorKey = card.color
        self._onChange = onChange
        self._onColorChange = onColorChange
        self._onOpenScene = onOpenScene
        self._swatches = {}
        self._dragOrigin = None
        self._dropHighlighted = False

        outerSizer = wx.BoxSizer(wx.VERTICAL)

        self.innerPanel = wx.Panel(self, -1)
        innerSizer = wx.BoxSizer(wx.VERTICAL)

        self.headerPanel = wx.Panel(self.innerPanel, -1)
        self.headerPanel.SetCursor(wx.Cursor(wx.CURSOR_SIZING))
        headerSizer = wx.BoxSizer(wx.HORIZONTAL)

        self.dragHandle = _DragHandle(self.headerPanel, _("Drag to reorder scene"))
        headerSizer.Add(
            self.dragHandle, 0, wx.ALIGN_CENTER_VERTICAL | wx.LEFT, 4
        )

        displayHeading = heading.upper() if heading else _("(Untitled scene)")
        titleText = "%s / %s" % (sceneNum, displayHeading)
        self.titleCtrl = wx.StaticText(
            self.headerPanel,
            -1,
            titleText,
            style=wx.ST_ELLIPSIZE_END,
        )
        titleFont = self.titleCtrl.GetFont()
        titleFont.SetWeight(wx.FONTWEIGHT_BOLD)
        self.titleCtrl.SetFont(titleFont)
        self.titleCtrl.SetForegroundColour(wx.Colour(*TEXT_DARK))
        self.titleCtrl.SetCursor(wx.Cursor(wx.CURSOR_SIZING))
        self.titleCtrl.SetToolTip(
            "%s\n%s\n%s"
            % (
                titleText,
                _("Drag to reorder scene"),
                _("Double-click to jump to scene"),
            )
        )
        headerSizer.Add(
            self.titleCtrl, 1, wx.ALIGN_CENTER_VERTICAL | wx.LEFT | wx.TOP | wx.BOTTOM, 6
        )

        self.gotoBtn = _HeaderButton(
            self.headerPanel, "goto", _("Go to scene"), self._onGoto
        )
        headerSizer.Add(
            self.gotoBtn, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT | wx.LEFT, 5
        )

        self.headerPanel.SetSizer(headerSizer)
        for dragSrc in (self.headerPanel, self.titleCtrl, self.dragHandle):
            dragSrc.Bind(wx.EVT_LEFT_DOWN, self._onHeaderLeftDown)
            dragSrc.Bind(wx.EVT_LEFT_UP, self._onHeaderLeftUp)
            dragSrc.Bind(wx.EVT_MOTION, self._onHeaderMotion)
        self.headerPanel.Bind(wx.EVT_LEFT_DCLICK, self._onGoto)
        self.titleCtrl.Bind(wx.EVT_LEFT_DCLICK, self._onGoto)
        innerSizer.Add(self.headerPanel, 0, wx.EXPAND)

        self.textCtrl = wx.TextCtrl(
            self.innerPanel,
            -1,
            value=card.summary,
            style=wx.TE_MULTILINE | wx.TE_WORDWRAP | wx.BORDER_NONE,
        )
        self.textCtrl.SetForegroundColour(wx.Colour(*TEXT_DARK))
        self.textCtrl.SetHint(_("Write a scene summary (max 350 chars)..."))
        self.textCtrl.Bind(wx.EVT_TEXT, self._onTextChanged)
        innerSizer.Add(self.textCtrl, 1, wx.EXPAND | wx.ALL, 8)

        self.footerPanel = wx.Panel(self.innerPanel, -1)
        footerSizer = wx.BoxSizer(wx.HORIZONTAL)

        for cKey, bgRgb, _hdrRgb, borderRgb in scenecards.CARD_COLORS:
            sw = _ColorSwatch(
                self.footerPanel,
                cKey,
                bgRgb,
                borderRgb,
                cKey == self.colorKey,
                self._selectColor,
            )
            self._swatches[cKey] = sw
            footerSizer.Add(sw, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 3)

        footerSizer.AddStretchSpacer(1)

        self.countLabel = wx.StaticText(
            self.footerPanel,
            -1,
            "%d/%d" % (len(card.summary), scenecards.MAX_SUMMARY_LEN),
        )
        countFont = self.countLabel.GetFont()
        countFont.SetPointSize(max(7, countFont.GetPointSize() - 1))
        self.countLabel.SetFont(countFont)
        self.countLabel.SetForegroundColour(wx.Colour(*TEXT_MUTED))
        footerSizer.Add(self.countLabel, 0, wx.ALIGN_CENTER_VERTICAL)

        self.footerPanel.SetSizer(footerSizer)
        innerSizer.Add(
            self.footerPanel, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 6
        )

        self.innerPanel.SetSizer(innerSizer)
        outerSizer.Add(self.innerPanel, 1, wx.EXPAND | wx.ALL, 2)
        self.SetSizer(outerSizer)

        for targetWin in (
            self,
            self.innerPanel,
            self.headerPanel,
            self.titleCtrl,
            self.dragHandle,
            self.footerPanel,
        ):
            targetWin.SetDropTarget(_SceneCardDropTarget(self, boardPanel))
        self.textCtrl.SetDropTarget(
            _SceneCardDropTarget(self, boardPanel, self.textCtrl)
        )

        self._applyColors()

    def setDropHighlight(self, active):
        if self._dropHighlighted == active:
            return
        self._dropHighlighted = active
        if active:
            self.SetBackgroundColour(wx.Colour(*DROP_HIGHLIGHT))
        else:
            _bg, _hdr, borderRgb = scenecards.COLOR_MAP.get(
                self.colorKey,
                scenecards.COLOR_MAP[scenecards.DEFAULT_CARD_COLOR],
            )
            self.SetBackgroundColour(wx.Colour(*borderRgb))
        self.Refresh(True)

    def _onHeaderLeftDown(self, event):
        self._dragOrigin = event.GetPosition()
        event.Skip()

    def _onHeaderLeftUp(self, event):
        self._dragOrigin = None
        event.Skip()

    def _onHeaderMotion(self, event):
        if (
            self._dragOrigin is not None
            and event.Dragging()
            and event.LeftIsDown()
        ):
            pos = event.GetPosition()
            if (
                abs(pos.x - self._dragOrigin.x) >= DRAG_THRESHOLD
                or abs(pos.y - self._dragOrigin.y) >= DRAG_THRESHOLD
            ):
                self._dragOrigin = None
                data = wx.TextDataObject("%s%d" % (DRAG_PREFIX, self.sceneIdx))
                source = wx.DropSource(self)
                source.SetData(data)
                self.boardPanel._draggingIdx = self.sceneIdx
                try:
                    source.DoDragDrop(wx.Drag_DefaultMove)
                finally:
                    self.boardPanel._draggingIdx = None
                return
        event.Skip()

    def _applyColors(self):
        bgRgb, hdrRgb, borderRgb = scenecards.COLOR_MAP.get(
            self.colorKey,
            scenecards.COLOR_MAP[scenecards.DEFAULT_CARD_COLOR],
        )
        bgCol = wx.Colour(*bgRgb)
        hdrCol = wx.Colour(*hdrRgb)
        borderCol = wx.Colour(*DROP_HIGHLIGHT if self._dropHighlighted else borderRgb)

        self.SetBackgroundColour(borderCol)
        self.innerPanel.SetBackgroundColour(bgCol)
        self.headerPanel.SetBackgroundColour(hdrCol)
        self.dragHandle.SetBackgroundColour(hdrCol)
        self.gotoBtn.SetBackgroundColour(hdrCol)
        self.textCtrl.SetBackgroundColour(bgCol)
        self.footerPanel.SetBackgroundColour(bgCol)

        for key, sw in self._swatches.items():
            sw.setSelected(key == self.colorKey)
            sw.SetBackgroundColour(bgCol)

        self.Refresh(True)

    def _onTextChanged(self, event):
        val = self.textCtrl.GetValue()
        if len(val) > scenecards.MAX_SUMMARY_LEN:
            pos = self.textCtrl.GetInsertionPoint()
            val = val[: scenecards.MAX_SUMMARY_LEN]
            self.textCtrl.ChangeValue(val)
            self.textCtrl.SetInsertionPoint(min(pos, len(val)))

        self.countLabel.SetLabel("%d/%d" % (len(val), scenecards.MAX_SUMMARY_LEN))
        self._onChange(self.sceneIdx, val, self.colorKey, self.heading)

    def _selectColor(self, colorKey):
        if colorKey == self.colorKey:
            return
        self.colorKey = colorKey
        self._applyColors()
        val = self.textCtrl.GetValue()[: scenecards.MAX_SUMMARY_LEN]
        self._onColorChange(self.sceneIdx, val, self.colorKey, self.heading)

    def _onGoto(self, event):
        self._onOpenScene(self.startLine)


class SceneBoardPanel(wx.Panel):
    def __init__(self, parent, gd, ctrl, onOpenScene, onBack):
        wx.Panel.__init__(self, parent, -1)
        self.gd = gd
        self.ctrl = ctrl
        self._onOpenScene = onOpenScene
        self._onBack = onBack
        self._filterColor = ""
        self._lastCols = 0
        self._draggingIdx = None

        rootSizer = wx.BoxSizer(wx.VERTICAL)

        self.topBar = wx.Panel(self, -1)
        barSizer = wx.BoxSizer(wx.HORIZONTAL)

        self.titleLabel = wx.StaticText(self.topBar, -1, _("Scene board"))
        tFont = self.titleLabel.GetFont()
        tFont.SetPointSize(tFont.GetPointSize() + 2)
        tFont.SetWeight(wx.FONTWEIGHT_BOLD)
        self.titleLabel.SetFont(tFont)
        barSizer.Add(self.titleLabel, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 10)

        self.statsLabel = wx.StaticText(self.topBar, -1, "")
        self.statsLabel.SetForegroundColour(
            wx.SystemSettings.GetColour(wx.SYS_COLOUR_GRAYTEXT)
        )
        barSizer.Add(self.statsLabel, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 16)

        barSizer.AddStretchSpacer(1)

        self.filterLabel = wx.StaticText(self.topBar, -1, _("Color:"))
        barSizer.Add(self.filterLabel, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 6)

        self.filterChoice = wx.Choice(self.topBar, -1)
        self._populateFilterChoices()
        self.filterChoice.Bind(wx.EVT_CHOICE, self._onFilterChange)
        barSizer.Add(self.filterChoice, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 12)

        self.addSceneBtn = wx.Button(self.topBar, -1, _("+ New scene"))
        self.addSceneBtn.Bind(wx.EVT_BUTTON, self._onAddScene)
        barSizer.Add(self.addSceneBtn, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 8)

        self.backBtn = wx.Button(self.topBar, -1, _("Back to script"))
        self.backBtn.Bind(wx.EVT_BUTTON, self._onBackClick)
        barSizer.Add(self.backBtn, 0, wx.ALIGN_CENTER_VERTICAL)

        topWrap = wx.BoxSizer(wx.VERTICAL)
        topWrap.Add(barSizer, 0, wx.EXPAND | wx.ALL, 10)
        self.topBar.SetSizer(topWrap)

        rootSizer.Add(self.topBar, 0, wx.EXPAND)
        rootSizer.Add(wx.StaticLine(self, -1), 0, wx.EXPAND)

        self.scrollWin = wx.ScrolledWindow(self, -1, style=wx.VSCROLL)
        self.scrollWin.SetScrollRate(0, 24)
        self.scrollWin.SetBackgroundColour(gd.cfgGui.workspaceColor)
        self.scrollWin.SetDropTarget(_BoardScrollDropTarget(self))

        self.gridOuter = wx.BoxSizer(wx.VERTICAL)
        self.scrollWin.SetSizer(self.gridOuter)
        self.scrollWin.Bind(wx.EVT_SIZE, self._onScrollSize)

        rootSizer.Add(self.scrollWin, 1, wx.EXPAND)
        self.SetSizer(rootSizer)

    def _populateFilterChoices(self):
        self._filterKeys = [""] + [c[0] for c in scenecards.CARD_COLORS]
        labels = [_("All colors")] + [
            scenecards.get_color_label(c[0]) for c in scenecards.CARD_COLORS
        ]
        self.filterChoice.Clear()
        self.filterChoice.AppendItems(labels)
        idx = (
            self._filterKeys.index(self._filterColor)
            if self._filterColor in self._filterKeys
            else 0
        )
        self.filterChoice.SetSelection(idx)

    def refreshLanguage(self):
        self.titleLabel.SetLabel(_("Scene board"))
        self.filterLabel.SetLabel(_("Color:"))
        self.addSceneBtn.SetLabel(_("+ New scene"))
        self.backBtn.SetLabel(_("Back to script"))
        self._populateFilterChoices()
        self.refreshBoard()

    def _calcCols(self):
        w = self.scrollWin.GetClientSize()[0]
        if w <= 0:
            w = self.GetClientSize()[0]
        if w <= 0:
            return 3
        usable = max(CARD_WIDTH, w - CARD_GAP * 2)
        return max(1, (usable + CARD_GAP) // (CARD_WIDTH + CARD_GAP))

    def _onScrollSize(self, event):
        event.Skip()
        if not self.IsShown():
            return
        cols = self._calcCols()
        if cols != self._lastCols and self._lastCols > 0:
            wx.CallAfter(self._relayoutIfNeeded)

    def _relayoutIfNeeded(self):
        if not self or not self.IsShown():
            return
        cols = self._calcCols()
        if cols != self._lastCols:
            self.refreshBoard()

    def _onFilterChange(self, event):
        sel = self.filterChoice.GetSelection()
        if 0 <= sel < len(self._filterKeys):
            self._filterColor = self._filterKeys[sel]
        else:
            self._filterColor = ""
        self.refreshBoard()

    def _onCardChanged(self, sceneIdx, summary, colorKey, heading):
        sp = self.ctrl.sp
        if sp.sceneCards.set(sceneIdx, summary, colorKey, heading):
            wasMod = sp.isModified()
            sp.markChanged(True)
            if not wasMod:
                self.ctrl.setTabText()

    def _onCardColorChanged(self, sceneIdx, summary, colorKey, heading):
        self._onCardChanged(sceneIdx, summary, colorKey, heading)
        if self._filterColor and colorKey != self._filterColor:
            wx.CallAfter(self.refreshBoard)

    def _onAddScene(self, event):
        dlg = wx.TextEntryDialog(
            self,
            _("Enter scene heading (e.g. EXT. STREET - DAY):"),
            _("New scene"),
        )
        if dlg.ShowModal() == wx.ID_OK:
            heading = dlg.GetValue().strip().upper()
            if heading:
                sp = self.ctrl.sp
                if (
                    len(sp.lines) == 1
                    and sp.lines[0].lt == screenplay.SCENE
                    and not sp.lines[0].text.strip()
                ):
                    sp.lines[0].text = heading
                else:
                    if sp.lines:
                        sp.lines[-1].lb = screenplay.LB_LAST
                    sp.lines.append(Line(screenplay.LB_LAST, screenplay.SCENE, heading))
                sp.paginate()
                sp.markChanged(True)
                self.ctrl.setTabText()
                self.refreshBoard()
        dlg.Destroy()

    def _onBackClick(self, event):
        self._onBack()

    def autoScrollForDrag(self):
        mousePos = self.scrollWin.ScreenToClient(wx.GetMousePosition())
        _, clientH = self.scrollWin.GetClientSize()
        if clientH <= 0:
            return
        vx, vy = self.scrollWin.GetViewStart()
        if mousePos.y < AUTOSCROLL_MARGIN and vy > 0:
            self.scrollWin.Scroll(vx, max(0, vy - 2))
        elif mousePos.y > (clientH - AUTOSCROLL_MARGIN):
            self.scrollWin.Scroll(vx, vy + 2)

    def moveScene(self, fromIdx, toIdx):
        sp = self.ctrl.sp
        if sp.moveScene(fromIdx, toIdx):
            vx, vy = self.scrollWin.GetViewStart()
            self.ctrl.setTabText()
            self.refreshBoard()
            self.scrollWin.Scroll(vx, vy)

    def refreshBoard(self):
        sp = self.ctrl.sp
        scenes = sp.getScenesInfo()
        headings = [sc[2] for sc in scenes]
        sp.sceneCards.sync(headings)

        filtered = []
        for sceneIdx, sceneNum, heading, startLine in scenes:
            card = sp.sceneCards.get(sceneIdx, heading)
            if self._filterColor and card.color != self._filterColor:
                continue
            filtered.append((sceneIdx, sceneNum, heading, startLine, card))

        totalCount = len(scenes)
        shownCount = len(filtered)
        if self._filterColor:
            self.statsLabel.SetLabel(
                _("{} of {} Post-its").format(shownCount, totalCount)
            )
        else:
            self.statsLabel.SetLabel(_("{} Post-its").format(totalCount))

        self.scrollWin.SetBackgroundColour(self.gd.cfgGui.workspaceColor)
        self.scrollWin.Freeze()
        try:
            self.gridOuter.Clear(delete_windows=True)

            cols = self._calcCols()
            self._lastCols = cols

            if not filtered:
                msg = (
                    _("No Post-its match the selected color.")
                    if totalCount > 0
                    else _(
                        "There are no scenes in this script yet.\nAdd a scene heading to see its Post-it here."
                    )
                )
                emptyLbl = wx.StaticText(
                    self.scrollWin, -1, msg, style=wx.ALIGN_CENTER_HORIZONTAL
                )
                emptyLbl.SetForegroundColour(
                    wx.SystemSettings.GetColour(wx.SYS_COLOUR_GRAYTEXT)
                )
                self.gridOuter.AddStretchSpacer(1)
                self.gridOuter.Add(emptyLbl, 0, wx.ALIGN_CENTER | wx.ALL, 24)
                self.gridOuter.AddStretchSpacer(2)
            else:
                grid = wx.FlexGridSizer(cols=cols, vgap=CARD_GAP, hgap=CARD_GAP)
                for sceneIdx, sceneNum, heading, startLine, card in filtered:
                    widget = SceneCardWidget(
                        self.scrollWin,
                        self,
                        sceneIdx,
                        sceneNum,
                        heading,
                        startLine,
                        card,
                        self._onCardChanged,
                        self._onCardColorChanged,
                        self._onOpenScene,
                    )
                    grid.Add(widget, 0, wx.ALIGN_TOP)

                self.gridOuter.Add(grid, 0, wx.ALL, CARD_GAP)

            self.scrollWin.Layout()
            self.scrollWin.FitInside()
        finally:
            self.scrollWin.Thaw()
        self.topBar.Layout()
