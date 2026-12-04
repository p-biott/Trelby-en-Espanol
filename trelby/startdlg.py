import os.path

import wx

import trelby.misc as misc
import trelby.util as util

ACTION_NEW = 1
ACTION_OPEN = 2
ACTION_IMPORT_PDF = 3
ACTION_OPEN_RECENT = 4


class StartDlg(wx.Dialog):
    def __init__(self, parent, gd):
        wx.Dialog.__init__(
            self,
            parent,
            -1,
            _("Start"),
            style=wx.DEFAULT_DIALOG_STYLE,
        )
        self.gd = gd
        self.action = ACTION_NEW
        self.selectedRecentPath = None

        vsizer = wx.BoxSizer(wx.VERTICAL)

        headerSizer = wx.BoxSizer(wx.HORIZONTAL)
        iconBmp = misc.getBitmap("trelby/resources/icon64.png")
        headerSizer.Add(
            wx.StaticBitmap(self, -1, iconBmp),
            0,
            wx.ALIGN_CENTER_VERTICAL | wx.RIGHT,
            14,
        )

        titleSizer = wx.BoxSizer(wx.VERTICAL)
        titleLabel = wx.StaticText(self, -1, "Trelby")
        titleFont = titleLabel.GetFont()
        titleFont.SetPointSize(titleFont.GetPointSize() + 6)
        titleFont.SetWeight(wx.FONTWEIGHT_BOLD)
        titleLabel.SetFont(titleFont)
        titleSizer.Add(titleLabel, 0, wx.BOTTOM, 2)

        versionLabel = wx.StaticText(self, -1, _("Version %s") % misc.version)
        versionLabel.SetForegroundColour(
            wx.SystemSettings.GetColour(wx.SYS_COLOUR_GRAYTEXT)
        )
        titleSizer.Add(versionLabel, 0, wx.BOTTOM, 4)

        subLabel = wx.StaticText(self, -1, _("Choose how you want to begin:"))
        titleSizer.Add(subLabel, 0)

        headerSizer.Add(titleSizer, 1, wx.ALIGN_CENTER_VERTICAL)
        vsizer.Add(headerSizer, 0, wx.EXPAND | wx.BOTTOM, 14)

        vsizer.Add(wx.StaticLine(self, -1), 0, wx.EXPAND | wx.BOTTOM, 14)

        actions = [
            (
                ACTION_NEW,
                _("New project"),
                _("Start a blank screenplay from scratch"),
            ),
            (
                ACTION_OPEN,
                _("Open project"),
                _("Open an existing Trelby project (.trelby)"),
            ),
            (
                ACTION_IMPORT_PDF,
                _("Import from PDF"),
                _("Convert a PDF screenplay into editable format"),
            ),
        ]

        btnFont = self.GetFont()
        btnFont.SetWeight(wx.FONTWEIGHT_BOLD)

        for act, label, desc in actions:
            rowSizer = wx.BoxSizer(wx.HORIZONTAL)
            btn = wx.Button(self, -1, label, size=(185, 38))
            btn.SetFont(btnFont)
            btn.Bind(wx.EVT_BUTTON, lambda evt, a=act: self._choose(a))
            rowSizer.Add(btn, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 12)

            descTxt = wx.StaticText(self, -1, desc)
            descTxt.SetForegroundColour(
                wx.SystemSettings.GetColour(wx.SYS_COLOUR_GRAYTEXT)
            )
            rowSizer.Add(descTxt, 1, wx.ALIGN_CENTER_VERTICAL)

            vsizer.Add(rowSizer, 0, wx.EXPAND | wx.BOTTOM, 10)

            if act == ACTION_NEW:
                btn.SetDefault()

        recentPaths = [
            p for p in gd.mru.items if isinstance(p, str) and os.path.isfile(p)
        ]
        self._recentPaths = recentPaths

        if recentPaths:
            vsizer.Add(wx.StaticLine(self, -1), 0, wx.EXPAND | wx.TOP | wx.BOTTOM, 8)
            recHeader = wx.StaticText(self, -1, _("Recent projects:"))
            recFont = recHeader.GetFont()
            recFont.SetWeight(wx.FONTWEIGHT_BOLD)
            recHeader.SetFont(recFont)
            vsizer.Add(recHeader, 0, wx.BOTTOM, 6)

            self.recentList = wx.ListBox(
                self,
                -1,
                choices=[os.path.basename(p) for p in recentPaths],
                size=(440, min(110, 26 * len(recentPaths) + 12)),
            )
            self.recentList.Bind(wx.EVT_LISTBOX_DCLICK, self._onRecentDClick)
            vsizer.Add(self.recentList, 0, wx.EXPAND | wx.BOTTOM, 6)

            openRecBtn = wx.Button(self, -1, _("Open selected"))
            openRecBtn.Bind(wx.EVT_BUTTON, self._onRecentDClick)
            vsizer.Add(openRecBtn, 0, wx.ALIGN_RIGHT | wx.BOTTOM, 6)

        vsizer.Add(wx.StaticLine(self, -1), 0, wx.EXPAND | wx.TOP | wx.BOTTOM, 10)

        footerSizer = wx.BoxSizer(wx.HORIZONTAL)
        self.showAgainCb = wx.CheckBox(self, -1, _("Show this window on startup"))
        self.showAgainCb.SetValue(bool(gd.cfgGl.showStartDialog))
        footerSizer.Add(self.showAgainCb, 1, wx.ALIGN_CENTER_VERTICAL)

        vsizer.Add(footerSizer, 0, wx.EXPAND)

        self.Bind(wx.EVT_CLOSE, self._onClose)
        util.finishWindow(self, vsizer)

    def _savePref(self):
        val = bool(self.showAgainCb.GetValue())
        if self.gd.cfgGl.showStartDialog != val:
            self.gd.cfgGl.showStartDialog = val
            util.writeToFile(self.gd.confFilename, self.gd.cfgGl.save(), self)

    def _choose(self, action):
        self._savePref()
        self.action = action
        self.EndModal(wx.ID_OK)

    def _onRecentDClick(self, event):
        sel = self.recentList.GetSelection()
        if 0 <= sel < len(self._recentPaths):
            self._savePref()
            self.selectedRecentPath = self._recentPaths[sel]
            self.action = ACTION_OPEN_RECENT
            self.EndModal(wx.ID_OK)

    def _onClose(self, event):
        self._savePref()
        self.action = ACTION_NEW
        self.EndModal(wx.ID_CANCEL)
