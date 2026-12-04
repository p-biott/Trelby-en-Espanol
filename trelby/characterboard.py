import wx

import trelby.charactercards as charactercards
import trelby.scenecards as scenecards
from trelby.sceneboard import (
    CARD_GAP,
    TEXT_DARK,
    TEXT_MUTED,
    _ColorSwatch,
    _HeaderButton,
)

CHAR_CARD_WIDTH = 310
CHAR_CARD_HEIGHT = 290


class CharacterCardWidget(wx.Panel):
    def __init__(
        self,
        parent,
        name,
        firstLine,
        cueCount,
        card,
        onChange,
        onColorChange,
        onOpenLine,
        onDelete,
    ):
        wx.Panel.__init__(self, parent, -1, size=(CHAR_CARD_WIDTH, CHAR_CARD_HEIGHT))
        self.SetMinSize((CHAR_CARD_WIDTH, CHAR_CARD_HEIGHT))

        self.charName = name
        self.firstLine = firstLine
        self.cueCount = cueCount
        self.colorKey = card.color
        self._onChange = onChange
        self._onColorChange = onColorChange
        self._onOpenLine = onOpenLine
        self._onDelete = onDelete
        self._swatches = {}

        outerSizer = wx.BoxSizer(wx.VERTICAL)

        self.innerPanel = wx.Panel(self, -1)
        innerSizer = wx.BoxSizer(wx.VERTICAL)

        self.headerPanel = wx.Panel(self.innerPanel, -1)
        headerSizer = wx.BoxSizer(wx.HORIZONTAL)

        self.titleCtrl = wx.StaticText(
            self.headerPanel,
            -1,
            name,
            style=wx.ST_ELLIPSIZE_END,
        )
        titleFont = self.titleCtrl.GetFont()
        titleFont.SetWeight(wx.FONTWEIGHT_BOLD)
        self.titleCtrl.SetFont(titleFont)
        self.titleCtrl.SetForegroundColour(wx.Colour(*TEXT_DARK))
        if firstLine is not None:
            self.titleCtrl.SetToolTip(
                "%s\n%s" % (name, _("Double-click to jump to first appearance"))
            )
        else:
            self.titleCtrl.SetToolTip(name)
        headerSizer.Add(
            self.titleCtrl,
            1,
            wx.ALIGN_CENTER_VERTICAL | wx.LEFT | wx.TOP | wx.BOTTOM,
            7,
        )

        self.headerActionBtn = None
        if firstLine is not None:
            self.headerActionBtn = _HeaderButton(
                self.headerPanel,
                "goto",
                _("Go to first appearance"),
                self._onGoto,
            )
            headerSizer.Add(
                self.headerActionBtn,
                0,
                wx.ALIGN_CENTER_VERTICAL | wx.RIGHT | wx.LEFT,
                5,
            )
            self.headerPanel.Bind(wx.EVT_LEFT_DCLICK, self._onGoto)
            self.titleCtrl.Bind(wx.EVT_LEFT_DCLICK, self._onGoto)
        else:
            self.headerActionBtn = _HeaderButton(
                self.headerPanel,
                "delete",
                _("Delete Post-it"),
                self._onDeleteClick,
            )
            headerSizer.Add(
                self.headerActionBtn,
                0,
                wx.ALIGN_CENTER_VERTICAL | wx.RIGHT | wx.LEFT,
                5,
            )

        self.headerPanel.SetSizer(headerSizer)
        innerSizer.Add(self.headerPanel, 0, wx.EXPAND)

        self.textCtrl = wx.TextCtrl(
            self.innerPanel,
            -1,
            value=card.bio,
            style=wx.TE_MULTILINE | wx.TE_WORDWRAP | wx.BORDER_NONE,
        )
        self.textCtrl.SetForegroundColour(wx.Colour(*TEXT_DARK))
        self.textCtrl.SetHint(
            _("Write about this character: backstory, traits, arc, notes...")
        )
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

        if cueCount > 0:
            infoText = (
                _("1 dialogue")
                if cueCount == 1
                else _("{} dialogues").format(cueCount)
            )
        else:
            infoText = _("Draft")

        self.infoLabel = wx.StaticText(self.footerPanel, -1, infoText)
        infoFont = self.infoLabel.GetFont()
        infoFont.SetPointSize(max(7, infoFont.GetPointSize() - 1))
        self.infoLabel.SetFont(infoFont)
        self.infoLabel.SetForegroundColour(wx.Colour(*TEXT_MUTED))
        footerSizer.Add(self.infoLabel, 0, wx.ALIGN_CENTER_VERTICAL)

        self.footerPanel.SetSizer(footerSizer)
        innerSizer.Add(
            self.footerPanel, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 6
        )

        self.innerPanel.SetSizer(innerSizer)
        outerSizer.Add(self.innerPanel, 1, wx.EXPAND | wx.ALL, 2)
        self.SetSizer(outerSizer)

        self._applyColors()

    def _applyColors(self):
        bgRgb, hdrRgb, borderRgb = scenecards.COLOR_MAP.get(
            self.colorKey,
            scenecards.COLOR_MAP[charactercards.DEFAULT_CHAR_COLOR],
        )
        bgCol = wx.Colour(*bgRgb)
        hdrCol = wx.Colour(*hdrRgb)
        borderCol = wx.Colour(*borderRgb)

        self.SetBackgroundColour(borderCol)
        self.innerPanel.SetBackgroundColour(bgCol)
        self.headerPanel.SetBackgroundColour(hdrCol)
        if self.headerActionBtn is not None:
            self.headerActionBtn.SetBackgroundColour(hdrCol)
        self.textCtrl.SetBackgroundColour(bgCol)
        self.footerPanel.SetBackgroundColour(bgCol)

        for key, sw in self._swatches.items():
            sw.setSelected(key == self.colorKey)
            sw.SetBackgroundColour(bgCol)

        self.Refresh(True)

    def _onTextChanged(self, event):
        val = self.textCtrl.GetValue()
        if len(val) > charactercards.MAX_BIO_LEN:
            pos = self.textCtrl.GetInsertionPoint()
            val = val[: charactercards.MAX_BIO_LEN]
            self.textCtrl.ChangeValue(val)
            self.textCtrl.SetInsertionPoint(min(pos, len(val)))

        self._onChange(self.charName, val, self.colorKey)

    def _selectColor(self, colorKey):
        if colorKey == self.colorKey:
            return
        self.colorKey = colorKey
        self._applyColors()
        val = self.textCtrl.GetValue()[: charactercards.MAX_BIO_LEN]
        self._onColorChange(self.charName, val, self.colorKey)

    def _onGoto(self, event):
        if self.firstLine is not None:
            self._onOpenLine(self.firstLine)

    def _onDeleteClick(self, event):
        self._onDelete(self.charName)


class CharacterBoardPanel(wx.Panel):
    def __init__(self, parent, gd, ctrl, onOpenLine, onBack):
        wx.Panel.__init__(self, parent, -1)
        self.gd = gd
        self.ctrl = ctrl
        self._onOpenLine = onOpenLine
        self._onBack = onBack
        self._filterColor = ""
        self._lastCols = 0

        rootSizer = wx.BoxSizer(wx.VERTICAL)

        self.topBar = wx.Panel(self, -1)
        barSizer = wx.BoxSizer(wx.HORIZONTAL)

        self.titleLabel = wx.StaticText(self.topBar, -1, _("Characters"))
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

        self.addCharBtn = wx.Button(self.topBar, -1, _("+ New character"))
        self.addCharBtn.Bind(wx.EVT_BUTTON, self._onAddCharacter)
        barSizer.Add(self.addCharBtn, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 8)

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
        self.titleLabel.SetLabel(_("Characters"))
        self.filterLabel.SetLabel(_("Color:"))
        self.addCharBtn.SetLabel(_("+ New character"))
        self.backBtn.SetLabel(_("Back to script"))
        self._populateFilterChoices()
        self.refreshBoard()

    def _calcCols(self):
        w = self.scrollWin.GetClientSize()[0]
        if w <= 0:
            w = self.GetClientSize()[0]
        if w <= 0:
            return 3
        usable = max(CHAR_CARD_WIDTH, w - CARD_GAP * 2)
        return max(1, (usable + CARD_GAP) // (CHAR_CARD_WIDTH + CARD_GAP))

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

    def _onCardChanged(self, name, bio, colorKey):
        sp = self.ctrl.sp
        if sp.characterCards.set(name, bio, colorKey):
            wasMod = sp.isModified()
            sp.markChanged(True)
            if not wasMod:
                self.ctrl.setTabText()

    def _onCardColorChanged(self, name, bio, colorKey):
        self._onCardChanged(name, bio, colorKey)
        if self._filterColor and colorKey != self._filterColor:
            wx.CallAfter(self.refreshBoard)

    def _onAddCharacter(self, event):
        dlg = wx.TextEntryDialog(
            self,
            _("Enter character name:"),
            _("New character"),
        )
        if dlg.ShowModal() == wx.ID_OK:
            name = charactercards.normalize_character_name(dlg.GetValue())
            if name:
                sp = self.ctrl.sp
                wasMod = sp.isModified()
                sp.characterCards.addManual(name)
                sp.markChanged(True)
                if not wasMod:
                    self.ctrl.setTabText()
                self._filterColor = ""
                self._populateFilterChoices()
                self.refreshBoard()
        dlg.Destroy()

    def _onDeleteCharacter(self, name):
        sp = self.ctrl.sp
        card = sp.characterCards.get(name)
        if card.bio.strip():
            res = wx.MessageBox(
                _("Delete Post-it for {}?").format(name),
                _("Confirm"),
                wx.YES_NO | wx.ICON_QUESTION,
                self,
            )
            if res != wx.YES:
                return

        if sp.characterCards.remove(name):
            wasMod = sp.isModified()
            sp.markChanged(True)
            if not wasMod:
                self.ctrl.setTabText()
            self.refreshBoard()

    def _onBackClick(self, event):
        self._onBack()

    def refreshBoard(self):
        sp = self.ctrl.sp
        scriptChars = sp.getCharactersInfo()
        scriptMap = {name: (firstLine, count) for name, firstLine, count in scriptChars}
        allNames = sp.characterCards.allNames([name for name, _, _ in scriptChars])

        filtered = []
        for name in allNames:
            card = sp.characterCards.get(name)
            if self._filterColor and card.color != self._filterColor:
                continue
            firstLine, cueCount = scriptMap.get(name, (None, 0))
            filtered.append((name, firstLine, cueCount, card))

        totalCount = len(allNames)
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
                        "There are no characters in this script yet.\nAdd characters in your script or create a Post-it above."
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
                for name, firstLine, cueCount, card in filtered:
                    widget = CharacterCardWidget(
                        self.scrollWin,
                        name,
                        firstLine,
                        cueCount,
                        card,
                        self._onCardChanged,
                        self._onCardColorChanged,
                        self._onOpenLine,
                        self._onDeleteCharacter,
                    )
                    grid.Add(widget, 0, wx.ALIGN_TOP)

                self.gridOuter.Add(grid, 0, wx.ALL, CARD_GAP)

            self.scrollWin.Layout()
            self.scrollWin.FitInside()
        finally:
            self.scrollWin.Thaw()
        self.topBar.Layout()
