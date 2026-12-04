import wx

import trelby.gutil as gutil
import trelby.misc as misc
import trelby.reportexport as reportexport
import trelby.util as util

TEXT_DARK = (31, 35, 40)
TEXT_MUTED = (95, 103, 112)
CARD_BG = (255, 255, 255)
CARD_BORDER = (196, 202, 210)


class _KpiCard(wx.Panel):
    def __init__(self, parent, title, value, accentRgb):
        wx.Panel.__init__(self, parent, -1, size=(150, 76))
        self.SetMinSize((140, 76))
        self.SetBackgroundColour(wx.Colour(*CARD_BORDER))

        outer = wx.BoxSizer(wx.VERTICAL)
        inner = wx.Panel(self, -1)
        inner.SetBackgroundColour(wx.Colour(*CARD_BG))
        inSizer = wx.BoxSizer(wx.VERTICAL)

        accent = wx.Panel(inner, -1, size=(-1, 4))
        accent.SetMinSize((-1, 4))
        accent.SetBackgroundColour(wx.Colour(*accentRgb))
        inSizer.Add(accent, 0, wx.EXPAND)

        valLbl = wx.StaticText(inner, -1, str(value))
        vFont = valLbl.GetFont()
        vFont.SetPointSize(vFont.GetPointSize() + 6)
        vFont.SetWeight(wx.FONTWEIGHT_BOLD)
        valLbl.SetFont(vFont)
        valLbl.SetForegroundColour(wx.Colour(*TEXT_DARK))
        inSizer.Add(valLbl, 0, wx.LEFT | wx.RIGHT | wx.TOP, 10)

        titleLbl = wx.StaticText(inner, -1, title)
        tFont = titleLbl.GetFont()
        tFont.SetPointSize(max(7, tFont.GetPointSize() - 1))
        titleLbl.SetFont(tFont)
        titleLbl.SetForegroundColour(wx.Colour(*TEXT_MUTED))
        inSizer.Add(titleLbl, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, 10)

        inner.SetSizer(inSizer)
        outer.Add(inner, 1, wx.EXPAND | wx.ALL, 1)
        self.SetSizer(outer)


class _ProportionBar(wx.Panel):
    def __init__(self, parent, title, segments):
        wx.Panel.__init__(self, parent, -1, size=(-1, 74))
        self.SetMinSize((300, 74))
        self.title = title
        self.segments = segments
        self.SetBackgroundColour(wx.Colour(*CARD_BG))
        self.Bind(wx.EVT_PAINT, self._onPaint)
        self.Bind(wx.EVT_SIZE, self._onSize)

    def _onSize(self, event):
        event.Skip()
        self.Refresh(False)

    def _onPaint(self, event):
        dc = wx.PaintDC(self)
        w, h = self.GetClientSize()

        dc.SetPen(wx.Pen(wx.Colour(*CARD_BORDER), 1))
        dc.SetBrush(wx.Brush(wx.Colour(*CARD_BG)))
        dc.DrawRectangle(0, 0, w, h)

        pad = 12
        font = self.GetFont()
        boldFont = wx.Font(font)
        boldFont.SetWeight(wx.FONTWEIGHT_BOLD)
        dc.SetFont(boldFont)
        dc.SetTextForeground(wx.Colour(*TEXT_DARK))
        dc.DrawText(self.title, pad, 8)

        barX = pad
        barY = 30
        barW = max(10, w - pad * 2)
        barH = 16

        total = sum(v for _lbl, v, _rgb in self.segments)
        dc.SetPen(wx.TRANSPARENT_PEN)
        if total <= 0:
            dc.SetBrush(wx.Brush(wx.Colour(225, 229, 234)))
            dc.DrawRoundedRectangle(barX, barY, barW, barH, 4)
        else:
            cx = barX
            for idx, (_lbl, val, rgb) in enumerate(self.segments):
                if val <= 0:
                    continue
                if idx == len(self.segments) - 1:
                    segW = max(1, (barX + barW) - cx)
                else:
                    segW = max(2, int(round(barW * (val / float(total)))))
                    if cx + segW > barX + barW:
                        segW = max(1, (barX + barW) - cx)
                dc.SetBrush(wx.Brush(wx.Colour(*rgb)))
                dc.DrawRectangle(cx, barY, segW, barH)
                cx += segW

        smallFont = wx.Font(font)
        smallFont.SetPointSize(max(7, font.GetPointSize() - 1))
        dc.SetFont(smallFont)
        lx = pad
        ly = 52
        for lbl, val, rgb in self.segments:
            pct = util.pct(val, total) if total > 0 else 0
            text = "%s: %d (%d%%)" % (lbl, val, pct)
            dc.SetBrush(wx.Brush(wx.Colour(*rgb)))
            dc.SetPen(wx.TRANSPARENT_PEN)
            dc.DrawRectangle(lx, ly + 3, 10, 10)
            dc.SetTextForeground(wx.Colour(*TEXT_DARK))
            dc.DrawText(text, lx + 14, ly)
            tw, _ = dc.GetTextExtent(text)
            lx += tw + 28


class _HorizontalBarsCanvas(wx.Panel):
    def __init__(self, parent, title, items):
        rowH = 26
        totalH = max(90, 42 + len(items) * rowH + 10)
        wx.Panel.__init__(self, parent, -1, size=(-1, totalH))
        self.SetMinSize((300, totalH))
        self.title = title
        self.items = items
        self.SetBackgroundColour(wx.Colour(*CARD_BG))
        self.Bind(wx.EVT_PAINT, self._onPaint)
        self.Bind(wx.EVT_SIZE, self._onSize)

    def _onSize(self, event):
        event.Skip()
        self.Refresh(False)

    def _onPaint(self, event):
        dc = wx.PaintDC(self)
        w, h = self.GetClientSize()

        dc.SetPen(wx.Pen(wx.Colour(*CARD_BORDER), 1))
        dc.SetBrush(wx.Brush(wx.Colour(*CARD_BG)))
        dc.DrawRectangle(0, 0, w, h)

        pad = 12
        font = self.GetFont()
        boldFont = wx.Font(font)
        boldFont.SetWeight(wx.FONTWEIGHT_BOLD)
        dc.SetFont(boldFont)
        dc.SetTextForeground(wx.Colour(*TEXT_DARK))
        dc.DrawText(self.title, pad, 10)

        if not self.items:
            dc.SetFont(font)
            dc.SetTextForeground(wx.Colour(*TEXT_MUTED))
            dc.DrawText(_("No dialogue data yet."), pad, 40)
            return

        smallFont = wx.Font(font)
        smallFont.SetPointSize(max(7, font.GetPointSize() - 1))
        dc.SetFont(smallFont)

        labelW = 150
        valueW = 90
        barX = pad + labelW
        barMaxW = max(40, w - barX - valueW - pad)
        maxVal = max(val for _name, val, _pct in self.items) or 1

        y = 38
        for name, val, pct in self.items:
            shortName = name if len(name) <= 20 else (name[:19] + "…")
            dc.SetTextForeground(wx.Colour(*TEXT_DARK))
            dc.DrawText(shortName, pad, y + 2)

            dc.SetPen(wx.TRANSPARENT_PEN)
            dc.SetBrush(wx.Brush(wx.Colour(236, 240, 244)))
            dc.DrawRectangle(barX, y + 2, barMaxW, 16)

            bw = max(3, int(round(barMaxW * (val / float(maxVal)))))
            dc.SetBrush(wx.Brush(wx.Colour(59, 130, 246)))
            dc.DrawRectangle(barX, y + 2, bw, 16)

            dc.SetTextForeground(wx.Colour(*TEXT_MUTED))
            dc.DrawText("%d (%d%%)" % (val, pct), barX + barMaxW + 8, y + 2)
            y += 26


class _ExportAreaDialog(wx.Dialog):
    def __init__(self, parent, defaultArea):
        wx.Dialog.__init__(self, parent, -1, _("Export report PDF"))
        self.selectedArea = defaultArea
        self.saveToFile = True

        vsizer = wx.BoxSizer(wx.VERTICAL)
        vsizer.Add(
            wx.StaticText(self, -1, _("Select department / report to export:")),
            0,
            wx.BOTTOM,
            8,
        )

        self._areas = [
            ("overview", _("Overview (Direction)")),
            ("scenes", _("Scene breakdown (Production)")),
            ("locations", _("Location breakdown (Art / Locations)")),
            ("characters", _("Character breakdown (Cast)")),
        ]
        self.choice = wx.RadioBox(
            self,
            -1,
            choices=[lbl for _k, lbl in self._areas],
            majorDimension=1,
            style=wx.RA_SPECIFY_COLS,
        )
        keys = [k for k, _lbl in self._areas]
        if defaultArea in keys:
            self.choice.SetSelection(keys.index(defaultArea))
        vsizer.Add(self.choice, 0, wx.EXPAND | wx.BOTTOM, 12)

        btnSizer = wx.BoxSizer(wx.HORIZONTAL)
        previewBtn = wx.Button(self, -1, _("Preview PDF"))
        previewBtn.Bind(wx.EVT_BUTTON, self._onPreview)
        btnSizer.Add(previewBtn, 0, wx.RIGHT, 8)

        saveBtn = wx.Button(self, wx.ID_OK, _("Save PDF..."))
        saveBtn.SetDefault()
        saveBtn.Bind(wx.EVT_BUTTON, self._onSave)
        btnSizer.Add(saveBtn, 0, wx.RIGHT, 8)

        cancelBtn = wx.Button(self, wx.ID_CANCEL, _("Cancel"))
        btnSizer.Add(cancelBtn, 0)

        vsizer.Add(btnSizer, 0, wx.ALIGN_RIGHT)
        util.finishWindow(self, vsizer)

    def _getArea(self):
        return self._areas[self.choice.GetSelection()][0]

    def _onPreview(self, event):
        self.selectedArea = self._getArea()
        self.saveToFile = False
        self.EndModal(wx.ID_OK)

    def _onSave(self, event):
        self.selectedArea = self._getArea()
        self.saveToFile = True
        self.EndModal(wx.ID_OK)


class ReportsBoardPanel(wx.Panel):
    TAB_AREAS = ("overview", "scenes", "locations", "characters")

    def __init__(self, parent, gd, ctrl, onOpenLine, onBack):
        wx.Panel.__init__(self, parent, -1)
        self.gd = gd
        self.ctrl = ctrl
        self._onOpenLine = onOpenLine
        self._onBack = onBack
        self._data = None

        rootSizer = wx.BoxSizer(wx.VERTICAL)

        self.topBar = wx.Panel(self, -1)
        barSizer = wx.BoxSizer(wx.HORIZONTAL)

        self.titleLabel = wx.StaticText(self.topBar, -1, _("Script reports"))
        tFont = self.titleLabel.GetFont()
        tFont.SetPointSize(tFont.GetPointSize() + 2)
        tFont.SetWeight(wx.FONTWEIGHT_BOLD)
        self.titleLabel.SetFont(tFont)
        barSizer.Add(self.titleLabel, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 12)

        barSizer.AddStretchSpacer(1)

        self.exportPdfBtn = wx.Button(self.topBar, -1, _("Export PDF..."))
        self.exportPdfBtn.Bind(wx.EVT_BUTTON, self._onExportPDF)
        barSizer.Add(self.exportPdfBtn, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 6)

        self.exportCsvBtn = wx.Button(self.topBar, -1, _("Export CSV..."))
        self.exportCsvBtn.Bind(wx.EVT_BUTTON, self._onExportCSV)
        barSizer.Add(self.exportCsvBtn, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 6)

        self.exportTxtBtn = wx.Button(self.topBar, -1, _("Export TXT..."))
        self.exportTxtBtn.Bind(wx.EVT_BUTTON, self._onExportTXT)
        barSizer.Add(self.exportTxtBtn, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 10)

        self.backBtn = wx.Button(self.topBar, -1, _("Back to script"))
        self.backBtn.Bind(wx.EVT_BUTTON, self._onBackClick)
        barSizer.Add(self.backBtn, 0, wx.ALIGN_CENTER_VERTICAL)

        topWrap = wx.BoxSizer(wx.VERTICAL)
        topWrap.Add(barSizer, 0, wx.EXPAND | wx.ALL, 10)
        self.topBar.SetSizer(topWrap)

        rootSizer.Add(self.topBar, 0, wx.EXPAND)
        rootSizer.Add(wx.StaticLine(self, -1), 0, wx.EXPAND)

        self.notebook = wx.Notebook(self, -1)

        self.overviewScroll = wx.ScrolledWindow(self.notebook, -1, style=wx.VSCROLL)
        self.overviewScroll.SetScrollRate(0, 24)
        self.overviewScroll.SetBackgroundColour(gd.cfgGui.workspaceColor)
        self.overviewSizer = wx.BoxSizer(wx.VERTICAL)
        self.overviewScroll.SetSizer(self.overviewSizer)
        self.notebook.AddPage(self.overviewScroll, _("Overview"))

        self.scenesList = wx.ListCtrl(
            self.notebook, -1, style=wx.LC_REPORT | wx.LC_SINGLE_SEL
        )
        self.scenesList.Bind(wx.EVT_LIST_ITEM_ACTIVATED, self._onSceneActivated)
        self.notebook.AddPage(self.scenesList, _("Scenes"))

        self.locationsList = wx.ListCtrl(
            self.notebook, -1, style=wx.LC_REPORT | wx.LC_SINGLE_SEL
        )
        self.notebook.AddPage(self.locationsList, _("Locations"))

        self.charactersList = wx.ListCtrl(
            self.notebook, -1, style=wx.LC_REPORT | wx.LC_SINGLE_SEL
        )
        self.charactersList.Bind(wx.EVT_LIST_ITEM_ACTIVATED, self._onCharacterActivated)
        self.notebook.AddPage(self.charactersList, _("Characters"))

        rootSizer.Add(self.notebook, 1, wx.EXPAND)
        self.SetSizer(rootSizer)

    def selectTabByArea(self, area: str):
        if area in self.TAB_AREAS:
            self.notebook.SetSelection(self.TAB_AREAS.index(area))

    def _currentArea(self) -> str:
        idx = self.notebook.GetSelection()
        if 0 <= idx < len(self.TAB_AREAS):
            return self.TAB_AREAS[idx]
        return "overview"

    def refreshLanguage(self):
        self.titleLabel.SetLabel(_("Script reports"))
        self.exportPdfBtn.SetLabel(_("Export PDF..."))
        self.exportCsvBtn.SetLabel(_("Export CSV..."))
        self.exportTxtBtn.SetLabel(_("Export TXT..."))
        self.backBtn.SetLabel(_("Back to script"))

        tabLabels = (
            _("Overview"),
            _("Scenes"),
            _("Locations"),
            _("Characters"),
        )
        for i, lbl in enumerate(tabLabels):
            self.notebook.SetPageText(i, lbl)

        self.refreshBoard()

    def refreshBoard(self):
        sp = self.ctrl.sp
        self._data = reportexport.collect_report_data(sp)
        self._renderOverview()
        self._renderScenes()
        self._renderLocations()
        self._renderCharacters()
        self.topBar.Layout()

    def _renderOverview(self):
        data = self._data
        self.overviewScroll.SetBackgroundColour(self.gd.cfgGui.workspaceColor)
        self.overviewScroll.Freeze()
        try:
            self.overviewSizer.Clear(delete_windows=True)

            kpiGrid = wx.WrapSizer(wx.HORIZONTAL)
            kpis = [
                (_("Pages"), data["total_pages"], (59, 130, 246)),
                (_("Est. duration"), "~%d min" % data["est_minutes"], (99, 102, 241)),
                (_("Scenes"), len(data["scenes"]), (16, 185, 129)),
                (_("Locations"), len(data["locations"]), (245, 158, 11)),
                (_("Characters"), len(data["characters"]), (236, 72, 153)),
                (_("Words"), data["total_words"], (107, 114, 128)),
            ]
            for title, val, accent in kpis:
                kpiGrid.Add(
                    _KpiCard(self.overviewScroll, title, val, accent),
                    0,
                    wx.RIGHT | wx.BOTTOM,
                    12,
                )
            self.overviewSizer.Add(kpiGrid, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.TOP, 14)

            actionBar = _ProportionBar(
                self.overviewScroll,
                _("Action vs. Dialogue"),
                [
                    (_("Action"), data["action_lines"], (59, 130, 246)),
                    (_("Dialogue"), data["dialogue_lines"], (34, 197, 94)),
                    (_("Other"), data["other_lines"], (156, 163, 175)),
                ],
            )
            self.overviewSizer.Add(actionBar, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.TOP, 14)

            ieBar = _ProportionBar(
                self.overviewScroll,
                _("Interior / exterior scenes"),
                [
                    ("INT", data["int_cnt"], (99, 102, 241)),
                    ("EXT", data["ext_cnt"], (245, 158, 11)),
                    ("INT/EXT", data["ie_cnt"], (20, 184, 166)),
                ],
            )
            self.overviewSizer.Add(ieBar, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.TOP, 12)

            todBar = _ProportionBar(
                self.overviewScroll,
                _("Day / night scenes"),
                [
                    (_("Day"), data["day_cnt"], (250, 204, 21)),
                    (_("Night"), data["night_cnt"], (30, 58, 138)),
                    (_("Dawn/Dusk"), data["twilight_cnt"], (249, 115, 22)),
                ],
            )
            self.overviewSizer.Add(todBar, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.TOP, 12)

            topChars = [
                (c["name"], c["lines"], c["pct"]) for c in data["characters"][:10]
            ]
            charBars = _HorizontalBarsCanvas(
                self.overviewScroll,
                _("Top characters by dialogue lines"),
                topChars,
            )
            self.overviewSizer.Add(
                charBars, 0, wx.EXPAND | wx.ALL, 14
            )

            self.overviewScroll.Layout()
            self.overviewScroll.FitInside()
        finally:
            self.overviewScroll.Thaw()

    def _renderScenes(self):
        lst = self.scenesList
        lst.Freeze()
        try:
            lst.ClearAll()
            cols = [
                (_("Scene #"), 70),
                (_("Heading"), 280),
                (_("Int/Ext"), 75),
                (_("Time"), 95),
                (_("Pages"), 85),
                (_("Lines"), 65),
                (_("% Action"), 80),
                (_("Characters"), 240),
            ]
            for i, (title, width) in enumerate(cols):
                lst.InsertColumn(i, title, width=width)

            for row in self._data["scenes"]:
                idx = lst.InsertItem(lst.GetItemCount(), row["number"])
                lst.SetItem(idx, 1, row["heading"])
                lst.SetItem(idx, 2, row["int_ext"])
                lst.SetItem(idx, 3, reportexport.time_label(row["time"]))
                lst.SetItem(idx, 4, row["pages"])
                lst.SetItem(idx, 5, str(row["lines"]))
                lst.SetItem(idx, 6, "%d%%" % row["action_pct"])
                lst.SetItem(idx, 7, ", ".join(row["speakers"]))
                lst.SetItemData(idx, row["start_line"])
        finally:
            lst.Thaw()

    def _renderLocations(self):
        lst = self.locationsList
        lst.Freeze()
        try:
            lst.ClearAll()
            cols = [
                (_("Location"), 300),
                (_("Scenes"), 80),
                (_("Lines"), 80),
                (_("% Script"), 85),
                (_("Pages"), 120),
                (_("Characters"), 280),
            ]
            for i, (title, width) in enumerate(cols):
                lst.InsertColumn(i, title, width=width)

            for row in self._data["locations"]:
                idx = lst.InsertItem(lst.GetItemCount(), row["name"])
                lst.SetItem(idx, 1, str(row["scenes"]))
                lst.SetItem(idx, 2, str(row["lines"]))
                lst.SetItem(idx, 3, "%d%%" % row["pct"])
                lst.SetItem(idx, 4, row["pages"])
                lst.SetItem(idx, 5, ", ".join(row["speakers"]))
        finally:
            lst.Thaw()

    def _renderCharacters(self):
        lst = self.charactersList
        lst.Freeze()
        try:
            lst.ClearAll()
            cols = [
                (_("Character"), 220),
                (_("Scenes"), 80),
                (_("Dialogues"), 95),
                (_("Lines"), 80),
                (_("Words"), 85),
                (_("% Dialogue"), 95),
                (_("Pages"), 180),
            ]
            for i, (title, width) in enumerate(cols):
                lst.InsertColumn(i, title, width=width)

            for row in self._data["characters"]:
                idx = lst.InsertItem(lst.GetItemCount(), row["name"])
                lst.SetItem(idx, 1, str(row["scenes"]))
                lst.SetItem(idx, 2, str(row["speeches"]))
                lst.SetItem(idx, 3, str(row["lines"]))
                lst.SetItem(idx, 4, str(row["words"]))
                lst.SetItem(idx, 5, "%d%%" % row["pct"])
                lst.SetItem(idx, 6, row["pages"])
                lst.SetItemData(
                    idx, row["first_line"] if row["first_line"] is not None else -1
                )
        finally:
            lst.Thaw()

    def _onSceneActivated(self, event):
        startLine = event.GetData()
        if startLine >= 0:
            self._onOpenLine(startLine)

    def _onCharacterActivated(self, event):
        firstLine = event.GetData()
        if firstLine >= 0:
            self._onOpenLine(firstLine)

    def _onExportPDF(self, event):
        dlg = _ExportAreaDialog(self, self._currentArea())
        if dlg.ShowModal() != wx.ID_OK:
            dlg.Destroy()
            return
        area = dlg.selectedArea
        saveToFile = dlg.saveToFile
        dlg.Destroy()

        try:
            pdfBytes = reportexport.generate_pdf_for_area(self.ctrl.sp, area)
        except ValueError as e:
            wx.MessageBox(str(e), _("Error"), wx.OK, self)
            return

        if not saveToFile:
            gutil.showTempPDF(pdfBytes, self.gd.cfgGl, self.gd.mainFrame)
            return

        defaultName = "%s_%s.pdf" % (
            self.ctrl.fileNameDisplay.replace(".trelby", "").replace("*", "").strip(),
            area,
        )
        fdlg = wx.FileDialog(
            self,
            _("Filename to save as"),
            defaultDir=misc.scriptDir,
            defaultFile=defaultName,
            wildcard="PDF " + _("files") + " (*.pdf)|*.pdf|" + _("All files") + "|*",
            style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT,
        )
        if fdlg.ShowModal() == wx.ID_OK:
            path = str(util.ensureEndsIn(fdlg.GetPath(), ".pdf"))
            misc.scriptDir = fdlg.GetDirectory()
            util.writeToFile(path, pdfBytes, self)
        fdlg.Destroy()

    def _onExportCSV(self, event):
        if self._data is None:
            self.refreshBoard()
        area = self._currentArea()
        csvBytes = reportexport.export_csv_for_area(self._data, area)
        defaultName = "%s_%s.csv" % (
            self.ctrl.fileNameDisplay.replace(".trelby", "").replace("*", "").strip(),
            area,
        )
        fdlg = wx.FileDialog(
            self,
            _("Filename to save as"),
            defaultDir=misc.scriptDir,
            defaultFile=defaultName,
            wildcard="CSV " + _("files") + " (*.csv)|*.csv|" + _("All files") + "|*",
            style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT,
        )
        if fdlg.ShowModal() == wx.ID_OK:
            path = str(util.ensureEndsIn(fdlg.GetPath(), ".csv"))
            misc.scriptDir = fdlg.GetDirectory()
            util.writeToFile(path, csvBytes, self)
        fdlg.Destroy()

    def _onExportTXT(self, event):
        if self._data is None:
            self.refreshBoard()
        title = (
            self.ctrl.fileNameDisplay.replace(".trelby", "").replace("*", "").strip()
        )
        txtBytes = reportexport.export_text_report(self._data, title)
        defaultName = "%s_informe.txt" % title
        fdlg = wx.FileDialog(
            self,
            _("Filename to save as"),
            defaultDir=misc.scriptDir,
            defaultFile=defaultName,
            wildcard=_("Text files") + " (*.txt)|*.txt|" + _("All files") + "|*",
            style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT,
        )
        if fdlg.ShowModal() == wx.ID_OK:
            path = str(util.ensureEndsIn(fdlg.GetPath(), ".txt"))
            misc.scriptDir = fdlg.GetDirectory()
            util.writeToFile(path, txtBytes, self)
        fdlg.Destroy()

    def _onBackClick(self, event):
        self._onBack()
